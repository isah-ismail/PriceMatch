"""
Vatan Bilgisayar (vatanbilgisayar.com) product specs, read from the inflation study's daily CSVs.

Like beymen_specs.py, this makes no requests: it reads the daily files the
inflation scraper already collected
(Datas/08_Communication/VatanComputer/vatan_computer_YYYY-MM-DD.csv) and pulls
the specs out of the names with name_parser. Vatan prints the manufacturer part
number on every product card, so model_code comes from `product_code` instead of
being guessed from the name.

Vatan has no product id in the daily data; the inflation study uses the link as
the id. retailer_product_id is the link's path without ".html":
vatanbilgisayar.com/iphone-15-128-gb-akilli-telefon-mavi.html -> iphone-15-128-gb-akilli-telefon-mavi

Only files from 2026-11-01 on have product_code and product_url, so older files
are skipped. Every usable file is read, oldest first, so products that have left
the site are kept and a product's latest name wins; first_seen / last_seen are
the dates of the first and last daily file that listed it.

Output: data/tech/clean/vatan_specs.csv (cleaned by clean_tech.py on save)
"""

import argparse
import csv
import logging
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import common
import name_parser

DAILY_RE = re.compile(r"^vatan_computer_(\d{4}-\d{2}-\d{2})\.csv$")
OUTLET_RE = re.compile(r"\s+outlet\s+\d+\s*$", re.IGNORECASE)  # "MG2P4TU/A outlet 49257" (2026-11-01 file)
TWO_WORD_BRANDS = ["Cooler Master", "General Mobile", "Power Boost"]

log = logging.getLogger("vatan_specs")


def product_id(url):
    """'https://www.vatanbilgisayar.com/iphone-15-mavi.html' -> 'iphone-15-mavi'."""
    path = urlparse(url).path.strip("/")
    return path[:-len(".html")] if path.endswith(".html") else path


def first_word_brand(name, code):
    """Vatan names start with the brand ("THERMALTAKE CT120 ..."); used when name_parser finds none.
    Long all-caps brands get title case ("THERMALTAKE" -> "Thermaltake"; "TCL" stays).
    Vatan's own PC bundles (code "VTN-...") and names starting with a number get none."""
    if code.startswith("VTN"):
        return ""
    for brand in TWO_WORD_BRANDS:
        if name.lower().startswith(brand.lower() + " "):
            return brand
    word = name.split()[0].strip("™®") if name.split() else ""
    if not word or word[0].isdigit():
        return ""
    return word.title() if word.isupper() and len(word) > 4 else word


def daily_files(datas):
    folder = datas / "08_Communication" / "VatanComputer"
    files = sorted((m.group(1), path) for path in folder.glob("vatan_computer_*.csv")
                   if (m := DAILY_RE.match(path.name)))
    return folder, files


def to_spec(row, date):
    name = " ".join(row["product_name"].split())
    item = row["sub_category_number"]
    code = (row.get("product_code") or "").strip()
    outlet = bool(OUTLET_RE.search(code))
    code = OUTLET_RE.sub("", code)

    specs = name_parser.parse_name(name, device=item != common.TUIK08_ACCESSORIES)
    if code:
        specs["model_code"] = code
        specs["brand"] = name_parser.brand(name, code, item != common.TUIK08_ACCESSORIES)
    if not specs["brand"]:
        specs["brand"] = first_word_brand(name, code)

    attributes = {"source": "name", "tuik_item": item}
    if outlet:
        attributes["outlet"] = True
    return {
        **specs,
        "retailer": "Vatan",
        "retailer_product_id": product_id(row["product_url"]),
        "name": name,
        "category": common.TUIK08_CATEGORIES.get(item, "Diğer"),
        "capacity": "",
        "processor": "",
        "connectivity": "",
        "condition": "new",
        "is_bundle": False,
        "url": row["product_url"],
        "image_url": "",
        "attributes": attributes,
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
    used = []
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if "product_url" not in (reader.fieldnames or []):
                continue  # before 2026-11-01: no link, so no id
            used.append(date)
            for row in reader:
                if not row.get("product_url") or not row.get("product_name"):
                    continue
                spec = to_spec(row, date)
                old = products.get(spec["retailer_product_id"])
                if old:
                    spec["first_seen"] = old["first_seen"]
                products[spec["retailer_product_id"]] = spec

    if not used:
        log.error("no vatan_computer_YYYY-MM-DD.csv with product_url in %s; set --datas or INFLATION_DATAS", folder)
        sys.exit(1)
    log.info("%d daily files (%s .. %s), %d products", len(used), used[0], used[-1], len(products))

    path, added, updated, kept = common.merge_and_save("Vatan", list(products.values()))
    log.info("%s: %d new, %d updated, %d not in the daily files (kept)", path, added, updated, kept)


if __name__ == "__main__":
    main()
