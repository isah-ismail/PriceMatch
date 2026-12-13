"""
Shared pieces of the pet-product spec scrapers (data/pet/).

The inflation study's pet daily files (Datas/09_Recreation/<Store>/) are like the grocery
ones: product_name, price, category_number, sub_category_number, and for some stores
(Petlebi, from 2026-11-06) a product_id and a link. None has a barcode, so products are
compared across stores by brand, animal and pack size, not by one exact code.

Pet spec files have their own columns (PET_FIELDS): `animal` (kedi, köpek, kuş, ...) and
the pack size ("85 g", "2 kg", "6 x 100 g") are what a shopper compares by. Pack sizes
use the same rules as the grocery files (clean_grocery.pack_size).
"""

import argparse
import csv
import hashlib
import json
import logging
import re
import sys
from pathlib import Path

import clean
import clean_grocery
import common

PET_DIR = common.DATA_DIR / "pet"
CLEAN_DIR = PET_DIR / "clean"
PET_DATAS = common.INFLATION_DATAS / "09_Recreation"

PET_FIELDS = [
    "listing_id",           # "<STORE>-<retailer_product_id>"
    "retailer",
    "retailer_product_id",  # the store's own id (or the name when the store has no id)
    "name",                 # as the store's daily inflation file writes it (the join key when there is no id)
    "brand",                # first word(s) of the name, see BRANDS
    "barcode",              # EAN-13 / EAN-8 from the product page (pet_barcodes.py), valid check digit; '' when none
    "animal",               # kedi, köpek, kuş, balık, kemirgen from the link or the name; '' when unknown
    "category",             # store's own top category ("Köpek Ürünleri")
    "tuik_code",            # TÜİK CPI item code from the daily file ("0932201")
    "size",                 # pack size from the name: "85 g", "2 kg", "6 x 100 g"
    "pack_count",
    "amount",               # total in base_unit
    "base_unit",            # g, ml, adet
    "url",
    "image_url",            # main product image from the product page (pet_barcodes.py)
    "quality_status",       # ok / exclude
    "quality_reason",
    "attributes",           # raw extras as JSON
    "first_seen",
    "last_seen",
]

# Brands written with more than one word; every other brand is the first word of the name.
BRANDS = [
    "Royal Canin", "Pro Plan", "Pro Choice", "Hill's", "Brit Care", "Brit Premium", "Happy Cat",
    "Happy Dog", "Cat Chow", "Bio Pet Active", "Reflex Plus", "Dr. Clauder's", "Pet Pro",
]
BRAND_RE = re.compile(r"^(" + "|".join(re.escape(b) for b in sorted(BRANDS, key=len, reverse=True)) + r")\b",
                      re.IGNORECASE)

ANIMALS = [
    ("kedi", ("kedi",)),
    ("köpek", ("köpek", "kopek")),
    ("kuş", ("kuş", "kus", "muhabbet", "kanarya")),
    ("balık", ("akvaryum", "balık", "balik")),
    ("kemirgen", ("kemirgen", "hamster", "tavşan", "tavsan")),
]

SLUG_ANIMALS = {"kedi": "kedi", "kopek": "köpek", "kus": "kuş", "akvaryum": "balık", "kemirgen": "kemirgen"}
SLUG_CATEGORIES = {"kedi": "Kedi Ürünleri", "kopek": "Köpek Ürünleri", "kus": "Kuş Ürünleri",
                   "akvaryum": "Akvaryum Ürünleri", "kemirgen": "Kemirgen Ürünleri"}


def daily_name(name):
    """A name as the daily files write it: whitespace collapsed."""
    return " ".join((name or "").split())


def brand_of(name):
    """'Royal Canin Mini Adult 2 kg' -> 'Royal Canin'; 'Reflex Kuzulu' -> 'Reflex'; the first word otherwise."""
    name = daily_name(name)
    match = BRAND_RE.match(name)
    if match:
        return match.group(1)
    word = name.split()[0].strip("™®,.") if name.split() else ""
    return word.title() if word.isupper() and len(word) > 4 else word


def animal_from_name(name):
    """The animal a name says it is for, or ''."""
    padded = f" {(name or '').lower()} "
    for animal, words in ANIMALS:
        if any(f" {w} " in padded for w in words):
            return animal
    return ""


def animal_from_url(url):
    """'https://www.petlebi.com/kopek-urunleri/x.html' -> ('köpek', 'Köpek Ürünleri'), or ('', '')."""
    match = re.search(r"//[^/]+/([a-z]+)-urunleri/", url or "")
    if not match:
        return "", ""
    slug = match.group(1)
    return SLUG_ANIMALS.get(slug, ""), SLUG_CATEGORIES.get(slug, "")


def specs_path(retailer):
    return CLEAN_DIR / f"{retailer.lower()}_specs.csv"


