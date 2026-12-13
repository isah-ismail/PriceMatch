"""
Petlebi (petlebi.com) pet-product specs, read from the inflation study's daily CSVs.

Like vatan_specs.py, this makes no requests: it reads the daily files the inflation
scraper already collected (Datas/09_Recreation/Petlebi/petlebi_YYYY-MM-DD.csv) and takes
the brand, animal and pack size from the name and the link.

Only files from 2026-11-06 on have product_id and product_url. Every file is read, oldest
first, so products that have left the site are kept and a product's latest name wins;
first_seen / last_seen are the dates of the first and last daily file that listed it.
The older files (2026-10-22 to 11-05) have only name, price and TÜİK codes: a name also
listed later with an id only moves that product's first_seen back; any other name (a
product gone before 11-06) is kept as a name-only product, its id the hash of its name
(pet.name_id), as at the stores without ids.

Join key: retailer_product_id == `product_id` in the daily CSV.

    python scrapers/petlebi_specs.py --datas "C:/path/to/InflationResearchStudy/InflationItems/Datas"

Output: data/pet/clean/petlebi_specs.csv
"""

import argparse
import csv
import logging
import re
import sys
from pathlib import Path

import clean
import common
import pet

DAILY_RE = re.compile(r"^petlebi_(\d{4}-\d{2}-\d{2})\.csv$")

log = logging.getLogger("petlebi_specs")


def daily_files(datas):
    folder = datas / "09_Recreation" / "Petlebi"
    files = sorted((m.group(1), path) for path in folder.glob("petlebi_*.csv")
                   if (m := DAILY_RE.match(path.name)))
    return folder, files


def to_spec(row, date):
    name = pet.daily_name(row["product_name"])
    url = row["product_url"].strip()
    animal, category = pet.animal_from_url(url)
    base_pid = row["product_id"].strip()
    return {
        "retailer": "Petlebi",
        "retailer_product_id": clean.prefixed_product_id(
            base_pid, row.get("category_number", ""), row.get("sub_category_number", ""), default_cat="9"
        ),
        "name": name,
        "brand": pet.brand_of(name),
        "animal": animal,
        "category": category,
        "tuik_code": row.get("sub_category_number", ""),
        "url": url,
        "attributes": {"source": "name"},
        "first_seen": date,
        "last_seen": date,
    }


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--datas", type=Path, default=common.INFLATION_DATAS,
                        help="the inflation study's Datas folder (default: %(default)s)")
    args = parser.parse_args()

    folder, files = daily_files(args.datas)
    products = {}  # retailer_product_id -> spec row, with the first and last file date
    name_ids = {}  # every name listed with an id -> that id
    old_names = {}  # name -> spec row from the files without ids (before 2026-11-06)
    used = []
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            has_ids = "product_url" in (reader.fieldnames or [])
            rows = [r for r in reader if r.get("product_name")]
        if not rows:
            continue  # a day the study's scraper got nothing
        used.append(date)
        for row in rows:
            if not has_ids:  # before 2026-11-06: no id, no link
                name = pet.daily_name(row["product_name"])
                old = old_names.get(name)
                old_names[name] = {
                    "retailer": "Petlebi",
                    "retailer_product_id": clean.prefixed_product_id(
                        pet.name_id(name), row.get("category_number", ""), row.get("sub_category_number", ""),
                        default_cat="9",
                    ),
                    "name": name,
                    "brand": pet.brand_of(name), "animal": "", "category": "",
                    "tuik_code": row.get("sub_category_number", ""), "url": "",
                    "attributes": {"source": "name"},
                    "first_seen": old["first_seen"] if old else date, "last_seen": date,
                }
                continue
            if not row.get("product_id"):
                continue
            spec = to_spec(row, date)
            base_pid = row["product_id"].strip()
            name_ids[spec["name"]] = base_pid
            old = products.get(base_pid)
            if old:
                spec["first_seen"] = old["first_seen"]
            products[base_pid] = spec

    name_only = 0
    for name, spec in old_names.items():
        pid = name_ids.get(name)
        if pid:  # the same product, listed with an id later: it was on the site earlier
            products[pid]["first_seen"] = min(products[pid]["first_seen"], spec["first_seen"])
        else:
            products[clean.base_product_id(spec["retailer_product_id"])] = spec
            name_only += 1
    log.info("%d names from the files without ids; %d of them never listed with an id (kept by name)",
             len(old_names), name_only)

    if not used:
        log.error("no petlebi_YYYY-MM-DD.csv with product_url in %s; set --datas or INFLATION_DATAS", folder)
        sys.exit(1)
    log.info("%d daily files (%s .. %s), %d products", len(used), used[0], used[-1], len(products))

    path, added, updated, kept = pet.merge_and_save("Petlebi", list(products.values()))
    log.info("%s: %d new, %d updated, %d not in the daily files (kept)", path, added, updated, kept)


if __name__ == "__main__":
    main()
