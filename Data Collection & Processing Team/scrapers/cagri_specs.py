"""
Çağrı Market (cagri.com) grocery product specs.

The site reads its products from a JSON API (POST api.cagri.com/product/product/all/WEB),
which the study's daily scraper (InflationItems/Codes/01_Food/Cagri) uses too. A product
record gives the id, the store's product code, name, sale unit, link (seo slug) and
images; it has no brand, category or barcode field. So, with no product pages:

1. The whole catalogue: the API with no category (`slug: ""`), 100 a page, sorted by
   name (~7,200 products; the API's own order skips some). The first page also lists every category with its parent (the category
   tree) and every brand with its id.
2. Category: each category is listed once; a product takes the deepest category that
   lists it, written as its path ("Süt Kahvaltılık > Peynirler > Beyaz Peynir").
3. Brand: each brand is listed once (the API's brand filter); a product takes the brand
   that lists it.
4. Barcode: the image files are named after the barcode
   (product/25770/1796209635676-7453-8697548420715.jpg: an upload time, a number and the
   barcode); the last number in the name is used when it passes the check digit.

That is ~1,100 requests, ~20 minutes at one a second. robots.txt (www.cagri.com)
disallows the account pages and a long list of product pages, none of which this reads;
api.cagri.com has no robots.txt.

Nothing is thrown away: the record (without prices, stock and campaigns) is kept in
`attributes`. Products no longer listed are kept (last_seen says when they were last
listed).

Join key: the daily file (Datas/01_Food/Cagri/cagri_YYYY-MM-DD.csv) has no id, so a price
row is linked through its name: the record's name with whitespace collapsed, as the daily
scraper writes it.

    python scrapers/cagri_specs.py              # list and save
    python scrapers/cagri_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/cagri_specs.csv
"""

import argparse
import logging
import math
import re
import sys
import time

import requests

import common
import grocery

RETAILER = "Cagri"
API_URL = "https://api.cagri.com/product/product/all/WEB"
SITE_URL = "https://www.cagri.com"
IMAGE_URL = "https://images.cagri.com/"
PAGE_SIZE = 100  # the most the API returns at once
# The API ignores "id,asc", and its own order has ties that come back on two pages while
# others are never shown (5,408 of 7,191 products in one pass); by name, every product comes back.
SORT = "name,asc"
DELAY = 1.0
MAX_PAGES = 200
# The last number in an image file name: product/<id>/<time>-<n>-<barcode>.jpg
IMAGE_NUMBER_RE = re.compile(r"(\d{8,14})\.\w+$")
# Record fields that change from day to day: not product facts.
VOLATILE = {"purchase_price", "selling_price", "discount_price", "discount_rate", "campaigns", "stock",
            "opportunity", "new_product", "catalog", "online_special"}

log = logging.getLogger("cagri_specs")


def fetch(session, page, slug="", brand_ids=()):
    payload = {"brand_ids": list(brand_ids), "category_ids": [], "codes": [], "grammageList": [], "literList": [],
               "pieceList": [], "sizeList": [], "tag_id": 0, "slug": slug, "wawlabs": False, "name": "",
               "groupFilter": True}
    response = session.post(API_URL, params={"page": page, "limit": PAGE_SIZE, "sort": SORT}, json=payload,
                            timeout=60)
    response.raise_for_status()
    time.sleep(DELAY)
    return response.json()


def list_all(session, slug="", brand_ids=()):
    """(records, first response) of one listing, every page."""
    first = fetch(session, 1, slug, brand_ids)
    records = list(first.get("data") or [])
    pages = min(math.ceil((first.get("count") or 0) / PAGE_SIZE), MAX_PAGES)
    for page in range(2, pages + 1):
        records += fetch(session, page, slug, brand_ids).get("data") or []
    return records, first


