"""
Generic product matcher: every shop, every category.

Reads  ../Data Collection & Processing Team/data/<group>/clean/<shop>_specs.csv
Writes data/results/generic/
    matching_predictions.csv   every compared pair that ended "same" or "review"
    canonical_groups.csv       one row per listing that belongs to a group of same products
    matching_run.json          settings and counts of the run

Steps, in this order. A listing matched in an earlier step is not compared again later.
    1. Barcode     the same valid barcode in two shops            -> same
                   (review instead when the two pack sizes disagree in the same unit)
    2. Model code  tech: same manufacturer code (e.g. MYEA3TU/A)  -> same
                   (review instead when the storage disagrees)
    3. Name        same group + same brand + same pack size: names compared with RapidFuzz.
                   A category conflict (size, shade number, variant word) means "different";
                   outside food and cosmetics also a different version number (Flip 7 /
                   Clip 5, Lite / Lite 2) or colour (siyah / grafit).
                   Score >= 0.90: same. Score 0.80-0.90: the trained model decides
                   (same above its threshold, else review); without a model: review.
    Outlet, display (teşhir) and refurbished listings are never grouped with new ones.
    4. Groups      "same" pairs are joined into groups. A group bigger than MAX_GROUP is
                   suspicious and goes to review instead.

Every listing is identified the way Fatima's database identifies it:
source_id (the shop's id in pricematch.listings) + listing_key (our listing_id).

Run
    python generic_matcher.py                       every group
    python generic_matcher.py --only grocery        one group first (faster test)
    python generic_matcher.py --no-model            rules only
"""

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

import train_model

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "Data Collection & Processing Team" / "data"
OUTPUT = ROOT / "data" / "results" / "generic"
VERSION = "generic-v2"

NAME_SAME = 90          # RapidFuzz token_sort_ratio (0-100) for a confirmed name match
NAME_REVIEW = 80        # below this a pair is not a candidate at all
MAX_GROUP = 15          # a bigger group is more likely a chain of mistakes than one product
MAX_PER_BARCODE = 3     # one barcode on more listings of one shop: the shop's placeholder
CHUNK = 2000            # rows compared at once in step 3 (keeps memory small)

# Which trained-model category and which conflict checks fit each data group.
# The model was trained on phones, cosmetics and food pairs; other groups use rules only.
ML_CATEGORY = {"tech": "phones", "cosmetics": "cosmetics", "health": "cosmetics",
               "grocery": "food", "pet": "food"}
RULE_CATEGORY = {"tech": "phones", "cosmetics": "cosmetics", "health": "cosmetics"}  # else "food"

# Groups where a different version number or colour means a different product.
# Not food (flavours, pack counts) and not cosmetics ('krem', shade numbers have their own check).
VERSION_COLOUR_GROUPS = {"tech", "construction", "homegoods", "hobby", "health", "pet"}

# Words in a (folded) name that mean the item is not sold new.
NOT_NEW = re.compile(r"\b(outlet|teshir|yenilenmis|refurbished|ikinci el|2 el)\b")

# A number followed by one of these is a size or count, not a version: '20 w', '128 gb', '3 lu'.
UNIT_WORDS = {"w", "kw", "gb", "tb", "mb", "mah", "mm", "cm", "m", "mt", "metre", "hz", "ms", "ml",
              "l", "lt", "g", "gr", "kg", "v", "inc", "inch", "in", "btu", "adet", "li", "lu", "lik",
              "luk", "parca", "x", "cekirdek", "cpu", "gpu", "core", "k", "p", "yas", "ay", "kisilik",
              "watt", "volt", "amper", "a", "db", "fps", "bit"}

# Colour words (folded) and their other forms: 'gok mavisi' -> mavi.
COLOURS = {
    "siyah": "siyah", "black": "siyah", "beyaz": "beyaz", "white": "beyaz",
    "kirmizi": "kirmizi", "red": "kirmizi", "mavi": "mavi", "mavisi": "mavi", "blue": "mavi",
    "lacivert": "lacivert", "navy": "lacivert", "yesil": "yesil", "yesili": "yesil",
    "green": "yesil", "sari": "sari", "sarisi": "sari", "yellow": "sari", "turuncu": "turuncu",
    "orange": "turuncu", "mor": "mor", "purple": "mor", "pembe": "pembe", "pink": "pembe",
    "gri": "gri", "grisi": "gri", "grey": "gri", "gray": "gri", "grafit": "grafit",
    "antrasit": "antrasit", "gumus": "gumus", "silver": "gumus", "altin": "altin", "gold": "altin",
    "kahverengi": "kahverengi", "kahve": "kahverengi", "brown": "kahverengi", "bej": "bej",
    "beige": "bej", "bordo": "bordo", "lila": "lila", "turkuaz": "turkuaz", "fusya": "fusya",
}