def clean_row(row):
    row["listing_id"] = clean.listing_id(row["retailer"], row["retailer_product_id"])
    row["name"] = daily_name(row["name"])
    row["brand"] = row["brand"] or brand_of(row["name"])
    row["barcode"] = clean.barcode(row["barcode"])
    row.update(clean_grocery.pack_size(row["name"]))
    if not row["animal"]:
        row["animal"] = animal_from_name(row["name"])
    row["quality_status"] = "ok"
    row["quality_reason"] = ""
    return row


def write_specs(path, rows):
    """Clean every row and write the file through a .part file, so a crash never leaves half a CSV."""
    cleaned = [clean_row({k: ("" if r.get(k) is None else r[k]) for k in PET_FIELDS}) for r in rows]
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.part")
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=PET_FIELDS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(cleaned, key=lambda r: (r["category"], r["name"], r["retailer_product_id"])))
    tmp.replace(path)
    return cleaned


def merge_and_save(retailer, rows):
    """Merge rows into data/pet/clean/<retailer>_specs.csv; returns (path, added, updated, kept)."""
    path = specs_path(retailer)
    existing = {}
    for pid, r in common.load_specs(path).items():
        existing[clean.base_product_id(pid)] = r
    date = common.today()
    added = updated = 0
    for row in rows:
        row = {k: ("" if row.get(k) is None else row[k]) for k in PET_FIELDS}
        if isinstance(row["attributes"], dict):
            row["attributes"] = json.dumps(row["attributes"], ensure_ascii=False, sort_keys=True)
        raw_key = str(row["retailer_product_id"])
        base_key = clean.base_product_id(raw_key)
        old = existing.get(base_key)
        if old:
            for kept_field in ("barcode", "image_url"):
                row[kept_field] = row[kept_field] or old.get(kept_field, "")
        if raw_key == base_key:
            row["retailer_product_id"] = clean.prefixed_product_id(
                base_key, "", row.get("tuik_code", ""), default_cat="9"
            )
        first, last = row["first_seen"] or date, row["last_seen"] or date
        row["first_seen"] = min(old["first_seen"], first) if old else first
        row["last_seen"] = max(old["last_seen"], last) if old else last
        if old:
            updated += 1
        else:
            added += 1
        existing[base_key] = row
    kept = len(existing) - added - updated
    write_specs(path, existing.values())
    return path, added, updated, kept


def name_id(name):
    """A stable id for a store whose daily files have none: 'PZ' + 10 hex digits of the name's hash.
    Prices are joined by name anyway; the id only keeps rows apart."""
    return hashlib.md5(daily_name(name).encode("utf-8")).hexdigest()[:10]


def run_name_only(retailer, folder, prefix, doc):
    """Spec scraper for a store whose daily files have only name, price and TUIK codes
    (Petzzshop, Petchef, TemizMama). No requests: reads every
    Datas/09_Recreation/<folder>/<prefix>_YYYY-MM-DD.csv, oldest first. A name is one product;
    first_seen / last_seen are the dates of the first and last file that listed it.
    The join with the daily file is by name, like the grocery stores."""
    log = logging.getLogger(prefix + "_specs")
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=doc.split("\n\n")[0])
    parser.add_argument("--datas", type=Path, default=common.INFLATION_DATAS,
                        help="the inflation study's Datas folder (default: %(default)s)")
    args = parser.parse_args()

    pattern = re.compile(r"^" + re.escape(prefix) + r"_(\d{4}-\d{2}-\d{2})\.csv$")
    src = args.datas / "09_Recreation" / folder
    files = sorted((m.group(1), p) for p in src.glob(f"{prefix}_*.csv") if (m := pattern.match(p.name)))
    products, used = {}, []
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = [r for r in csv.DictReader(f) if r.get("product_name")]
        if not rows:
            continue  # a day the study's scraper got nothing
        used.append(date)
        for row in rows:
            name = daily_name(row["product_name"])
            base_pid = name_id(name)
            pid = clean.prefixed_product_id(
                base_pid, row.get("category_number", ""), row.get("sub_category_number", ""), default_cat="9"
            )
            old = products.get(base_pid)
            products[base_pid] = {
                "retailer": retailer, "retailer_product_id": pid, "name": name, "brand": brand_of(name),
                "animal": "", "category": "", "tuik_code": row.get("sub_category_number", ""),
                "url": "", "attributes": {"source": "name"},
                "first_seen": old["first_seen"] if old else date, "last_seen": date,
            }
    if not used:
        log.error("no %s_YYYY-MM-DD.csv with rows in %s; set --datas or INFLATION_DATAS", prefix, src)
        sys.exit(1)
    log.info("%d daily files (%s .. %s), %d products", len(used), used[0], used[-1], len(products))
    path, added, updated, kept = merge_and_save(retailer, list(products.values()))
    log.info("%s: %d new, %d updated, %d not in the daily files (kept)", path, added, updated, kept)
