"""
Supervised machine-learning matcher, trained on the team's manual comparisons.

What it does
    1. Reads every manually labelled comparison file: phones, cosmetics
       (Yake), dorms and cars. Iftikhar's new cosmetics set is kept apart as
       an independent check and is never used for training or design.
    2. Turns each pair into numbers ("features"): how similar the two names
       are, and whether sizes, numbers, model codes, variant words and
       supplied attributes agree or conflict.
    3. Splits the pairs into a training part and a test part so that no
       listing appears in both (no leakage).
    4. Trains Logistic Regression and Random Forest on the training part,
       tuning their settings and the decision threshold with cross-validation
       on the training part only.
    5. Scores the models, the models with the conflict check, and the
       rule-based methods on the same untouched test pairs, per category.
    6. Saves the best model so it can score new pairs.

Labels: "same" is a match; "different" and "comparable" are not; "unsure" is
left out. Prices and the manual reason are never used as inputs.

Run
    python train_model.py                       train, evaluate, save
    python train_model.py --predict "name A" "name B" --category cosmetics
"""

import argparse
import json
import re
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from rapidfuzz import fuzz
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import category_matching_rules as category_rules
import matching_rules as phone_rules

ROOT = Path(__file__).resolve().parent
MANUAL = ROOT / "data" / "manual"
OUTPUT = ROOT / "data" / "results" / "ml"
MODEL_FILE = OUTPUT / "matching_model.joblib"
INDEPENDENT_FILE = MANUAL / "cosmetics_2" / "cosmetics_pairs_to_label.xlsx"

VERSION = "ml-week5-v3"
# v1: text similarity only. v2: adds category-aware conflict checks (see CONFLICT_CHECKS). v3: adds the food set.
SEED = 20261129
TEST_SHARE = 0.30
RULE_THRESHOLD = 0.80
CATEGORIES = ("phones", "cosmetics", "food", "dorms", "cars")
SUPPLIED = ("occupancy", "room_type", "year", "version", "size")
MODEL_CODE = re.compile(r"\b(?=[A-Z0-9/-]*\d)(?=[A-Z0-9/-]*[A-Z])[A-Z0-9][A-Z0-9/-]{4,}\b")
QUANTITY = re.compile(r"^\d+(?:[.,]\d+)?[A-Z]{0,4}$")

# Variant words, from the phone rules (Pro / Pro Max / Plus) and the cosmetics
# issues Yake documented (EDT vs EDP, shampoo vs conditioner). For phones any
# difference counts. For cosmetics a group only conflicts when both names name
# a member and they differ, because shops often leave descriptive words out
# ("Dove Krem Stick Deodorant" vs "Dove Deo Stick" is the same product).
PHONE_VARIANTS = {"pro", "max", "plus", "mini", "air", "duo", "ultra", "fold", "flip"}
COSMETIC_VARIANT_GROUPS = {
    "concentration": {"edt", "edp", "edc"},
    "product type": {"sampuan", "krem", "maske", "serum", "tonik", "jel", "kopuk", "sprey", "losyon"},
    "audience": {"erkek", "kadin", "cocuk"},
}
WORD_FORMS = {
    "kremi": "krem", "maskesi": "maske", "jeli": "jel", "kopugu": "kopuk", "spreyi": "sprey",
    "losyonu": "losyon", "men": "erkek", "kids": "cocuk", "cocuklar": "cocuk", "women": "kadin",
}
# Which conflict checks apply to which category.
CONFLICT_CHECKS = {
    "phones": ("model_code", "size", "variant_words"),
    "cosmetics": ("size", "variant_words", "other_numbers"),
    "dorms": ("occupancy", "room_type"),
    "food": ("size", "other_numbers"),
    "cars": ("year", "version"),
}


# ---------------------------------------------------------------- data

def read_table(path):
    if path.suffix == ".xlsx":
        return pd.read_excel(path, sheet_name=0, dtype=str, keep_default_na=False)
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def load_phone_pairs():
    """The iPhone pairs, in the same scope as compare_algorithms.py."""
    pairs = read_table(MANUAL / "phone_pairs_manual.csv")
    in_scope = (
        pairs["beymen_name"].map(phone_rules.extract_model).ne("")
        & pairs["pozitif_name"].map(phone_rules.extract_model).ne("")
    )
    pairs = pairs[in_scope]
    return pd.DataFrame({
        "pair_id": pairs["pair_id"],
        "category": "phones",
        "source_file": "phone_pairs_manual.csv",
        "shop_a": "Beymen",
        "name_a": pairs["beymen_name"],
        "shop_b": "Pozitif",
        "name_b": pairs["pozitif_name"],
        "manual_label": pairs["manual_label"],
    })


