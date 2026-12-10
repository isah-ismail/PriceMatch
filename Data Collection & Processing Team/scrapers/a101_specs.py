"""
A101 (a101.com.tr, "Kapıda" home delivery) grocery product specs.

A101's site reads its products from a JSON API (rio.a101.com.tr), as the inflation
study's daily scraper does (InflationItems/Codes/01_Food/A101/a101_scraper.py). One
request per main category returns every product of its subcategories, so the whole
catalogue takes ~16 requests and no product pages are needed: the API already gives
each product's id, name, brand, barcodes, net weight, image, link and categories.

The study's scraper keeps only the name and price. Everything else the API says about
a product is kept here in `attributes` (only the price, stock and campaign fields,
which change daily, are left out).

Barcode: the API lists one or more barcodes per product (A101 sells some products
under several suppliers' barcodes, and produce under in-store numbers). `barcode` is
the first manufacturer barcode in that list; all of them are in attributes["barcodes"].

Join key: the daily file (Datas/01_Food/A101/a101_YYYY-MM-DD.csv) has no id, so a
price row is linked through its name; `name` is the API's name with whitespace
collapsed, exactly as the daily scraper writes it.

    python scrapers/a101_specs.py           # read the catalogue and save
    python scrapers/a101_specs.py --check   # no requests: how the latest daily file links

robots.txt (www.a101.com.tr) disallows only the search pages; the API host has none.

Output: data/grocery/clean/a101_specs.csv
"""

import argparse
import logging
import sys
import time

import requests

import common
import grocery

RETAILER = "A101"
BASE_URL = "https://www.a101.com.tr"
API = "https://rio.a101.com.tr/dbmk89vnr/CALL"
STORE_ID = "VS032"          # the site's default store (İstanbul), as in the daily scraper
QUERY = "__culture=tr-TR&__platform=web&data=e30%3D&__isbase64=true"
DELAY = 1.0
# Fields that change from day to day: not product facts.
VOLATILE = {"price", "stock", "campaigns", "rS", "interests"}
VOLATILE_ATTRIBUTES = {"HEMEN_maxQty", "HEMEN_minQty", "SLOT_maxQty", "SLOT_minQty", "categoryRank", "hediye"}

log = logging.getLogger("a101_specs")


def main_categories(session):
    """[(id, name)] of the main categories on the home page."""
    url = f"{API}/Homepage/getHome/Homepage?platform=WEB&storeId={STORE_ID}&type=SLOT&{QUERY}"
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return [(c["id"], c["name"]) for c in response.json().get("categories") or []]


def category_products(session, category_id):
    """[(subcategory name, product)] of one main category."""
    url = f"{API}/Store/getProductsByCategory/{STORE_ID}?channel=SLOT&{QUERY}&id={category_id}"
    response = session.get(url, timeout=60)
    response.raise_for_status()
    data = response.json()
    children = data.get("children") or []
    if not children:
        return [(data.get("name", ""), p) for p in data.get("products") or []]
    return [(child.get("name", ""), p) for child in children for p in child.get("products") or []]


def crawl(session):
    """{product id: (product, [listing paths])} of the whole catalogue."""
    categories = main_categories(session)
    if not categories:
        raise RuntimeError("no categories on the home page")
    products = {}
    for i, (category_id, name) in enumerate(categories, 1):
        found = category_products(session, category_id)
        for sub, product in found:
            pid = str(product.get("id") or "")
            if not pid:
                continue
            path = f"{name} > {sub}" if sub and sub != name else name
            if pid in products:
                if path not in products[pid][1]:
                    products[pid][1].append(path)
            else:
                products[pid] = (product, [path])
        log.info("[%d/%d] %s: %d products (total %d)", i, len(categories), name, len(found), len(products))
        time.sleep(DELAY)
    return products


def to_spec(pid, product, listed_in):
    attrs = product.get("attributes") or {}
    images = [img.get("url") for img in product.get("images") or [] if img.get("url")]
    image = next((img.get("url") for img in product.get("images") or []
                  if img.get("imageType") == "product" and img.get("url")), images[0] if images else "")
    path = [c.get("name", "") for c in product.get("categories") or [] if c.get("name")]
    barcodes = [str(b) for b in attrs.get("barcodes") or []]
    url = attrs.get("seoUrl") or ""
    if url and not url.startswith("http"):
        url = BASE_URL + url
    raw = {k: v for k, v in product.items() if k not in VOLATILE}
    raw["attributes"] = {k: v for k, v in attrs.items() if k not in VOLATILE_ATTRIBUTES}
    return {
        "retailer": RETAILER,
        "retailer_product_id": pid,
        "barcode": next((b for b in barcodes if grocery.barcode(b)), ""),
        "name": grocery.daily_name(attrs.get("name")),
        "brand": attrs.get("brand") or "",
        "category": " > ".join(path) or (listed_in[0] if listed_in else ""),
        "size": grocery.pack_size(attrs.get("name")),
        "url": url,
        "image_url": image,
        "attributes": {"product": raw, "barcodes": barcodes, "listed_in": listed_in},
    }


def report(daily):
    if not daily:
        log.error("no a101_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "A101")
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
    daily = grocery.latest_daily("A101", "a101")
    if args.check:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1]) if daily else {}

    session = common.make_session({"Accept": "application/json", "Referer": BASE_URL + "/", "Origin": BASE_URL})
    try:
        products = crawl(session)
    except (requests.RequestException, ValueError, RuntimeError) as e:
        log.error("catalogue read failed: %s; specs not written", e)
        sys.exit(1)
    if not products:
        log.error("no products listed; specs not written")
        sys.exit(1)

    rows = [to_spec(pid, product, listed_in) for pid, (product, listed_in) in products.items()]
    path, added, updated, kept = grocery.merge_and_save(RETAILER, rows, tuik_codes)
    log.info("%s: %d listed (%d new), %d no longer listed (kept)", path, len(rows), added, kept)
    report(daily)


if __name__ == "__main__":
    main()
