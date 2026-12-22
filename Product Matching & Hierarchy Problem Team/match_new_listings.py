"""Match a batch of newly imported listings (a file from Fatima) using the generic matcher's results.

Run generic_matcher.py first: it compares every listing in the cleaned data, old and new. This script
picks out the new listings and writes one row per listing for the database:

    python match_new_listings.py --batch fiyatto_expansion_99237.csv

Each new listing gets one status:
    joins_existing_group  same product as listings already in the catalogue: add it to that group
    new_group             same product as other new listings only: a new group
    review                a possible match that a person has to check (the candidate is given)
    no_match              no other shop sells it: it stays its own product

Existing groups are never changed here. The model probability is evidence only, never the decision alone.
"""
import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "data" / "results" / "generic"


def main():
    parser = argparse.ArgumentParser(description="Per-listing matching export for a batch of new listings.")
    parser.add_argument("--batch", required=True, help="Fatima's CSV of newly imported listings")
    args = parser.parse_args()
    batch_file = Path(args.batch)

    batch = pd.read_csv(batch_file, dtype=str, keep_default_na=False)
    groups = pd.read_csv(RESULTS / "canonical_groups.csv", dtype=str, keep_default_na=False)
    pairs = pd.read_csv(RESULTS / "matching_predictions.csv", dtype=str, keep_default_na=False)
    run = json.loads((RESULTS / "matching_run.json").read_text(encoding="utf-8"))

    new = set(batch["listing_id"])
    groups["is_new"] = groups["listing_key"].isin(new)
    old_in_group = groups.groupby("group_id")["is_new"].apply(lambda s: (~s).sum())
    group_of = groups.set_index("listing_key")

    # The best review candidate of each new listing: the pair with the highest similarity.
    review = pairs[pairs["decision"] == "review"].copy()
    review["similarity"] = pd.to_numeric(review["similarity"], errors="coerce").fillna(1.0)
    review = review.sort_values("similarity", ascending=False)
    candidate = {}
    for pair in review.itertuples():
        for mine, other, other_name, other_shop in (
                (pair.listing_key_a, pair.listing_key_b, pair.name_b, pair.source_id_b),
                (pair.listing_key_b, pair.listing_key_a, pair.name_a, pair.source_id_a)):
            if mine in new and mine not in candidate:
                candidate[mine] = (pair, other, other_name, other_shop)

    rows = []
    for item in batch.itertuples():
        row = {"db_listing_id": item.db_listing_id, "db_product_id": item.db_product_id,
               "retailer": item.retailer, "listing_id": item.listing_id, "name": item.name,
               "database_category": item.database_category,
               "status": "no_match", "group_identity_key": "", "group_id_in_run": "",
               "listings_in_group": "", "shops_in_group": "", "method": "", "reason": "",
               "ml_probability": "", "candidate_retailer": "", "candidate_listing_id": "",
               "candidate_name": ""}
        if item.listing_id in group_of.index:
            g = group_of.loc[item.listing_id]
            row.update(status="joins_existing_group" if old_in_group[g["group_id"]] else "new_group",
                       group_identity_key=g["identity_key"], group_id_in_run=g["group_id"],
                       listings_in_group=g["listings_in_group"], shops_in_group=g["shops_in_group"],
                       method=g["method"], reason=f"grouped by {g['method']}")
        elif item.listing_id in candidate:
            pair, other, other_name, other_shop = candidate[item.listing_id]
            row.update(status="review", method=pair.method, reason=pair.reason,
                       ml_probability=pair.ml_probability, candidate_retailer=other_shop,
                       candidate_listing_id=other, candidate_name=other_name)
        else:
            row["reason"] = "no listing in another shop matched"
        rows.append(row)

    export = pd.DataFrame(rows)
    export["algorithm_version"] = run["algorithm_version"]
    export["model_version"] = run["settings"]["model"]

    out_dir = RESULTS / "batches"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{batch_file.stem}_matches.csv"
    export.to_csv(out_file, index=False, encoding="utf-8-sig")

    summary = {"batch_file": batch_file.name, "listings": len(export),
               "algorithm_version": run["algorithm_version"], "model_version": run["settings"]["model"],
               "status": export["status"].value_counts().to_dict(),
               "review_by_method": export[export["status"] == "review"]["method"].value_counts().to_dict()}
    (out_dir / f"{batch_file.stem}_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()
