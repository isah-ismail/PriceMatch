import csv
import io
import sys
import hashlib
import subprocess
import psycopg2

from pathlib import Path
from decimal import Decimal
from collections import Counter, defaultdict
from psycopg2.extras import Json, execute_values

BASE = Path.home() / "PriceMatch"
DATA = BASE / "Data Collection & Processing Team/Archive/data"

GROCERY = {
    "hakmar": "Hakmar",
    "happycenter": "HappyCenter",
    "ideal": "Ideal",
    "marketzade": "Marketzade",
    "sariyer": "Sariyer"
}

FINANCE = ["akbank", "denizbank", "garantibbva"]
COMMIT = "--commit" in sys.argv

def read_csv(data):
    rows = list(csv.DictReader(
        io.StringIO(data.decode("utf-8-sig"))
    ))
    assert all(None not in r and None not in r.values()
               for r in rows)
    return rows

def version(data):
    return hashlib.sha256(data).hexdigest()

def optional(value):
    return value.strip() or None

def number(value):
    v = Decimal(value)
    assert v.is_finite()
    return v

conn = psycopg2.connect(dbname="enf")

try:
    cur = conn.cursor()

    cur.execute("""
        LOCK TABLE
            pricematch.catalog_staging,
            pricematch.finance_fee_staging,
            pricematch.service_comparison_staging
        IN SHARE ROW EXCLUSIVE MODE
    """)

    for table in [
        "catalog_staging",
        "finance_fee_staging",
        "service_comparison_staging"
    ]:
        cur.execute(f"SELECT count(*) FROM pricematch.{table}")
        assert cur.fetchone()[0] == 0, f"{table} is not empty"

    catalog = []
    counts = Counter()

    for store in list(GROCERY) + FINANCE:
        p = DATA / "specs" / f"{store}_specs_clean.csv"
        data = p.read_bytes()
        rows = read_csv(data)
        digest = version(data)
        names = Counter(r["original_product_name"] for r in rows)
        lookup = defaultdict(list)

        source = None

        if store in GROCERY:
            source = "01_Food/" + GROCERY[store]

            cur.execute("""
                SELECT id, product_name, coicop_code
                FROM public.raw_products
                WHERE source_id = %s
            """, (source,))

            for pid, name, code in cur.fetchall():
                lookup[name].append((pid, code))

        for r in rows:
            name = r["original_product_name"]
            code = optional(r["sub_category_number"])
            quality = r["data_quality_status"]
            candidates = lookup[name]
            raw_id = None

            if store in FINANCE:
                status = "not_applicable"
            elif quality != "clean":
                status = "needs_review"
            elif names[name] != 1:
                status = "duplicate_name"
            elif not candidates:
                status = "no_exact_name"
            elif len(candidates) != 1:
                status = "ambiguous_raw"
            elif code and candidates[0][1] and code != candidates[0][1].strip():
                status = "category_conflict"
            else:
                status = "eligible_candidate"
                raw_id = candidates[0][0]

            catalog.append((
                digest,
                str(p.relative_to(BASE)),
                r["record_key"],
                store,
                optional(r["retailer_product_id"]),
                name,
                optional(r["standardized_product_name"]),
                code,
                quality,
                raw_id,
                source if raw_id is not None else None,
                status,
                Json(r)
            ))

            counts[status] += 1

    execute_values(cur, """
        INSERT INTO pricematch.catalog_staging (
            dataset_version, source_file, record_key,
            retailer_id, retailer_product_id,
            original_name, standardized_name,
            coicop_code, quality_status,
            candidate_raw_product_id, candidate_source_id,
            linkage_status, source_record
        ) VALUES %s
    """, catalog, page_size=1000)

    cur.execute("""
        SELECT id, retailer_id, original_name
        FROM pricematch.catalog_staging
        WHERE retailer_id IN (
            'akbank', 'denizbank', 'garantibbva'
        )
    """)

    finance_lookup = defaultdict(list)

    for cid, retailer, name in cur.fetchall():
        finance_lookup[(retailer, name)].append(cid)

    fees = []

    for store in FINANCE:
        for p in sorted((DATA / "prices").glob(f"{store}_*.csv")):
            for r in read_csv(p.read_bytes()):
                ids = finance_lookup[(store, r["product_name"])]
                assert len(ids) == 1

                amount = number(r["price"])
                assert amount >= 0
                assert amount == amount.quantize(Decimal("0.01"))

                fees.append((
                    ids[0], r["date"], amount,
                    None, str(p.relative_to(BASE)), Json(r)
                ))

    execute_values(cur, """
        INSERT INTO pricematch.finance_fee_staging (
            catalog_record_id, observation_date,
            fee_amount, currency, source_file, source_record
        ) VALUES %s
    """, fees, page_size=1000)

    branch = "origin/category-12-cleaning"
    path = (
        "Product Matching & Hierarchy Problem Team/"
        "data/processed/category_12_matches.csv"
    )

    data = subprocess.check_output(
        ["git", "-C", str(BASE), "show", f"{branch}:{path}"]
    )

    digest = version(data)

    assert digest == (
        "abaf60c994ba0987862d2ad1e9d1af7b7bd44a61a0ee0f724e923dff46703932"
    ), "Finance comparison dataset has changed"

    comparisons = []

    for i, r in enumerate(read_csv(data), start=1):
        comparisons.append((
            digest, path, i,
            r["retailer_a"], r["product_a"],
            number(r["price_a"]),
            r["retailer_b"], r["product_b"],
            number(r["price_b"]),
            number(r["similarity_score"]),
            r["decision"], Json(r)
        ))

    execute_values(cur, """
        INSERT INTO pricematch.service_comparison_staging (
            dataset_version, source_file, source_row_number,
            retailer_a, product_a, price_a,
            retailer_b, product_b, price_b,
            similarity_score, decision, source_record
        ) VALUES %s
    """, comparisons, page_size=1000)

    assert len(catalog) == 19286
    assert len(fees) == 477
    assert len(comparisons) == 52232
    assert counts["eligible_candidate"] == 18684
    assert sum(f[2] == 0 for f in fees) == 46

    print("Catalog records:", len(catalog))
    print("Linkage statuses:", dict(counts))
    print("Finance fees:", len(fees))
    print("Zero fees:", sum(f[2] == 0 for f in fees))
    print("Service comparisons:", len(comparisons))

    if COMMIT:
        conn.commit()
        print("IMPORT COMMITTED SUCCESSFULLY")
    else:
        conn.rollback()
        print("DRY RUN SUCCESSFUL - ALL CHANGES ROLLED BACK")

except Exception:
    conn.rollback()
    raise
finally:
    conn.close()