def load_category_pairs(category, path):
    pairs = read_table(path)
    table = pairs[["pair_id", "shop_a", "name_a", "shop_b", "name_b", "manual_label"]].copy()
    table.insert(1, "category", category)
    table.insert(2, "source_file", f"{path.parent.name}/{path.name}")
    for field in SUPPLIED:
        for side in ("a", "b"):
            column = f"{field}_{side}"
            table[column] = pairs[column] if column in pairs else ""
    return table


def load_all_pairs():
    """Every labelled pair, with 'unsure' and unlabelled rows removed."""
    sources = [
        ("cosmetics", MANUAL / "cosmetics" / "cosmetics_pairs_manual.csv"),
        ("cosmetics", INDEPENDENT_FILE),
        ("dorms", MANUAL / "dorms" / "dorm_pairs_manual.csv"),
        ("cars", MANUAL / "cars" / "cars_pairs_manual.csv"),
        ("food", MANUAL / "food" / "food_pairs_manual.csv"),
    ]
    tables = [load_phone_pairs()]
    for category, path in sources:
        if path.exists():
            tables.append(load_category_pairs(category, path))

    pairs = pd.concat(tables, ignore_index=True).fillna("")
    pairs["manual_label"] = (
        pairs["manual_label"].map(category_rules.normalize).replace("", "not labelled yet")
    )
    counts = pairs.groupby(["source_file", "manual_label"]).size().unstack(fill_value=0)

    labelled = pairs["manual_label"].isin({"same", "different", "comparable"})
    pairs = pairs[labelled].reset_index(drop=True)
    pairs["is_match"] = pairs["manual_label"].eq("same").astype(int)
    pairs["independent"] = pairs["source_file"].eq(
        f"{INDEPENDENT_FILE.parent.name}/{INDEPENDENT_FILE.name}"
    )
    return pairs, counts


# ---------------------------------------------------------------- features

def clean(name, category):
    if category == "phones":
        return phone_rules.clean_name(name)
    return category_rules.clean_name(name, category)


def numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def other_numbers(text):
    """Numbers that are not the package size or SPF, such as shade numbers (402 vs 404)."""
    text = re.sub(r"(?:\d+\s*[x×]\s*)?\d+(?:\.\d+)?\s*(?:ml|kg|g|l|adet)\b", " ", text)
    text = re.sub(r"\bspf\s*\d+", " ", text)
    return {str(float(n)) for n in re.findall(r"\b\d+(?:\.\d+)?\b", text)}


def size_agreement(text_a, text_b):
    """Sizes only conflict when both are in the same unit: '8 adet' vs '22.4 g' is unknown, not a conflict."""
    a, b = category_rules.package_size(text_a), category_rules.package_size(text_b)
    if not a or not b or a[0] != b[0]:
        return 0
    return 1 if a == b else -1


def variant_agreement(text_a, text_b, category):
    words_a = {WORD_FORMS.get(w, w) for w in text_a.split()}
    words_b = {WORD_FORMS.get(w, w) for w in text_b.split()}
    if category == "phones":
        return 1 if words_a & PHONE_VARIANTS == words_b & PHONE_VARIANTS else -1
    if category == "cosmetics":
        for group in COSMETIC_VARIANT_GROUPS.values():
            in_a, in_b = words_a & group, words_b & group
            if in_a and in_b and in_a != in_b:
                return -1
        return 1
    return 0


def model_codes(name):
    """Manufacturer codes such as MYEA3TU/A; quantities such as 256GB or 150ML are not codes."""
    codes = MODEL_CODE.findall(str(name).upper())
    return {code for code in codes if not QUANTITY.match(code)}


def agreement(left, right):
    """1 when both sides give a value and agree, -1 when they disagree, 0 when one is silent."""
    if not left or not right:
        return 0
    return 1 if left == right else -1


def overlap(left, right):
    if not left and not right:
        return 1.0
    return len(left & right) / len(left | right)


