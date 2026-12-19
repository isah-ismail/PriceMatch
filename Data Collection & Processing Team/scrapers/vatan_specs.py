"""
Vatan Bilgisayar (vatanbilgisayar.com) product specs, read from the inflation study's daily CSVs.

The specs come from the daily files the inflation scraper already collected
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

Product images come from the daily card or the cached product gallery.
Barcode: the daily files have none, but every product page has a hidden
`<input class="flixinpage" ean="194253939665" brand="APPLE">`. Each page is opened once
(one a second) and its ean kept in data/tech/clean/vatan_pages.json, so later runs only
open pages of products not seen before. Products listed in the newest daily file go
first. Progress is saved every 100 pages; after 5 failed pages in a row the run stops,
and the next run continues from there. clean.barcode() checks the check digit.

    python scrapers/vatan_specs.py              # daily files + product pages not fetched yet
    python scrapers/vatan_specs.py --limit 20   # at most 20 product pages (a test)
    python scrapers/vatan_specs.py --offline    # no requests: daily files + saved pages only
    python scrapers/vatan_specs.py --refresh    # open every product page again

First run: ~7,100 product pages, about 2 hours.

Output: data/tech/clean/vatan_specs.csv (cleaned by clean_tech.py on save)
"""

import argparse
import csv
import json
import logging
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

import clean
import common
import name_parser
from product_images import image_url

DAILY_RE = re.compile(r"^vatan_computer_(\d{4}-\d{2}-\d{2})\.csv$")
OUTLET_RE = re.compile(r"\s+outlet\s+\d+\s*$", re.IGNORECASE)  # "MG2P4TU/A outlet 49257" (2026-11-01 file)
TWO_WORD_BRANDS = ["Cooler Master", "General Mobile", "Power Boost"]

PAGES_PATH = common.CLEAN_DIR / "vatan_pages.json"
PAGE_DELAY = 1.0
SAVE_EVERY = 100
MAX_FAILURES = 5
FLIX_RE = re.compile(r"<input[^>]*\bclass=\"flixinpage\"[^>]*>", re.IGNORECASE)
EAN_ATTR_RE = re.compile(r'\bean="([^"]*)"', re.IGNORECASE)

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
        "image_url": vatan_image(row.get("image_url"), row["product_url"]),
        "attributes": attributes,
        "first_seen": date,
        "last_seen": date,
    }


def vatan_image(value, url):
    photo = image_url(value, url)
    parts = urlparse(photo)
    if parts.netloc == "cdn.vatanbilgisayar.com" and parts.path.lower().startswith("/upload/product/"):
        return photo
    return ""


def parse_page(text, date, url=""):
    """Read the EAN and the main gallery, excluding redirects and recommendation cards."""
    tag = FLIX_RE.search(text)
    ean = EAN_ATTR_RE.search(tag.group(0)) if tag else None
    page = {"fetched": date, "ean": ean.group(1).strip() if ean else "", "image_url": ""}
    soup = BeautifulSoup(text, "lxml")
    canonical = soup.select_one('link[rel="canonical"][href]')
    if url and canonical and product_id(canonical["href"]) != product_id(url):
        return {"fetched": date, "ean": "", "image_url": "", "missing": True}
    for element in soup.select('a[data-fancybox="images"][href], img.wrapper-main-slider__image'):
        for key in ("href", "data-src", "data-srcset", "src"):
            value = (element.get(key) or "").split(",", 1)[0].strip()
            if key == "data-srcset" and value:
                value = value.split()[0]
            photo = vatan_image(value, url)
            if photo:
                page["image_url"] = photo
                return page
    return page


def apply_page(spec, page, saved):
    """Prefer current card or gallery photos. Keep a prior match only for this product URL."""
    spec["barcode"] = page.get("ean", "")
    if spec["barcode"]:
        spec["attributes"]["ean"] = spec["barcode"]
    if not spec["image_url"]:
        spec["image_url"] = vatan_image(page.get("image_url"), spec["url"])
    if not spec["image_url"] and saved and saved.get("url") == spec["url"]:
        prior = image_url(saved.get("image_url"))
        # A saved cross-store photo depends on the barcode that justified the match.
        gtin = clean.barcode(saved.get("barcode"))
        if vatan_image(prior, spec["url"]) or (gtin and gtin == clean.barcode(spec["barcode"])):
            spec["image_url"] = prior


def load_pages():
    return json.loads(PAGES_PATH.read_text(encoding="utf-8")) if PAGES_PATH.exists() else {}


def save_pages(pages):
    tmp = PAGES_PATH.with_suffix(".json.part")
    tmp.write_text(json.dumps(pages, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    tmp.replace(PAGES_PATH)


def fetch_pages(todo, pages, date):
    """Open each (pid, url) in todo once and keep its ean in pages; saves every SAVE_EVERY pages."""
    session = common.make_session(retries=2)
    failures = 0
    for i, (pid, url) in enumerate(todo, 1):
        try:
            response = session.get(url, timeout=30)
            if response.status_code in (403, 429):
                log.warning("Vatan returned %s, stopping. Retry-After: %s",
                            response.status_code, response.headers.get("Retry-After"))
                break
            if response.status_code == 404 or product_id(response.url) != pid:
                pages[pid] = {"fetched": date, "ean": "", "missing": True}
            else:
                response.raise_for_status()
                pages[pid] = parse_page(response.text, date, url)
            failures = 0
        except Exception as e:  # noqa: BLE001 - one bad page must not stop the run
            failures += 1
            log.warning("%s: %s", url, e)
            if failures >= MAX_FAILURES:
                log.error("%d pages failed in a row; stopping (a new run continues from here)", failures)
                break
        if i % SAVE_EVERY == 0:
            save_pages(pages)
            log.info("product pages: %d/%d", i, len(todo))
        time.sleep(PAGE_DELAY)
    save_pages(pages)


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--datas", type=Path, default=common.INFLATION_DATAS,
                        help="the inflation study's Datas folder (default: %(default)s)")
    parser.add_argument("--offline", action="store_true", help="open no product pages")
    parser.add_argument("--limit", type=int, help="open at most this many product pages")
    parser.add_argument("--refresh", action="store_true", help="open every product page again")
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
                    if not spec["image_url"] and old["url"] == spec["url"]:
                        spec["image_url"] = old["image_url"]
                products[spec["retailer_product_id"]] = spec

    if not used:
        log.error("no vatan_computer_YYYY-MM-DD.csv with product_url in %s; set --datas or INFLATION_DATAS", folder)
        sys.exit(1)
    log.info("%d daily files (%s .. %s), %d products", len(used), used[0], used[-1], len(products))

    pages = load_pages()
    if not args.offline:
        # Products in the newest daily file first; pages of products that left often still exist.
        ordered = sorted(products.values(), key=lambda p: p["last_seen"], reverse=True)
        todo = [(p["retailer_product_id"], p["url"]) for p in ordered
                if args.refresh or p["retailer_product_id"] not in pages]
        if args.limit is not None:
            todo = todo[:args.limit]
        log.info("product pages to open: %d (%d already saved)", len(todo), len(pages))
        fetch_pages(todo, pages, common.today())
    saved = {row["url"]: row for row in common.load_specs(common.specs_path("Vatan")).values()}
    for pid, spec in products.items():
        apply_page(spec, pages.get(pid) or {}, saved.get(spec["url"]))

    path, added, updated, kept = common.merge_and_save("Vatan", list(products.values()))
    log.info("%s: %d new, %d updated, %d not in the daily files (kept)", path, added, updated, kept)


if __name__ == "__main__":
    main()