def category_paths(groups):
    """{category id: [names from the top]} from the API's categoryGroup list."""
    by_id = {g["id"]: g for g in groups}
    paths = {}
    for cid in by_id:
        path, seen, node = [], set(), by_id[cid]
        while node and node["id"] not in seen:
            seen.add(node["id"])
            path.insert(0, node["name"])
            node = by_id.get(node.get("parent_id"))
        paths[cid] = path
    return paths


def image_barcode(path):
    match = IMAGE_NUMBER_RE.search(path or "")
    return grocery.barcode(match.group(1)) if match else ""


def to_spec(record, category, brand):
    images = sorted(record.get("images") or [], key=lambda i: i.get("sequence") or 0)
    paths = [i.get("path", "") for i in images]
    slug = (record.get("seo") or {}).get("slug")
    return {
        "retailer": RETAILER,
        "retailer_product_id": record["id"],
        "barcode": next((b for b in map(image_barcode, paths) if b), ""),
        "name": grocery.daily_name(record.get("name")),
        "brand": (brand or {}).get("name", ""),
        "category": " > ".join(category),
        "size": grocery.pack_size(record.get("name")),
        "url": f"{SITE_URL}/{slug}" if slug else "",
        "image_url": IMAGE_URL + paths[0] if paths else "",
        "attributes": {
            "record": {k: v for k, v in record.items() if k not in VOLATILE},
            "category": category,
            "brand": brand or {},
        },
    }


def report(daily):
    if not daily:
        log.error("no cagri_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "Cagri")
        return
    names = list(grocery.read_daily(daily[1]))
    linked, ambiguous, missing = grocery.name_join_report(RETAILER, names)
    log.info("%s: %d names, %d link to one id (%.1f%%), %d ambiguous, %d not in specs",
             daily[1].name, len(names), linked, 100 * linked / max(len(names), 1), ambiguous, len(missing))


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only report how the latest daily file links (no requests)")
    args = parser.parse_args()
    daily = grocery.latest_daily("Cagri", "cagri")
    if args.check:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1]) if daily else {}

    session = common.make_session({"Accept": "application/json, text/plain, */*", "Origin": SITE_URL,
                                   "Referer": SITE_URL + "/"})
    try:
        records, first = list_all(session)
        records = {r["id"]: r for r in records}
        log.info("catalogue: %d products (the API counts %s)", len(records), first.get("count"))

        groups = first.get("categoryGroup") or []
        paths = category_paths(groups)
        category = {}
        for i, group in enumerate(groups, 1):
            listed, _ = list_all(session, slug=group["slug"])
            for r in listed:
                records.setdefault(r["id"], r)
                if len(paths[group["id"]]) > len(category.get(r["id"], [])):
                    category[r["id"]] = paths[group["id"]]
            if i % 50 == 0:
                log.info("categories: %d/%d", i, len(groups))
        log.info("categories: %d listed, %d products have one", len(groups), len(category))

        brands = first.get("brandGroup") or []
        brand = {}
        for i, b in enumerate(brands, 1):
            listed, _ = list_all(session, brand_ids=[b["id"]])
            for r in listed:
                records.setdefault(r["id"], r)
                brand.setdefault(r["id"], {"id": b["id"], "name": b["name"], "slug": b.get("slug", "")})
            if i % 100 == 0:
                log.info("brands: %d/%d", i, len(brands))
        log.info("brands: %d listed, %d products have one; %d products in all", len(brands), len(brand),
                 len(records))
    except (requests.RequestException, ValueError) as e:
        log.error("listing failed: %s; specs not written", e)
        sys.exit(1)

    rows = [to_spec(r, category.get(pid, []), brand.get(pid)) for pid, r in records.items()]
    path, added, updated, kept = grocery.merge_and_save(RETAILER, rows, tuik_codes)
    log.info("%s: %d listed (%d new), %d no longer listed (kept)", path, len(rows), added, kept)
    report(daily)


if __name__ == "__main__":
    main()