# Our file name -> retailer id in Fatima's database (her retailer list, 2026-12-12).
# Shops not listed here use the same id as the file name. Confirm with her.
SOURCE_IDS = {
    "afeks": "afeksyapimarket", "pozitif": "pozitifteknoloji", "vatan": "vatancomputer",
    "zuhalmuzik": "zuhal_muzik", "lcwhome": "lcwaikiki", "sanatyapi": "sanatyapionline",
    "tasciyapi": "tasciyapimarket",
}

COLUMNS = ["listing_id", "retailer", "name", "brand", "barcode", "model_code",
           "amount", "base_unit", "storage_gb", "url"]


# ---------------------------------------------------------------- reading and cleaning

def fold(value):
    """Lower case, Turkish letters folded, punctuation removed: 'Şampuan-400ML' -> 'sampuan 400ml'."""
    value = str(value or "").replace("İ", "i").replace("ı", "i").casefold()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w.]+", " ", value).split())


def valid_barcode(value):
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) not in (8, 12, 13, 14) or len(set(digits)) == 1:
        return ""
    return digits


def size_key(row):
    """Pack size ('500 g') or storage ('256 gb'), or '' when unknown."""
    try:
        if row["amount"] and row["base_unit"]:
            return f"{float(row['amount']):g} {row['base_unit']}"
        if row["storage_gb"]:
            return f"{float(row['storage_gb']):g} gb"
    except ValueError:
        pass
    return ""


def version_tokens(name):
    """Folded words with letters and digits split apart: 'JBL Flip7' -> ['jbl', 'flip', '7']."""
    return re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", fold(name).replace(".", " ")).split()


def versions(tokens):
    """Short numbers that name a model or version (Flip 7, Lite 2, M5), not sizes or counts."""
    found = {}
    for k, token in enumerate(tokens):
        following = tokens[k + 1] if k + 1 < len(tokens) else ""
        if token.isdigit() and len(token) <= 2 and following not in UNIT_WORDS:
            found[str(int(token))] = tokens[k - 1] if k else ""   # number: the word before it
    return found


def version_conflict(name_a, name_b):
    tokens_a, tokens_b = version_tokens(name_a), version_tokens(name_b)
    va, vb = versions(tokens_a), versions(tokens_b)
    if set(va) - set(vb) and set(vb) - set(va):
        return True                                   # Flip 7 / Clip 5
    for mine, other_tokens, other in ((va, tokens_b, vb), (vb, tokens_a, va)):
        for number, before in mine.items():
            # 'Lite 2' against a name that has 'Lite' but no 2 anywhere
            if number not in other and len(before) >= 2 and not before.isdigit() and before in other_tokens:
                return True
    return False


def colour_conflict(name_a, name_b):
    ca = {COLOURS[w] for w in fold(name_a).split() if w in COLOURS}
    cb = {COLOURS[w] for w in fold(name_b).split() if w in COLOURS}
    return bool(ca and cb and not ca & cb)


def load_listings(only):
    frames, duplicates = [], 0
    for path in sorted(DATA.glob("*/clean/*_specs.csv")):
        group = path.parent.parent.name
        if only and group not in only:
            continue
        shop = path.name.removesuffix("_specs.csv")
        specs = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        if "quality_status" in specs:
            specs = specs[specs["quality_status"].str.strip() != "exclude"]
        specs = specs.reindex(columns=COLUMNS, fill_value="")
        specs["group"] = group
        specs["shop"] = shop
        specs["source_id"] = SOURCE_IDS.get(shop, shop)
        frames.append(specs)
    listings = pd.concat(frames, ignore_index=True)

    # D&R has a tech and a hobby file under one shop id; a listing may be in both.
    before = len(listings)
    listings = listings.drop_duplicates(["source_id", "listing_id"]).reset_index(drop=True)
    duplicates = before - len(listings)

    listings["brand_key"] = listings["brand"].map(fold).str.replace(" ", "")
    listings["barcode_key"] = listings["barcode"].map(valid_barcode)
    listings["code_key"] = listings["model_code"].str.strip().str.upper().where(
        listings["model_code"].str.strip().str.len() >= 4, "")
    listings["size_key"] = listings.apply(size_key, axis=1)
    listings["condition"] = listings["name"].map(lambda n: "outlet" if NOT_NEW.search(fold(n)) else "new")
    return listings, duplicates


# ---------------------------------------------------------------- the three steps