def attribute_checks(row):
    """Agreement (1 / -1 / 0) of every critical attribute the two listings expose."""
    category = row["category"]
    a, b = clean(row["name_a"], category), clean(row["name_b"], category)
    codes_a, codes_b = model_codes(row["name_a"]), model_codes(row["name_b"])
    numbers_a, numbers_b = other_numbers(a), other_numbers(b)
    checks = {
        "model_code": 0 if not codes_a or not codes_b else 1 if codes_a & codes_b else -1,
        "size": size_agreement(a, b),
        "variant_words": variant_agreement(a, b, category),
        "other_numbers": (
            0 if not numbers_a or not numbers_b else 1 if numbers_a & numbers_b else -1
        ),
    }
    for field in ("occupancy", "room_type", "year", "version"):
        checks[field] = agreement(
            category_rules.normalize(row.get(f"{field}_a", "")),
            category_rules.normalize(row.get(f"{field}_b", "")),
        )
    return checks


def conflict_reason(row, checks=None):
    """The first critical conflict for this category, or '' when there is none."""
    checks = checks or attribute_checks(row)
    for check in CONFLICT_CHECKS[row["category"]]:
        if checks[check] == -1:
            return f"{check.replace('_', ' ')} conflict"
    return ""


def pair_features(row, tfidf):
    """The numbers the model learns from. Every value is computed from the two listings only."""
    category = row["category"]
    a, b = clean(row["name_a"], category), clean(row["name_b"], category)
    words_a, words_b = set(a.split()), set(b.split())
    vectors = tfidf.transform([a, b])
    checks = attribute_checks(row)

    features = {
        "token_sort": fuzz.token_sort_ratio(a, b) / 100,
        "token_set": fuzz.token_set_ratio(a, b) / 100,
        "partial": fuzz.partial_ratio(a, b) / 100,
        "tfidf_cosine": float(vectors[0].multiply(vectors[1]).sum()),
        "word_overlap": overlap(words_a, words_b),
        "length_ratio": min(len(a), len(b)) / max(len(a), len(b), 1),
        "same_first_word": float(a.split()[:1] == b.split()[:1]),
        "number_overlap": overlap(numbers(a), numbers(b)),
        "critical_conflict": float(bool(conflict_reason(row, checks))),
    }
    for check, value in checks.items():
        features[f"{check}_agreement"] = value
    for name in CATEGORIES:
        features[f"is_{name}"] = float(category == name)
    return features


def feature_table(pairs, tfidf):
    table = pd.DataFrame([pair_features(row, tfidf) for row in pairs.to_dict("records")])
    table.index = pairs.index
    return table


def fit_tfidf(pairs):
    names = [clean(row["name_a"], row["category"]) for row in pairs.to_dict("records")]
    names += [clean(row["name_b"], row["category"]) for row in pairs.to_dict("records")]
    return TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True).fit(names)


# ---------------------------------------------------------------- split

def listing_keys(pairs):
    a = [(c, s, clean(n, c)) for c, s, n in zip(pairs["category"], pairs["shop_a"], pairs["name_a"])]
    b = [(c, s, clean(n, c)) for c, s, n in zip(pairs["category"], pairs["shop_b"], pairs["name_b"])]
    return a, b


def connected_groups(keys_a, keys_b):
    """Pairs that share a listing, directly or through other pairs, get the same group number."""
    parent = {}

    def root(key):
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for a, b in zip(keys_a, keys_b):
        parent[root(a)] = root(b)
    roots = [root(a) for a in keys_a]
    numbering = {key: number for number, key in enumerate(dict.fromkeys(roots))}
    return np.array([numbering[key] for key in roots])


def split_category(pairs, rng):
    """
    Returns 'train', 'test' or 'dropped' for each pair of one category.

    Normally whole groups of connected pairs go to one side. When one group
    holds most pairs (the dorm rooms are compared with each other many
    times), listings are assigned instead and pairs that would join a
    training listing with a test listing are dropped.
    """
    keys_a, keys_b = listing_keys(pairs)
    groups = connected_groups(keys_a, keys_b)
    sizes = np.bincount(groups)
    positives = pairs["is_match"].to_numpy()

    best, best_score = None, None
    for _ in range(200):
        if sizes.max() <= 0.5 * len(pairs):
            order = rng.permutation(len(sizes))
            test_groups, count = set(), 0
            for group in order:
                if count >= TEST_SHARE * len(pairs):
                    break
                test_groups.add(group)
                count += sizes[group]
            split = np.where(np.isin(groups, list(test_groups)), "test", "train")
        else:
            listings = sorted(set(keys_a) | set(keys_b))
            in_test = {key: rng.random() < 0.4 for key in listings}
            test_a = np.array([in_test[k] for k in keys_a])
            test_b = np.array([in_test[k] for k in keys_b])
            split = np.where(test_a & test_b, "test", np.where(~test_a & ~test_b, "train", "dropped"))

        kept = split != "dropped"
        test_share = (split == "test").sum() / max(kept.sum(), 1)
        positive_share = (
            positives[split == "test"].sum() / positives.sum() if positives.sum() else test_share
        )
        score = abs(test_share - TEST_SHARE) + abs(positive_share - TEST_SHARE) + (1 - kept.mean())
        if best_score is None or score < best_score:
            best, best_score = split, score
    return best


