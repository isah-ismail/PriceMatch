"""
Barcodes and image links from the pet stores' product pages (Petlebi first).

The inflation study's daily files have no barcode; the product page does ("Barkod: 3182550402170").
This opens each product's page once, reads the barcode and the main image, and keeps them in
data/pet/clean/<store>_pages.json, so a stopped run continues where it stopped and a product is
never fetched twice. Then the store's spec file gets the `barcode` and `image_url` columns.

    python scrapers/pet_barcodes.py --limit 20     # a test: 20 pages (about 30 seconds)
    python scrapers/pet_barcodes.py                # every Petlebi product without a barcode (~2.5 h)
    python scrapers/pet_barcodes.py --apply-only   # no requests: copy the saved pages into the spec file

One page a second. After 5 failed pages in a row (for example HTTP 429, the site asked us to slow
down) the run stops and saves; run it again later and it continues.
"""

import argparse
import html
import json
import logging
import re
import sys

import common
import grocery
import pet

STORE = "Petlebi"
DELAY = 1.0

BARCODE_RES = [
    re.compile(r'"gtin\d*"\s*:\s*"(\d{8,14})"', re.IGNORECASE),                  # schema.org data
    re.compile(r"Barkod(?:[\s:]|<[^>]*>|&nbsp;)*(\d{8,14})", re.IGNORECASE),         # the page's spec list
]
IMAGE_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', re.IGNORECASE)

log = logging.getLogger("pet_barcodes")


def parse_page(text):
    """{'barcode': ..., 'image_url': ...} from a product page's HTML ('' when the page has none)."""
    barcode = ""
    for pattern in BARCODE_RES:
        match = pattern.search(text)
        if match:
            barcode = match.group(1)
            break
    image = IMAGE_RE.search(text)
    return {"barcode": barcode, "image_url": html.unescape(image.group(1)) if image else ""}


def parse_response(response):
    if response.status_code == 404:
        return {"barcode": "", "image_url": "", "missing": True}  # the product left the site
    return parse_page(response.text)


def cache_path(store):
    return pet.CLEAN_DIR / f"{store.lower()}_pages.json"


def load_cache(store):
    path = cache_path(store)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_cache(store, cache):
    path = cache_path(store)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def apply_cache(store, cache):
    """Copy the saved barcodes and image links into the store's spec file; returns (with barcode, total)."""
    path = pet.specs_path(store)
    rows = common.load_specs(path)
    for pid, row in rows.items():
        page = cache.get(pid)
        if page:
            row["barcode"] = page.get("barcode") or row.get("barcode", "")
            row["image_url"] = page.get("image_url") or row.get("image_url", "")
    cleaned = pet.write_specs(path, rows.values())
    return sum(1 for r in cleaned if r["barcode"]), len(cleaned)


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--limit", type=int, default=0, help="fetch at most this many pages (a test)")
    parser.add_argument("--apply-only", action="store_true", help="no requests: only copy saved pages into the spec file")
    args = parser.parse_args()

    cache = load_cache(STORE)
    if not args.apply_only:
        specs = common.load_specs(pet.specs_path(STORE))
        if not specs:
            log.error("no %s; run petlebi_specs.py first", pet.specs_path(STORE))
            sys.exit(1)
        todo = [(pid, row["url"]) for pid, row in sorted(specs.items()) if row.get("url") and pid not in cache]
        if args.limit:
            todo = todo[:args.limit]
        log.info("%d products to fetch (%d already saved)", len(todo), len(cache))

        session = common.make_session()

        def save(pages):
            cache.update(pages)
            save_cache(STORE, cache)

        pages = grocery.fetch_pages(session, todo, parse_response, DELAY, save, log)
        save(pages)
        got = sum(1 for p in pages.values() if p.get("barcode"))
        log.info("fetched %d pages, %d with a barcode", len(pages), got)

    with_barcode, total = apply_cache(STORE, cache)
    log.info("%s: %d of %d products have a barcode", STORE, with_barcode, total)


if __name__ == "__main__":
    main()
