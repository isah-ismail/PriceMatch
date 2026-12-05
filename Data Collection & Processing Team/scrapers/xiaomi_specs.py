"""
Xiaomi Türkiye (mi.com/tr) product specs, read from the inflation study's daily CSVs.

Like beymen_specs.py, this makes no requests. mi.com's robots.txt disallows its
search pages, and the inflation scraper gets the catalogue from the site's
search API (go.buy.mi.com/tr/search/product-list), so this reads the daily files
it already collected (Datas/08_Communication/Xiaomi/xiaomi_urunler_YYYY-MM-DD.csv)
and pulls the specs out of the names with name_parser.

One row per variant (colour / memory). Join key: retailer_product_id ==
`Commodity ID` in the daily CSV. `Product ID` groups the variants of one product
and is kept in `attributes`.

mi.com sells only Xiaomi, Redmi, POCO and Mijia products, so brand is always
Xiaomi. The names carry no manufacturer part numbers, so model_code stays empty.
There is no link or image in the daily data.

Only files from 2026-11-02 on have the ids, so older files are skipped. Every
usable file is read, oldest first, so products that have left the site are kept
and a product's latest name wins; first_seen / last_seen are the dates of the
first and last daily file that listed it.

Output: data/tech/clean/xiaomi_specs.csv (cleaned by clean_tech.py on save)
"""

import argparse
import csv
import logging
import re
import sys
from pathlib import Path

import clean_tech
import common
import name_parser

DAILY_RE = re.compile(r"^xiaomi_urunler_(\d{4}-\d{2}-\d{2})\.csv$")
# Phones: "<model> <colour> <RAM> GB + <storage> GB" -> the two words before the RAM
BEFORE_MEMORY_RE = re.compile(r"(\S+) (\S+) \d+ ?GB ?\+")
MODEL_WORDS = {"pro", "ultra", "max", "plus", "lite", "mini", "neo"}

log = logging.getLogger("xiaomi_specs")


def phone_color(name):
    """'POCO F9 Pro Kutup Yeşili 12 GB + 256 GB' -> 'Kutup Yeşili'. name_parser misses colour
    names like these; clean_tech.color_group confirms the last word is a colour. ('' when not found)"""
    m = BEFORE_MEMORY_RE.search(name)
    if not m or not clean_tech.color_group(m.group(2)):
        return ""
    first = m.group(1)
    if any(c.isdigit() for c in first) or first.lower() in MODEL_WORDS:
        return m.group(2)
    return f"{first} {m.group(2)}"


def daily_files(datas):
    folder = datas / "08_Communication" / "Xiaomi"
    files = sorted((m.group(1), path) for path in folder.glob("xiaomi_urunler_*.csv")
                   if (m := DAILY_RE.match(path.name)))
    return folder, files


def to_spec(row, date):
    name = " ".join(row["product_name"].split())
    item = row["sub_category_number"]
    specs = name_parser.parse_name(name, device=item != common.TUIK08_ACCESSORIES)
    specs["color"] = phone_color(name) or specs["color"]

    # Xiaomi writes the colour before the memory ("REDMI 17 5G Siyah 4 GB +128 GB"),
    # so the family runs into the colour; cut it there.
    if specs["color"] and specs["color"] in specs["family"]:
        specs["family"] = specs["family"][:specs["family"].index(specs["color"])].strip()

    return {
        **specs,
        "model_code": "",
        "brand": "Xiaomi",
        "retailer": "Xiaomi",
        "retailer_product_id": row["Commodity ID"],
        "name": name,
        "category": common.TUIK08_CATEGORIES.get(item, "Diğer"),
        "capacity": "",
        "processor": "",
        "connectivity": "",
        "condition": "new",
        "is_bundle": name.lower().startswith("(paket)"),  # "(Paket) Xiaomi 17T ve REDMI Pad 2 ..."
        "url": "",
        "image_url": "",
        "attributes": {"source": "name", "tuik_item": item, "product_id": row["Product ID"]},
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
    products = {}  # Commodity ID -> spec row, with the first and last file date
    used = []
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if "Commodity ID" not in (reader.fieldnames or []):
                continue  # before 2026-11-02: no ids
            used.append(date)
            for row in reader:
                if not row.get("Commodity ID") or not row.get("product_name"):
                    continue
                spec = to_spec(row, date)
                old = products.get(row["Commodity ID"])
                if old:
                    spec["first_seen"] = old["first_seen"]
                products[row["Commodity ID"]] = spec

    if not used:
        log.error("no xiaomi_urunler_YYYY-MM-DD.csv with Commodity ID in %s; set --datas or INFLATION_DATAS", folder)
        sys.exit(1)
    log.info("%d daily files (%s .. %s), %d products", len(used), used[0], used[-1], len(products))

    path, added, updated, kept = common.merge_and_save("Xiaomi", list(products.values()))
    log.info("%s: %d new, %d updated, %d not in the daily files (kept)", path, added, updated, kept)


if __name__ == "__main__":
    main()
