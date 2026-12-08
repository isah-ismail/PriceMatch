import csv
import json
import sys
from pathlib import Path
from decimal import Decimal
from collections import Counter

import psycopg2
from psycopg2.extras import Json

BASE = Path.home() / "PriceMatch/Data Collection & Processing Team/data"
COMMIT = "--commit" in sys.argv

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)

def clean(value):
    return value.strip() if value and value.strip() else None

def number(value):
    if not clean(value):
        return None
    try:
        n = Decimal(value)
        if n.is_finite() and n > 0:
            return n
    except ArithmeticError:
        pass
    counts["invalid_numeric_specs_normalized"] += 1
    return None

def boolean(value):
    if value == "True":
        return True
    if value == "False":
        return False
    return None

def classify(row, attrs):
    code = str(attrs.get("tuik_item") or "")
    category = row["category"].strip()
    root = category.split(">")[0].strip().lower()

    mapping = {
        "0819201": "electronics-accessories",
        "0814001": "audio-video-equipment",
        "0813101": "computers",
        "0813209": "computer-peripherals",
        "0819103": "electronics",
        "0812002": "mobile-phones",
        "0814007": "televisions",
    }

    if code in mapping:
        return mapping[code], "08"

    if root in ("smartphones", "iphone"):
        return "smartphones", "08"

    if root in ("tablets", "ipad"):
        return "tablets", "08"

    if root == "mac":
        if "macbook" in category.lower():
            return "laptops", "08"
        return "computers", "08"

    if root == "tvs":
        return "televisions", "08"

    if root in ("airpods", "audio sound"):
        return "audio-video-equipment", "08"

    if root in ("mobile accessories", "tv accessories", "aksesuarlar"):
        return "electronics-accessories", "08"

    if root in ("monitors", "memory & storage"):
        return "computer-peripherals", "08"

    if root in ("washers & dryers", "dishwashers"):
        return "appliances", "05"

    return None, None

conn = psycopg2.connect(dbname="enf")
counts = Counter()

try:
    with conn.cursor() as cur:
        cur.execute("""
            LOCK TABLE pricematch.products,
                       pricematch.listings,
                       pricematch.listing_specs,
                       pricematch.sample_prices
            IN SHARE ROW EXCLUSIVE MODE
        """)

        cur.execute("""
            SELECT count(*) FROM pricematch.listings
        """)

        if cur.fetchone()[0] != 0:
            raise RuntimeError(
                "Listings already exist. Import stopped to prevent duplicates."
            )

        cur.execute("SELECT id, slug FROM pricematch.categories")
        categories = {slug: cid for cid, slug in cur.fetchall()}

        listing_ids = {}

        for path in sorted((BASE / "clean").glob("*.csv")):
            print("Importing:", path.name, flush=True)

            for r in read_csv(path):
                attrs = json.loads(r["attributes"] or "{}")
                slug, category_code = classify(r, attrs)
                category_id = categories.get(slug)
                source_id = "pricematch_csv:" + r["retailer"].lower()

                product_id = None

                if r["quality_status"] == "ok":
                    cur.execute("""
                        INSERT INTO pricematch.products
                        (name, brand, model, category_code,
                         category_id, specifications, image_url)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        RETURNING id
                    """, (
                        r["name"],
                        clean(r["brand"]),
                        clean(r["model_code"]),
                        category_code,
                        category_id,
                        Json(attrs),
                        clean(r["image_url"])
                    ))

                    product_id = cur.fetchone()[0]
                    counts["products"] += 1

                cur.execute("""
                    INSERT INTO pricematch.listings
                    (product_id, source_id, listing_key,
                     retailer_product_id, title, product_url,
                     image_url, item_condition, currency,
                     first_seen_date, last_seen_date)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    RETURNING id
                """, (
                    product_id,
                    source_id,
                    r["listing_id"],
                    clean(r["retailer_product_id"]),
                    r["name"],
                    clean(r["url"]),
                    clean(r["image_url"]),
                    clean(r["condition"]) or "unknown",
                    "TRY",
                    clean(r["first_seen"]),
                    clean(r["last_seen"])
                ))

                lid = cur.fetchone()[0]
                listing_ids[r["listing_id"]] = lid
                counts["listings"] += 1

                cur.execute("""
                    INSERT INTO pricematch.listing_specs
                    (listing_id, brand, model_code, family,
                     retailer_category, color, color_group,
                     storage_gb, ram_gb, screen_size_in,
                     capacity, processor, connectivity,
                     description, is_bundle, quality_status,
                     quality_reason, attributes, source_record)
                    VALUES (
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s,%s,%s
                    )
                """, (
                    lid,
                    clean(r["brand"]),
                    clean(r["model_code"]),
                    clean(r["family"]),
                    clean(r["category"]),
                    clean(r["color"]),
                    clean(r["color_group"]),
                    number(r["storage_gb"]),
                    number(r["ram_gb"]),
                    number(r["screen_size_in"]),
                    clean(r["capacity"]),
                    clean(r["processor"]),
                    clean(r["connectivity"]),
                    clean(r["description"]),
                    boolean(r["is_bundle"]),
                    clean(r["quality_status"]),
                    clean(r["quality_reason"]),
                    Json(attrs),
                    Json(r)
                ))

                counts["specifications"] += 1
                counts["classified" if category_id else "unclassified"] += 1

        for path in sorted((BASE / "prices").glob("*.csv")):
            print("Importing:", path.name, flush=True)

            for r in read_csv(path):
                lid = listing_ids[r["listing_id"]]

                cur.execute("""
                    INSERT INTO pricematch.sample_prices
                    (listing_id, price_date, price, currency,
                     source_file, source_record)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (
                    lid,
                    r["date"],
                    Decimal(r["price"]),
                    r["currency"],
                    path.name,
                    Json(r)
                ))

                counts["prices"] += 1

        print("\nIMPORT SUMMARY")
        for key, value in sorted(counts.items()):
            print(key, value)

        assert counts["listings"] == 16665
        assert counts["specifications"] == 16665
        assert counts["prices"] == 12557
        assert counts["products"] == 16659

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
