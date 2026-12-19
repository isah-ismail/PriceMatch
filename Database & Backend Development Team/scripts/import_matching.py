import csv
import json
import sys
import hashlib
import psycopg2
from pathlib import Path
from collections import Counter
from psycopg2.extras import Json
from decimal import Decimal

BASE = Path.home() / "PriceMatch/Product Matching & Hierarchy Problem Team/data"
RESULTS = BASE / "results"
COMMIT = "--commit" in sys.argv
counts = Counter()

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def clean(value):
    return str(value).strip() if value else None

def version(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

predictions = read_csv(RESULTS / "algorithm_predictions.csv")
matches = read_csv(RESULTS / "product_matches.csv")
reviews = read_csv(RESULTS / "matching_reviews.csv")
metrics = read_csv(RESULTS / "algorithm_comparison.csv")
evaluation = read_json(RESULTS / "evaluation_run.json")
matching = read_json(RESULTS / "matching_run.json")

conn = psycopg2.connect(dbname="enf")
cur = conn.cursor()

try:
    cur.execute("""
        LOCK TABLE
            pricematch.comparison_pairs,
            pricematch.matching_runs,
            pricematch.matching_predictions,
            pricematch.match_reviews
        IN SHARE ROW EXCLUSIVE MODE
    """)

    for table in [
        "comparison_pairs", "matching_runs",
        "matching_predictions", "match_reviews"
    ]:
        cur.execute("SELECT count(*) FROM pricematch." + table)
        assert cur.fetchone()[0] == 0, table + " is not empty"

    cur.execute("""
        SELECT listing_key, listing_id, product_id
        FROM pricematch.v_listings
        WHERE retailer_id IN ('beymen','pozitifteknoloji')
    """)

    listings = {}
    for key, lid, pid in cur.fetchall():
        assert key not in listings, "Duplicate listing key"
        listings[key] = (lid, pid)

    phone_links = {}

    for r in predictions:
        pair = (
            r["beymen_listing_id"],
            r["pozitif_listing_id"]
        )
        key = r["pair_id"]

        if key in phone_links:
            assert phone_links[key] == pair

        phone_links[key] = pair

    pair_ids = {}

    for path in sorted((BASE / "manual").rglob("*.csv")):
        dataset = path.stem
        dataset_version = version(path)
        print("Importing manual dataset:", dataset)

        for r in read_csv(path):
            key = r["pair_id"]
            a, b = phone_links.get(key, (None, None))
            la = listings.get(a, (None, None))[0]
            lb = listings.get(b, (None, None))[0]

            cur.execute("""
                INSERT INTO pricematch.comparison_pairs
                (dataset_name, dataset_version,
                 external_pair_id, listing_a_id,
                 listing_b_id, external_listing_a,
                 external_listing_b, manual_label,
                 manual_confidence, manual_reason,
                 source_record)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id
            """, (
                dataset, dataset_version, key,
                la, lb, a, b, r["manual_label"],
                clean(r.get("confidence")),
                clean(r.get("manual_reason")),
                Json(r)
            ))

            assert key not in pair_ids
            pair_ids[key] = (
                cur.fetchone()[0],
                r["manual_label"]
            )

            counts["manual_pairs"] += 1

            if la is not None and lb is not None:
                counts["linked_manual_pairs"] += 1

    def create_run(name, ver, dataset, mode,
                   threshold, params, metric):
        cur.execute("""
            INSERT INTO pricematch.matching_runs
            (algorithm_name, algorithm_version,
             dataset_name, evaluation_mode,
             threshold, parameters, metrics,
             status, completed_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,
                    'completed',now())
            RETURNING id
        """, (
            name, ver, dataset, mode,
            threshold, Json(params), Json(metric)
        ))

        counts["matching_runs"] += 1
        return cur.fetchone()[0]

    def insert_prediction(run_id, row, decision,
                          pair_id=None):
        a = listings[row["beymen_listing_id"]][0]
        b = listings[row["pozitif_listing_id"]][0]

        similarity = clean(row.get("similarity"))

        if similarity is not None:
            similarity = Decimal(similarity)

        cur.execute("""
            INSERT INTO pricematch.matching_predictions
            (run_id, comparison_pair_id,
             listing_a_id, listing_b_id,
             decision, similarity, reason, evidence)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING id
        """, (
            run_id, pair_id, a, b, decision,
            similarity, clean(row.get("reason")),
            Json(row)
        ))

        counts["predictions"] += 1
        return cur.fetchone()[0]

    runs = {}

    for metric in metrics:
        name = metric["algorithm"]

        runs[name] = create_run(
            name,
            evaluation["algorithm_version"],
            "phone_pairs_manual",
            evaluation["evaluation_mode"],
            evaluation["threshold"],
            evaluation,
            metric
        )

    for r in predictions:
        pair_id, label = pair_ids[r["pair_id"]]
        assert label == r["manual_label"]

        insert_prediction(
            runs[r["algorithm"]],
            r, r["decision"], pair_id
        )

        counts["evaluation_predictions"] += 1

    run_id = create_run(
        matching["algorithm"],
        matching["algorithm_version"],
        "iphone_catalog_candidates",
        None,
        matching["threshold"],
        matching,
        {
            "candidate_pairs": matching["candidate_pairs"],
            "confirmed_pairs": matching["confirmed_pairs"],
            "review_pairs": matching["review_pairs"],
            "different_pairs": matching["different_pairs"],
            "imported_pair_details": len(matches) + len(reviews)
        }
    )

    for r in matches:
        insert_prediction(run_id, r, "same")
        counts["catalog_matches"] += 1

    for r in reviews:
        assert r["decision"] == "review"

        prediction_id = insert_prediction(
            run_id, r, "review"
        )

        listing_id = listings[r["beymen_listing_id"]][0]
        proposed_product = listings[r["pozitif_listing_id"]][1]

        assert proposed_product is not None

        cur.execute("""
            INSERT INTO pricematch.match_reviews
            (listing_id, proposed_product_id,
             method, status, prediction_id,
             review_reason)
            VALUES (%s,%s,'rules','pending',%s,%s)
        """, (
            listing_id, proposed_product,
            prediction_id, r["reason"]
        ))

        counts["pending_reviews"] += 1

    expected = {
        "manual_pairs": 850,
        "matching_runs": 7,
        "predictions": 766,
        "evaluation_predictions": 534,
        "catalog_matches": 77,
        "pending_reviews": 155
    }

    for key, value in expected.items():
        assert counts[key] == value, (key, counts[key], value)

    print("\nIMPORT SUMMARY")
    for key, value in sorted(counts.items()):
        print(key, value)

    if COMMIT:
        conn.commit()
        print("MATCHING IMPORT COMMITTED SUCCESSFULLY")
    else:
        conn.rollback()
        print("DRY RUN SUCCESSFUL - ALL CHANGES ROLLED BACK")

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()