class Results:
    """Collects pair decisions and which listings are already matched."""

    def __init__(self, listings):
        self.listings = listings
        self.pairs = []
        self.matched = set()        # row numbers already in a "same" pair
        self.counts = Counter()

    def add(self, i, j, method, decision, reason, similarity="", probability=""):
        a, b = self.listings.loc[i], self.listings.loc[j]
        self.pairs.append({
            "method": method, "decision": decision, "similarity": similarity,
            "ml_probability": probability, "reason": reason, "group": a["group"],
            "source_id_a": a["source_id"], "listing_key_a": a["listing_id"], "name_a": a["name"],
            "source_id_b": b["source_id"], "listing_key_b": b["listing_id"], "name_b": b["name"],
            "row_a": i, "row_b": j,
        })
        self.counts[f"{method}_{decision}"] += 1
        if decision == "same":
            self.matched.update((i, j))


def match_by_key(results, key, method, conflict_column, conflict_label):
    """Steps 1 and 2: listings from two or more shops that share a key are the same product.

    The first listing of the key is paired with each of the others (enough to form the group)."""
    listings = results.listings
    candidates = listings[(listings[key] != "") & ~listings.index.isin(results.matched)]
    for (value, _), rows in candidates.groupby([key, "condition"]):
        if rows["shop"].nunique() < 2:
            continue
        if rows["shop"].value_counts().max() > MAX_PER_BARCODE:
            results.counts[f"{method}_placeholder_skipped"] += 1
            continue
        first, *others = rows.index
        for other in others:
            a, b = listings.loc[first, conflict_column], listings.loc[other, conflict_column]
            # only a conflict in the same unit: '25 adet' vs '50 g' is unknown, not a difference
            if a and b and a != b and a.split()[-1] == b.split()[-1]:
                results.add(first, other, method, "review", f"same {method}, {conflict_label} differs ({a} / {b})")
            else:
                results.add(first, other, method, "same", f"same {method} {value}")


def best_pairs(names_a, names_b):
    """Mutual best name matches between two shops: (index in a, index in b, score)."""
    best_for_b = {}   # j: (score, i)
    best_for_a = {}   # i: (score, j)
    for start in range(0, len(names_a), CHUNK):
        scores = process.cdist(names_a[start:start + CHUNK], names_b, scorer=fuzz.token_sort_ratio,
                               score_cutoff=NAME_REVIEW, dtype="uint8", workers=-1)
        for offset, row in enumerate(scores):
            j = int(row.argmax())
            if row[j]:
                best_for_a[start + offset] = (int(row[j]), j)
        for j, i in enumerate(scores.argmax(axis=0)):
            score = int(scores[i, j])
            if score and score > best_for_b.get(j, (0, 0))[0]:
                best_for_b[j] = (score, start + int(i))
    return [(i, j, score) for i, (score, j) in best_for_a.items() if best_for_b.get(j, (0, -1))[1] == i]


def match_by_name(results, model):
    """Step 3: within one group, brand and pack size, compare names shop against shop."""
    listings = results.listings
    candidates = listings[(listings["brand_key"] != "") & ~listings.index.isin(results.matched)]
    for (group, _, _, _), block in candidates.groupby(["group", "brand_key", "size_key", "condition"]):
        shops = list(block.groupby("shop"))
        if len(shops) < 2:
            continue
        rule_category = RULE_CATEGORY.get(group, "food")
        ml_category = ML_CATEGORY.get(group) if model else None
        cleaned = {shop: [train_model.clean(n, rule_category) for n in rows["name"]] for shop, rows in shops}
        for x in range(len(shops)):
            for y in range(x + 1, len(shops)):
                (shop_a, rows_a), (shop_b, rows_b) = shops[x], shops[y]
                for i, j, score in best_pairs(cleaned[shop_a], cleaned[shop_b]):
                    row_a, row_b = rows_a.index[i], rows_b.index[j]
                    if row_a in results.matched or row_b in results.matched:
                        continue
                    decide(results, row_a, row_b, score, group, rule_category, ml_category, model)


def decide(results, row_a, row_b, score, group, rule_category, ml_category, model):
    name_a, name_b = results.listings.loc[row_a, "name"], results.listings.loc[row_b, "name"]
    conflict = train_model.conflict_reason({"category": rule_category, "name_a": name_a, "name_b": name_b})
    if not conflict and group in VERSION_COLOUR_GROUPS:
        if version_conflict(name_a, name_b):
            conflict = "version conflict"
        elif colour_conflict(name_a, name_b):
            conflict = "colour conflict"
    if conflict:
        results.counts["name_conflict_different"] += 1
        results.counts[f"name_{conflict.replace(' ', '_')}"] += 1
        return
    similarity = f"{score / 100:.2f}"
    if score >= NAME_SAME:
        results.add(row_a, row_b, "name", "same", f"name score {similarity}, no conflict", similarity)
    elif ml_category:
        probability, _, _ = train_model.score_pair(model, name_a, name_b, ml_category)
        decision = "same" if probability >= model["threshold"] else "review"
        results.add(row_a, row_b, "name", decision,
                    f"name score {similarity}; model probability {probability:.2f} "
                    f"(threshold {model['threshold']:.2f})", similarity, f"{probability:.3f}")
    else:
        results.add(row_a, row_b, "name", "review", f"name score {similarity}, no model for this group",
                    similarity)