def make_split(pairs):
    """Each category gets its own random seed, so adding a category never reshuffles the others."""
    split = pd.Series("independent test", index=pairs.index)
    development = pairs[~pairs["independent"]]
    for category, part in development.groupby("category"):
        rng = np.random.default_rng([SEED, sum(category.encode())])
        split[part.index] = split_category(part, rng)
    return split


# ---------------------------------------------------------------- models

def train_models(features, labels, groups):
    """Tune each model with group cross-validation on the training part only."""
    folds = GroupKFold(n_splits=5)
    candidates = {
        "Logistic Regression": (
            make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")),
            {"logisticregression__C": [0.01, 0.1, 1, 10]},
        ),
        "Random Forest": (
            RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=SEED),
            {"max_depth": [None, 6, 12], "min_samples_leaf": [1, 3, 5]},
        ),
    }
    trained = {}
    for name, (model, grid) in candidates.items():
        search = GridSearchCV(model, grid, scoring="f1", cv=folds)
        search.fit(features, labels, groups=groups)
        probabilities = cross_val_predict(
            search.best_estimator_, features, labels, groups=groups, cv=folds, method="predict_proba"
        )[:, 1]
        trained[name] = {
            "model": search.best_estimator_,
            "settings": search.best_params_,
            "threshold": best_threshold(labels, probabilities),
            "cv_f1": round(float(search.best_score_), 3),
        }
    return trained


def best_threshold(labels, probabilities):
    """The probability cut-off with the best F1 on out-of-fold training predictions."""
    best, best_f1 = 0.5, -1
    for threshold in np.arange(0.20, 0.91, 0.05):
        predicted = probabilities >= threshold
        tp = (predicted & (labels == 1)).sum()
        f1 = 2 * tp / max(predicted.sum() + (labels == 1).sum(), 1)
        if f1 > best_f1:
            best, best_f1 = round(float(threshold), 2), f1
    return best


# ---------------------------------------------------------------- baselines

def phone_rule_decisions(pairs):
    """The existing iPhone Hybrid rule, which needs the cleaned shop listings."""
    phones = pairs[pairs["category"] == "phones"]
    if phones.empty:
        return {}
    import compare_algorithms

    renamed = phones.rename(columns={"name_a": "beymen_name", "name_b": "pozitif_name"})
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        records = compare_algorithms.resolve_pairs(renamed)
    return {
        index: phone_rules.hybrid_decision(a, b, RULE_THRESHOLD)[0] == "same"
        for index, (a, b) in zip(phones.index, records)
    }


def rule_decision(row, similarity):
    """
    The best rule per category in compare_category_algorithms.py: Hybrid for
    cosmetics, Attributes for dorms and cars. Food has no rule of its own yet,
    so it uses the packaged-goods (cosmetics) Hybrid rule: same brand, same
    size and numbers, similar name.
    """
    category = "cosmetics" if row["category"] == "food" else row["category"]
    supplied = {
        side: {"name": row[f"name_{side}"], **{f: row.get(f"{f}_{side}", "") for f in SUPPLIED}}
        for side in ("a", "b")
    }
    method = "hybrid" if category == "cosmetics" else "attributes"
    decision, _ = category_rules.category_decision(
        category, supplied["a"], supplied["b"], method, similarity, RULE_THRESHOLD
    )
    return decision == "same"


def baseline_predictions(pairs, features):
    phone_results = phone_rule_decisions(pairs)
    rules = [
        phone_results[index] if row["category"] == "phones"
        else rule_decision(row, features.loc[index, "token_sort"])
        for index, row in pairs.iterrows()
    ]
    cleaned_a = [clean(n, c) for n, c in zip(pairs["name_a"], pairs["category"])]
    cleaned_b = [clean(n, c) for n, c in zip(pairs["name_b"], pairs["category"])]
    return pd.DataFrame({
        "Exact name": [a == b for a, b in zip(cleaned_a, cleaned_b)],
        "RapidFuzz cleaned": features["token_sort"] >= RULE_THRESHOLD,
        "TF-IDF cleaned": features["tfidf_cosine"] >= RULE_THRESHOLD,
        "Rules (best per category)": rules,
    }, index=pairs.index)


