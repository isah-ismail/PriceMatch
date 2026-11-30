"""Exploratory comparison of matching methods across three categories.

Run one category:
    python compare_category_algorithms.py --category cosmetics

Run all categories:
    python compare_category_algorithms.py --category all

This script does not modify the reference CSVs or the iPhone outputs.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from rapidfuzz import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer

from category_matching_rules import (
    VERSION,
    normalize,
    clean_name,
    category_decision,
)


ROOT = Path(__file__).resolve().parent

DATASETS = {
    "cars": ROOT / "data/manual/cars/cars_pairs_manual.csv",
    "cosmetics": ROOT / "data/manual/cosmetics/cosmetics_pairs_manual.csv",
    "dorms": ROOT / "data/manual/dorms/dorm_pairs_manual.csv",
}

ALLOWED_LABELS = {"same", "different", "comparable", "unsure"}

# Only these feature columns may be passed to the category rules.
# manual_label, manual_reason, confidence, prices and candidate scores
# are deliberately excluded from prediction inputs.
FEATURES = {
    "cars": ("year", "condition", "version"),
    "cosmetics": ("size",),
    "dorms": ("occupancy", "room_type"),
}


def load_pairs(path):
    pairs = pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )

    required = {
        "pair_id",
        "shop_a",
        "name_a",
        "shop_b",
        "name_b",
        "manual_label",
    }

    missing = required - set(pairs.columns)
    if missing:
        raise ValueError(
            f"{path.name}: missing columns {sorted(missing)}"
        )

    for column in required:
        pairs[column] = pairs[column].str.strip()

    for column in ("pair_id", "name_a", "name_b"):
        if pairs[column].eq("").any():
            raise ValueError(f"{path.name}: blank {column}")

    if pairs["pair_id"].duplicated().any():
        raise ValueError(f"{path.name}: duplicate pair IDs")

    pairs["manual_label"] = pairs["manual_label"].map(normalize)
    invalid = set(pairs["manual_label"]) - ALLOWED_LABELS

    if invalid:
        raise ValueError(f"Invalid reference labels: {sorted(invalid)}")

    if "confidence" not in pairs:
        pairs["confidence"] = ""

    pairs["confidence"] = pairs["confidence"].map(normalize)

    return pairs


def feature_record(row, side, category):
    record = {"name": row[f"name_{side}"]}

    for field in FEATURES[category]:
        record[field] = row.get(f"{field}_{side}", "")

    return record


def record_signature(row, side, category):
    """Include supplied features when detecting repeated pairs."""
    return (
        normalize(row[f"shop_{side}"]),
        clean_name(row[f"name_{side}"], category),
        *(
            normalize(row.get(f"{field}_{side}", ""))
            for field in FEATURES[category]
        ),
    )


def deduplicate_pairs(pairs, category):
    """Treat reversed pairs as equivalent; reject conflicting labels."""
    seen = {}
    keep = []
    duplicates = []

    for index, row in pairs.iterrows():
        endpoints = [
            record_signature(row, "a", category),
            record_signature(row, "b", category),
        ]
        key = tuple(sorted(endpoints))

        if key not in seen:
            seen[key] = (row["pair_id"], row["manual_label"])
            keep.append(index)
            continue

        previous_id, previous_label = seen[key]

        if previous_label != row["manual_label"]:
            raise ValueError(
                f"Conflicting labels for equivalent pairs: "
                f"{previous_id} and {row['pair_id']}"
            )

        duplicates.append({
            "pair_id": row["pair_id"],
            "retained_pair_id": previous_id,
            "reason": "Equivalent unordered pair and supplied features",
        })

    return pairs.loc[keep].reset_index(drop=True), duplicates


def calculate_tfidf(pairs, category):
    left_names = pairs["name_a"].map(
        lambda name: clean_name(name, category)
    )
    right_names = pairs["name_b"].map(
        lambda name: clean_name(name, category)
    )

    corpus = sorted(
        set(left_names.tolist() + right_names.tolist()) - {""}
    )

    if not corpus:
        raise ValueError("No usable text remains after cleaning")

    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 4),
    )

    # EXPLORATORY: fit on this category's evaluated names.
    # Do not describe these results as independent test performance.
    vectorizer.fit(corpus)

    left_vectors = vectorizer.transform(left_names)
    right_vectors = vectorizer.transform(right_names)

    similarities = np.asarray(
        left_vectors.multiply(right_vectors).sum(axis=1)
    ).ravel()

    return left_names, right_names, similarities


def summarize(group):
    labelled = group.loc[
        group["manual_label"].ne("unsure")
    ].copy()

    if labelled.empty:
        return {
            "evaluated_pairs": 0,
            "unresolved_reference_pairs": len(group),
        }

    truth = labelled["manual_label"].eq("same")
    confirmed = labelled["decision"].eq("same")
    review = labelled["decision"].eq("review")

    tp = int((truth & confirmed).sum())
    fp = int((~truth & confirmed).sum())
    fn = int((truth & ~confirmed).sum())
    tn = int((~truth & ~confirmed).sum())

    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None

    denominator = 2 * tp + fp + fn
    f1 = 2 * tp / denominator if denominator else None

    automatic = ~review
    automatic_accuracy = (
        float(
            (
                confirmed.loc[automatic]
                == truth.loc[automatic]
            ).mean()
        )
        if automatic.any()
        else None
    )

    return {
        "evaluated_pairs": len(labelled),
        "positive_pairs": int(truth.sum()),
        "negative_pairs": int((~truth).sum()),
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "TN": tn,
        "precision": precision,
        "recall": recall,
        "F1": f1,
        "operational_accuracy": (tp + tn) / len(labelled),
        "review_count": int(review.sum()),
        "review_positive_count": int((review & truth).sum()),
        "review_negative_count": int((review & ~truth).sum()),
        "automatic_decision_coverage": float(automatic.mean()),
        "automatic_decision_accuracy": automatic_accuracy,
        "unresolved_reference_pairs": int(
            group["manual_label"].eq("unsure").sum()
        ),
    }


def classify_issue(row):
    if row["manual_label"] == "unsure":
        return "unresolved_reference"

    if row["decision"] == "review":
        return "review_required"

    positive = row["manual_label"] == "same"

    if row["decision"] == "same" and not positive:
        return "false_positive"

    if row["decision"] == "different" and positive:
        return "false_negative"

    return ""


def evaluate_category(category, threshold, exclude_low):
    original = load_pairs(DATASETS[category])
    pairs = original.copy()

    if exclude_low:
        pairs = pairs.loc[
            pairs["confidence"].ne("low")
        ].copy()

    removed_low = len(original) - len(pairs)

    pairs, duplicates = deduplicate_pairs(pairs, category)

    if pairs.empty:
        raise ValueError(f"{category}: no pairs remain")

    clean_a, clean_b, cosine = calculate_tfidf(pairs, category)

    predictions = []

    for index, row in pairs.iterrows():
        raw_a = normalize(row["name_a"])
        raw_b = normalize(row["name_b"])

        raw_score = fuzz.token_sort_ratio(raw_a, raw_b) / 100
        cleaned_score = fuzz.token_sort_ratio(
            clean_a.iloc[index],
            clean_b.iloc[index],
        ) / 100

        a = feature_record(row, "a", category)
        b = feature_record(row, "b", category)

        attribute, attribute_reason = category_decision(
            category,
            a,
            b,
            method="attributes",
            similarity=cleaned_score,
            threshold=threshold,
        )

        hybrid, hybrid_reason = category_decision(
            category,
            a,
            b,
            method="hybrid",
            similarity=cleaned_score,
            threshold=threshold,
        )

        def binary(score):
            return "same" if score >= threshold else "different"

        methods = {
            "Exact normalized name": (
                "same" if raw_a == raw_b else "different",
                float(raw_a == raw_b),
                "Normalized name equality",
            ),
            "RapidFuzz": (
                binary(raw_score),
                raw_score,
                "Token-sort similarity",
            ),
            "RapidFuzz cleaned": (
                binary(cleaned_score),
                cleaned_score,
                "Category-cleaned token-sort similarity",
            ),
            "TF-IDF cleaned": (
                binary(float(cosine[index])),
                float(cosine[index]),
                "Character TF-IDF cosine similarity",
            ),
            "Attributes": (
                attribute,
                None,
                attribute_reason,
            ),
            "Hybrid": (
                hybrid,
                cleaned_score,
                hybrid_reason,
            ),
        }

        for algorithm, (result, similarity, reason) in methods.items():
            predictions.append({
                "category": category,
                "pair_id": row["pair_id"],
                "algorithm": algorithm,
                "shop_a": row["shop_a"],
                "name_a": row["name_a"],
                "shop_b": row["shop_b"],
                "name_b": row["name_b"],
                "manual_label": row["manual_label"],
                "confidence": row["confidence"],
                "decision": result,
                "similarity": similarity,
                "reason": reason,
                "evaluation_mode": "exploratory",
                "algorithm_version": VERSION,
            })

    predictions = pd.DataFrame(predictions)
    predictions["issue"] = predictions.apply(classify_issue, axis=1)

    summaries = []

    for algorithm, group in predictions.groupby(
        "algorithm", sort=False
    ):
        summaries.append({
            "category": category,
            "algorithm": algorithm,
            **summarize(group),
        })

    summary = pd.DataFrame(summaries)

    if "F1" in summary:
        summary = summary.sort_values(
            ["F1", "precision"],
            ascending=False,
            na_position="last",
        )

    # Separate confidence variants to avoid overwriting another run.
    run_name = (
        "exploratory_without_low_confidence"
        if exclude_low
        else "exploratory_all_confidences"
    )
    threshold_name = f"threshold_{threshold:.3f}".replace(".", "_")

    output = (
        ROOT / "data" / "results" / category
        / run_name / threshold_name
    )
    output.mkdir(parents=True, exist_ok=True)

    summary.to_csv(
        output / "algorithm_comparison.csv",
        index=False,
        encoding="utf-8-sig",
    )

    predictions.to_csv(
        output / "algorithm_predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )

    predictions.loc[predictions["issue"].ne("")].to_csv(
        output / "algorithm_errors.csv",
        index=False,
        encoding="utf-8-sig",
    )

    pd.DataFrame(
        duplicates,
        columns=["pair_id", "retained_pair_id", "reason"],
    ).to_csv(
        output / "duplicate_pairs.csv",
        index=False,
        encoding="utf-8-sig",
    )

    resolved = pairs.loc[pairs["manual_label"].ne("unsure")]
    positive_count = int(resolved["manual_label"].eq("same").sum())

    metadata = {
        "category": category,
        "algorithm_version": VERSION,
        "evaluation_mode": "exploratory",
        "threshold": threshold,
        "source": str(DATASETS[category]),
        "input_pairs": len(original),
        "excluded_low_confidence": removed_low,
        "duplicate_pairs_removed": len(duplicates),
        "unique_pairs": len(pairs),
        "resolved_pairs": len(resolved),
        "positive_pairs": positive_count,
        "unsure_pairs": int(pairs["manual_label"].eq("unsure").sum()),
        "original_label_counts": {
            str(label): int(count)
            for label, count
            in original["manual_label"].value_counts().items()
        },
        "features": {
            "cars": (
                "Model parsed from title; year, condition and version "
                "supplied by comparison CSV. Specification task only."
            ),
            "cosmetics": (
                "Title-derived features and supplied size when available. "
                "Limited brand and variant parser."
            ),
            "dorms": (
                "Supplied occupancy and room class; limited bed/kitchen "
                "extraction from title. Specification task only."
            ),
        }[category],
        "tfidf_fit": (
            "Unique evaluated names within this category. "
            "No independent holdout."
        ),
        "metric_policy": (
            "same versus not confirmed; reviews count against positive "
            "recall and are also reported separately"
        ),
    }

    (output / "evaluation_run.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"\nCATEGORY: {category}")
    print(
        f"Input={len(original)}, "
        f"low-confidence excluded={removed_low}, "
        f"duplicates removed={len(duplicates)}, "
        f"resolved={len(resolved)}, "
        f"positives={positive_count}"
    )

    if positive_count < 10:
        print(
            "CAUTION: very few positive pairs; recall and F1 "
            "will be unstable."
        )

    print("Exploratory results: no independent test split.")
    print(summary.round(3).to_string(index=False))
    print(f"Saved to: {output}")

    return summary


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--category",
        choices=["cars", "cosmetics", "dorms", "all"],
        required=True,
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.80,
    )
    parser.add_argument(
        "--exclude-low-confidence",
        action="store_true",
    )

    args = parser.parse_args()

    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than 0 and at most 1")

    categories = (
        list(DATASETS)
        if args.category == "all"
        else [args.category]
    )

    for category in categories:
        evaluate_category(
            category,
            args.threshold,
            args.exclude_low_confidence,
        )


if __name__ == "__main__":
    main()