# ---------------------------------------------------------------- groups and output

def build_groups(results):
    """Join "same" pairs into groups (union-find); oversized groups go to review."""
    parent = {}

    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    same = [p for p in results.pairs if p["decision"] == "same"]
    for pair in same:
        parent[root(pair["row_a"])] = root(pair["row_b"])
    members = defaultdict(list)
    for row in parent:
        members[root(row)].append(row)

    order = {"barcode": 0, "model_code": 1, "name": 2}
    first_method = {}
    for pair in same:
        r = root(pair["row_a"])
        if order[pair["method"]] < order.get(first_method.get(r), 9):
            first_method[r] = pair["method"]

    listings, rows, group_id = results.listings, [], 0
    for r, member_rows in members.items():
        if len(member_rows) > MAX_GROUP:
            for pair in same:
                if root(pair["row_a"]) == r:
                    pair["decision"] = "review"
                    pair["reason"] += f"; group of {len(member_rows)} listings is too big to trust"
            results.counts["groups_too_big"] += 1
            continue
        group_id += 1
        first = listings.loc[member_rows[0]]
        method = first_method[r]
        if method == "barcode":
            identity = f"barcode:{first['barcode_key']}"
        elif method == "model_code":
            identity = f"code:{first['brand_key']}|{first['code_key']}"
        else:
            identity = f"name:{first['group']}|{first['brand_key']}|{first['size_key']}|{first['listing_id']}"
        if first["condition"] != "new":
            identity += f"|{first['condition']}"
        shops = listings.loc[member_rows, "shop"].nunique()
        for row in member_rows:
            item = listings.loc[row]
            rows.append({
                "group_id": group_id, "identity_key": identity, "method": method,
                "group": item["group"], "listings_in_group": len(member_rows), "shops_in_group": shops,
                "source_id": item["source_id"], "listing_key": item["listing_id"],
                "retailer": item["retailer"], "condition": item["condition"],
                "name": item["name"], "brand": item["brand"],
                "barcode": item["barcode_key"], "url": item["url"],
            })
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Match every shop's listings across all categories.")
    parser.add_argument("--only", nargs="*", help="data groups to match, e.g. grocery cosmetics")
    parser.add_argument("--no-model", action="store_true", help="rules only, without the trained model")
    args = parser.parse_args()

    model = None
    if not args.no_model and train_model.MODEL_FILE.exists():
        model = train_model.load_model()

    listings, duplicates = load_listings(set(args.only or []))
    print(f"Loaded {len(listings)} listings from {listings['shop'].nunique()} shops "
          f"({duplicates} duplicate listings skipped)")

    results = Results(listings)
    match_by_key(results, "barcode_key", "barcode", "size_key", "pack size")
    print("Step 1 barcode:", results.counts["barcode_same"], "same,", results.counts["barcode_review"], "review")
    match_by_key(results, "code_key", "model_code", "size_key", "storage")
    print("Step 2 model code:", results.counts["model_code_same"], "same,", results.counts["model_code_review"], "review")
    match_by_name(results, model)
    print("Step 3 name:", results.counts["name_same"], "same,", results.counts["name_review"], "review,",
          results.counts["name_conflict_different"], "rejected by a conflict")
    groups = build_groups(results)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    predictions = pd.DataFrame(results.pairs).drop(columns=["row_a", "row_b"], errors="ignore")
    predictions.insert(0, "algorithm_version", VERSION)
    predictions.to_csv(OUTPUT / "matching_predictions.csv", index=False, encoding="utf-8-sig")
    groups.to_csv(OUTPUT / "canonical_groups.csv", index=False, encoding="utf-8-sig")

    summary = {
        "algorithm_version": VERSION,
        "settings": {"name_same": NAME_SAME / 100, "name_review": NAME_REVIEW / 100, "max_group": MAX_GROUP,
                     "max_listings_per_barcode_per_shop": MAX_PER_BARCODE,
                     "model": model["version"] if model else "not used"},
        "groups_matched": sorted(listings["group"].unique()),
        "listings": len(listings),
        "duplicate_listings_skipped": duplicates,
        "counts": dict(results.counts),
        "product_groups": int(groups["group_id"].nunique()) if len(groups) else 0,
        "listings_in_groups": len(groups),
        "groups_per_category": groups.groupby("group")["group_id"].nunique().to_dict() if len(groups) else {},
        "source_id_mapping": SOURCE_IDS,
    }
    (OUTPUT / "matching_run.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("product_groups", "listings_in_groups", "groups_per_category")},
                     indent=2))
    print(f"Saved in {OUTPUT}")


if __name__ == "__main__":
    main()