def all_predictions(pairs, features, models):
    """Baselines, both models, and both models with the conflict check on the same pairs."""
    predictions = baseline_predictions(pairs, features)
    probabilities = {}
    no_conflict = features["critical_conflict"].eq(0)
    for name, result in models.items():
        probabilities[name] = result["model"].predict_proba(features)[:, 1]
        predictions[name] = probabilities[name] >= result["threshold"]
        predictions[f"{name} + conflict check"] = predictions[name] & no_conflict
    return predictions, probabilities


# ---------------------------------------------------------------- scoring

def scores(truth, predicted):
    truth, predicted = np.asarray(truth, bool), np.asarray(predicted, bool)
    tp = int((truth & predicted).sum())
    fp = int((~truth & predicted).sum())
    fn = int((truth & ~predicted).sum())
    tn = int((~truth & ~predicted).sum())
    precision = tp / (tp + fp) if tp + fp else np.nan
    recall = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else np.nan
    return {
        "pairs": len(truth), "matches": int(truth.sum()),
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "precision": round(precision, 3), "recall": round(recall, 3), "F1": round(f1, 3),
        "accuracy": round((tp + tn) / len(truth), 3),
    }


def comparison_table(pairs, predictions, test_set):
    rows = []
    for method in predictions:
        for category, part in [("all", pairs)] + list(pairs.groupby("category")):
            rows.append({
                "test_set": test_set, "method": method, "category": category,
                **scores(part["is_match"], predictions.loc[part.index, method]),
            })
    return pd.DataFrame(rows)


def prediction_detail(pairs, features, predictions, probabilities):
    detail = pairs[["pair_id", "split", "category", "shop_a", "name_a", "shop_b", "name_b", "manual_label"]].copy()
    detail["conflict_found"] = [conflict_reason(row) for row in pairs.to_dict("records")]
    for name, values in probabilities.items():
        detail[f"{name} probability"] = values.round(3)
    for method in predictions:
        detail[method] = np.where(predictions[method], "same", "not same")
    return detail


# ---------------------------------------------------------------- run

COLUMNS = ["pairs", "matches", "TP", "FP", "FN", "TN", "precision", "recall", "F1", "accuracy"]


