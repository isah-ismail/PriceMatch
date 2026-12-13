"""
Shared pieces of the grocery spec scrapers (data/grocery/).

The inflation study's grocery daily files (Datas/01_Food/<Store>/) have only
product_name, price, category_number and sub_category_number: no product id,
link, brand or barcode. So a daily price is linked to a product through its
name. Each grocery scraper writes `name` exactly the way the store's daily file
writes it, and a price row is joined only when its name belongs to exactly one
product id (a name listed under two ids cannot say which one was priced).

Grocery spec files have their own columns (GROCERY_FIELDS): colour, storage or
RAM would always be empty, and the cross-store key is the barcode instead of a
model code. Rows are cleaned by clean_grocery.clean_row() on every save.

Adapted from the team's earlier grocery scrapers (archive/scrapers/specs/), without
the dependency on Esra's catalog snapshot.
"""

import csv
import json
import re
import time

import requests

import clean
import clean_grocery
import common

GROCERY_DIR = common.DATA_DIR / "grocery"
CLEAN_DIR = GROCERY_DIR / "clean"
FOOD_DATAS = common.INFLATION_DATAS / "01_Food"

GROCERY_FIELDS = [
    "listing_id",           # "<STORE>-<retailer_product_id>", like the tech files
    "retailer",
    "retailer_product_id",  # the store's own id
    "barcode",              # EAN-13 / EAN-8 / UPC with a valid check digit: the cross-store key; '' when none
    "name",                 # exactly as the store's daily inflation file writes it (the join key)
    "brand",                # one spelling per brand (brand_spelling.json)
    "category",             # store's category path, "A > B"
    "tuik_code",            # TÜİK CPI item code from the daily file ("0111101"); '' when not priced lately
    "size",                 # pack size from the name, one way: "500 g", "1.5 L", "6 x 200 ml", "12 adet"
    "pack_count",           # pieces in the pack when the name says: 6 for "6x200 ml"; ''
    "amount",               # the pack's total in base_unit: "6x200 ml" -> 1200 (price per kg / L)
    "base_unit",            # g, ml, adet or yaprak
    "url",
    "image_url",
    "quality_status",       # ok / exclude
    "quality_reason",
    "attributes",           # every raw attribute the site gave, as JSON
    "first_seen",
    "last_seen",
]

# Some stores name product images after the barcode: .../8690560355218.jpg (Marketzade).
IMAGE_BARCODE_RE = re.compile(r"/(\d{13})(?:-[A-Za-z0-9]+)?\.\w+(?:\?.*)?$")


# The barcode check lives in clean.py, shared with the tech files; the pack size
# rules in clean_grocery.py.
barcode = clean.barcode


def pack_size(name):
    """The standard pack size of a name: 'Sütaş Ayran 6X200 ml' -> '6 x 200 ml' (clean_grocery.pack_size)."""
    return clean_grocery.pack_size(name)["size"]


def image_barcode(image_url):
    """The barcode an image file is named after, or ''."""
    match = IMAGE_BARCODE_RE.search(image_url or "")
    return barcode(match.group(1)) if match else ""


# A brand written the way the product name writes it (the rule lives in clean_grocery.py).
brand_as_named = clean_grocery.brand_as_named


def daily_name(name):
    """A name as the daily files write it: whitespace collapsed."""
    return " ".join((name or "").split())


def latest_daily(store_folder, prefix):
    """(date, path) of the newest <prefix>_YYYY-MM-DD.csv in Datas/01_Food/<store_folder>/ that
    has rows, or None. A file with only the header is a day the study's scraper got nothing
    (Gurmar on 2026-12-02 and 12-03), so the day before is used."""
    pattern = re.compile(r"^" + re.escape(prefix) + r"_(\d{4}-\d{2}-\d{2})\.csv$")
    files = sorted((m.group(1), p) for p in (FOOD_DATAS / store_folder).glob(f"{prefix}_*.csv")
                   if (m := pattern.match(p.name)))
    for date, path in reversed(files):
        with open(path, newline="", encoding="utf-8-sig") as f:
            if next(csv.DictReader(f), None):
                return date, path
    return None