def train_and_evaluate():
    pairs, label_counts = load_all_pairs()
    pairs["split"] = make_split(pairs)
    train = pairs[pairs["split"] == "train"]

    tfidf = fit_tfidf(train)
    features = feature_table(pairs, tfidf)
    keys_a, keys_b = listing_keys(train)
    groups = connected_groups(keys_a, keys_b)
    models = train_models(features.loc[train.index], train["is_match"].to_numpy(), groups)

    evaluated = pairs[pairs["split"].isin(["test", "independent test"])]
    predictions, probabilities = all_predictions(evaluated, features.loc[evaluated.index], models)
    tables = [
        comparison_table(evaluated[evaluated["split"] == name], predictions, name)
        for name in ("test", "independent test")
        if (evaluated["split"] == name).any()
    ]
    comparison = pd.concat(tables, ignore_index=True)

    # Chosen on training cross-validation only, never on test results.
    best_name = max(models, key=lambda name: models[name]["cv_f1"])
    best = models[best_name]

    OUTPUT.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "version": VERSION,
        "model_name": best_name,
        "model": best["model"],
        "threshold": best["threshold"],
        "tfidf": tfidf,
        "features": list(features.columns),
    }, MODEL_FILE)

    comparison.to_csv(OUTPUT / "ml_comparison.csv", index=False, encoding="utf-8-sig")
    pairs[["pair_id", "category", "source_file", "manual_label", "split"]].to_csv(
        OUTPUT / "ml_split.csv", index=False, encoding="utf-8-sig"
    )
    detail = prediction_detail(evaluated, features.loc[evaluated.index], predictions, probabilities)
    detail.to_csv(OUTPUT / "ml_test_predictions.csv", index=False, encoding="utf-8-sig")

    final = f"{best_name} + conflict check"
    wrong = detail[final].eq("same") != evaluated["is_match"].astype(bool)
    errors = detail[wrong].copy()
    errors.insert(0, "error", np.where(errors["manual_label"].eq("same"), "missed match (FN)", "wrong match (FP)"))
    errors.to_csv(OUTPUT / "ml_errors.csv", index=False, encoding="utf-8-sig")

    feature_importance(models, features.columns).to_csv(
        OUTPUT / "ml_feature_importance.csv", index=False, encoding="utf-8-sig"
    )

    split_counts = pairs.groupby(["category", "split", "is_match"]).size().unstack(fill_value=0)
    run = {
        "version": VERSION,
        "seed": SEED,
        "label_policy": "same = match; different and comparable = not a match; unsure excluded",
        "labelled_pairs_used": len(pairs),
        "split_counts": {f"{c}/{s}": int(n) for (c, s), n in pairs.groupby(["category", "split"]).size().items()},
        "split_policy": "No listing appears in both training and test pairs; the independent set is never used for training",
        "models": {name: {k: v for k, v in r.items() if k != "model"} for name, r in models.items()},
        "saved_model": best_name,
        "final_method": final,
        "conflict_checks": {k: list(v) for k, v in CONFLICT_CHECKS.items()},
        "rule_threshold": RULE_THRESHOLD,
    }
    (OUTPUT / "ml_run.json").write_text(json.dumps(run, indent=2, default=str), encoding="utf-8")

    print("Labels per file (unsure and unlabelled rows are not used):")
    print(label_counts.to_string())
    print("\nPairs per category and split (columns: 0 = not a match, 1 = match):")
    print(split_counts.to_string())
    for name, result in models.items():
        print(f"\n{name}: settings {result['settings']}, threshold {result['threshold']}, "
              f"cross-validated F1 on training {result['cv_f1']}")
    for test_set in comparison["test_set"].unique():
        part = comparison[comparison["test_set"] == test_set]
        print(f"\n{test_set.capitalize()} results, all categories together:")
        overall = part[part["category"] == "all"].set_index("method")[COLUMNS]
        print(overall.sort_values("F1", ascending=False).to_string())
        print(f"\n{test_set.capitalize()} F1 per category:")
        print(part.pivot(index="method", columns="category", values="F1").to_string())
    print(f"\nSaved model: {best_name} (used with the conflict check) -> {MODEL_FILE}")
    print(f"All outputs in {OUTPUT}")


def feature_importance(models, columns):
    forest = models["Random Forest"]["model"]
    logistic = models["Logistic Regression"]["model"].named_steps["logisticregression"]
    return pd.DataFrame({
        "feature": columns,
        "random_forest_importance": forest.feature_importances_.round(4),
        "logistic_regression_weight": logistic.coef_[0].round(4),
    }).sort_values("random_forest_importance", ascending=False)


def load_model(path=MODEL_FILE):
    return joblib.load(path)


def score_pair(saved, name_a, name_b, category):
    """Match probability and any critical conflict for one pair, using a saved model."""
    row = {"category": category, "name_a": name_a, "name_b": name_b}
    features = pd.DataFrame([pair_features(row, saved["tfidf"])])[saved["features"]]
    probability = float(saved["model"].predict_proba(features)[0, 1])
    return probability, conflict_reason(row), features


def predict(name_a, name_b, category):
    saved = load_model()
    probability, conflict, features = score_pair(saved, name_a, name_b, category)
    if conflict:
        decision = f"not the same ({conflict})"
    else:
        decision = "same" if probability >= saved["threshold"] else "not the same (probability below threshold)"
    print(f"{saved['model_name']} ({saved['version']})")
    print(f"  probability of a match: {probability:.3f}  (threshold {saved['threshold']})")
    print(f"  decision: {decision}")
    shown = ["token_sort", "tfidf_cosine", "word_overlap", "number_overlap"]
    shown += [c for c in features if c.endswith("_agreement") and features.iloc[0][c] != 0]
    print("  evidence:", {c: round(float(features.iloc[0][c]), 3) for c in shown})


def main():
    parser = argparse.ArgumentParser(description="Train or use the supervised matching model.")
    parser.add_argument("--predict", nargs=2, metavar=("NAME_A", "NAME_B"))
    parser.add_argument("--category", choices=CATEGORIES, default="cosmetics")
    args = parser.parse_args()
    if args.predict:
        predict(*args.predict, args.category)
    else:
        train_and_evaluate()


if __name__ == "__main__":
    main()