def read_daily(path):
    """{name: TÜİK item code} of one daily file."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        return {daily_name(row["product_name"]): row.get("sub_category_number") or ""
                for row in csv.DictReader(f) if row.get("product_name")}


def specs_path(retailer):
    return CLEAN_DIR / f"{retailer.lower()}_specs.csv"


def merge_and_save(retailer, rows, tuik_codes=None):
    """Merge rows into data/grocery/clean/<retailer>_specs.csv; returns (path, added, updated, kept).

    tuik_codes ({name: code} or {name: (cat, code)}, from the latest daily file) fills tuik_code and
    prefixes retailer_product_id as '<cat><subcat>-<base_id>'; a product not in that file keeps what it had."""
    path = specs_path(retailer)
    existing = {clean.base_product_id(pid): r for pid, r in common.load_specs(path).items()}
    date = common.today()
    added = updated = 0
    for row in rows:
        row = {k: ("" if row.get(k) is None else row[k]) for k in GROCERY_FIELDS}
        if isinstance(row["attributes"], dict):
            row["attributes"] = json.dumps(row["attributes"], ensure_ascii=False, sort_keys=True)
        raw_key = str(row["retailer_product_id"])
        base_key = clean.base_product_id(raw_key)
        old = existing.get(base_key)
        entry = (tuik_codes or {}).get(daily_name(row["name"]))
        if isinstance(entry, tuple):
            cat_num, sub_num = entry
        else:
            cat_num, sub_num = "", entry or ""
        row["tuik_code"] = sub_num or (old or {}).get("tuik_code", "")
        if cat_num or sub_num or raw_key == base_key:
            row["retailer_product_id"] = clean.prefixed_product_id(
                base_key, cat_num, row["tuik_code"], default_cat="1"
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


def write_specs(path, rows):
    """Clean every row and write the file (through a .part file, so a crash never leaves
    half a CSV); returns the cleaned rows."""
    cleaned = [clean_grocery.clean_row({k: ("" if r.get(k) is None else r[k]) for k in GROCERY_FIELDS})
               for r in rows]
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.part")
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=GROCERY_FIELDS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(cleaned, key=lambda r: (r["category"], r["name"], r["retailer_product_id"])))
    tmp.replace(path)
    return cleaned


def reclean(path):
    """Run the cleaning rules over a saved spec file again (no requests); returns its rows."""
    return write_specs(path, common.load_specs(path).values())


def saved_attributes(retailer):
    """{retailer_product_id: attributes dict} of the existing spec file, so a run can reuse
    what earlier runs fetched (product pages) instead of fetching it again."""
    saved = {}
    for pid, row in common.load_specs(specs_path(retailer)).items():
        try:
            saved[pid] = json.loads(row.get("attributes") or "{}")
        except json.JSONDecodeError:
            saved[pid] = {}
    return saved


SAVE_EVERY = 100            # product pages; a stopped run keeps what it fetched
MAX_FAILURES_IN_A_ROW = 5   # the site stopped answering: stop instead of retrying for hours


def fetch_pages(session, todo, parse, delay, save, log):
    """Fetch the product pages in todo [(pid, url)] one at a time; returns {pid: parse(response)}.

    parse() gets the response (also for a 404, so it can record a page that is gone).
    save(pages) is called every SAVE_EVERY pages, so a stopped run keeps its work, and
    the run stops after MAX_FAILURES_IN_A_ROW failed pages in a row."""
    pages, in_a_row = {}, 0
    for i, (pid, url) in enumerate(todo, 1):
        try:
            response = session.get(url, timeout=30)
            if response.status_code != 404:
                response.raise_for_status()
            pages[pid] = parse(response)
            in_a_row = 0
        except requests.RequestException as e:
            in_a_row += 1
            log.warning("%s: %s", url, e)
            if in_a_row >= MAX_FAILURES_IN_A_ROW:
                log.error("%d pages failed in a row; stopping (a new run continues from here)", in_a_row)
                break
        if i % SAVE_EVERY == 0:
            log.info("product pages: %d/%d", i, len(todo))
            save(pages)
        time.sleep(delay)
    return pages


def name_join_report(retailer, names):
    """(linked, ambiguous, missing) for a daily file's names against the spec file."""
    ids_per_name = {}
    for row in common.load_specs(specs_path(retailer)).values():
        ids_per_name[row["name"]] = ids_per_name.get(row["name"], 0) + 1
    linked = sum(1 for n in names if ids_per_name.get(n) == 1)
    ambiguous = sum(1 for n in names if ids_per_name.get(n, 0) > 1)
    missing = [n for n in names if n not in ids_per_name]
    return linked, ambiguous, missing
