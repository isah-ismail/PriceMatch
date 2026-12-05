"""
Başdaş Online Market (basdasonline.com) grocery product specs.

The site is a Next.js shop (kommerz.io). Its category pages list 20 products at a time
without the barcode, so this reads the product pages instead:

1. sitemaps/products-*.xml lists every product link (~6,200, the whole catalogue).
2. Each product page carries the store's product record in its Next.js data: the id,
   name (stockName), the store's product code (stockCode, which is the barcode for
   packaged goods), brand, category path, images, sale unit, description and the
   feature table. Its schema.org Product block adds the brand again.

Every page is read once (~6,100 pages, ~2.4 hours at one a second on the first run);
later runs read only links not seen before. Progress is saved every 100 pages.
robots.txt allows everything but two search filters.

Nothing is thrown away: the record (without its price, stock and campaign fields) is
kept in `attributes`. Products no longer in the sitemap are kept (last_seen says when
they were last seen).

Join key: the study's daily file (Datas/01_Food/Basdas/basdas_YYYY-MM-DD.csv) has no
id, so a price row is linked through its name. `name` is stockName with whitespace
collapsed, which is what the listing (and so the daily file) shows.

    python scrapers/basdas_specs.py              # read new product pages and save
    python scrapers/basdas_specs.py --limit 20   # read at most 20 pages (a test)
    python scrapers/basdas_specs.py --refresh    # read the pages of known products again too
    python scrapers/basdas_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/basdas_specs.csv
"""

import argparse
import json
import logging
import re
import sys

import requests

import common
import grocery
import hakmar_specs  # Next.js payload and schema.org helpers

RETAILER = "Basdas"
BASE_URL = "https://basdasonline.com"
SITEMAP = f"{BASE_URL}/sitemap.xml"
PAGE_DELAY = 1.0
LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
# Record fields that change from day to day or are about the visitor, not the product.
VOLATILE = {"salePrice", "listingPrice", "salePriceVat", "listingPriceVat", "discountRate", "stock",
            "campaigns", "hasCampaign", "isInFavorite", "isInPriceAlertList"}

log = logging.getLogger("basdas_specs")


def product_links(session):
    """Every product link in the sitemaps."""
    response = session.get(SITEMAP, timeout=60)
    response.raise_for_status()
    links = []
    for sub in LOC_RE.findall(response.text):
        if "/products-" not in sub:
            continue
        part = session.get(sub, timeout=60)
        part.raise_for_status()
        links += LOC_RE.findall(part.text)
    return list(dict.fromkeys(links))


def defined(value):
    """Next.js writes a missing value as "$undefined"."""
    return None if value == "$undefined" else value


def product_record(payload):
    """The page's own product record: the stockName object that has a breadcrumb (the
    listings of related products on the same page have none)."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r'\{"id":\d+,"stockName"', payload):
        try:
            record = decoder.raw_decode(payload, match.start())[0]
        except ValueError:
            continue
        if isinstance(record.get("breadcrumb"), list):
            return record
    return None


def parse_page(response):
    date = common.today()
    if response.status_code == 404:
        return {"fetched": date, "missing": True, "url": response.url}
    record = product_record(hakmar_specs.next_payload(response.text))
    if not record:
        return {"fetched": date, "missing": True, "url": response.url}
    ld, _ = hakmar_specs.structured_data(response.text)
    return {
        "fetched": date,
        "url": response.url,
        "record": {k: defined(v) for k, v in record.items() if k not in VOLATILE},
        "schema_org": {k: v for k, v in ld.items() if k not in ("offers", "@context", "url")},
    }


def to_spec(page):
    record = page["record"]
    brand = record.get("brandName") or ((page.get("schema_org") or {}).get("brand") or {}).get("name", "")
    path = [c.get("categoryName", "") for c in record.get("breadcrumb") or []]
    images = record.get("productImages") or [record.get("productImage") or ""]
    name = grocery.daily_name(record.get("stockName"))
    return {
        "retailer": RETAILER,
        "retailer_product_id": str(record["id"]),
        "barcode": grocery.barcode(record.get("stockCode")),
        "name": name,
        "brand": brand or "",
        "category": " > ".join(p for p in path if p) or record.get("categoryName") or "",
        "size": grocery.pack_size(name),
        "url": page["url"],
        "image_url": images[0] or "",
        "attributes": page,
    }


def report(daily):
    if not daily:
        log.error("no basdas_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "Basdas")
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
    parser.add_argument("--limit", type=int, default=0, help="read at most this many product pages (0 = all)")
    parser.add_argument("--refresh", action="store_true", help="read the pages of products already in the file too")
    args = parser.parse_args()
    daily = grocery.latest_daily("Basdas", "basdas")
    if args.check:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1]) if daily else {}

    session = common.make_session({"Accept": "text/html,application/xhtml+xml"})
    try:
        links = product_links(session)
    except requests.RequestException as e:
        log.error("sitemap fetch failed: %s; specs not written", e)
        sys.exit(1)

    saved = grocery.saved_attributes(RETAILER)
    pages = {pid: attrs for pid, attrs in saved.items() if attrs.get("record")}
    seen = {attrs.get("url") for attrs in saved.values()}
    todo = [(url, url) for url in links if args.refresh or url not in seen]
    log.info("sitemap: %d products, %d pages to read", len(links), len(todo))
    if args.limit:
        todo = todo[:args.limit]

    def save(new_pages=None):
        for page in (new_pages or {}).values():
            if page.get("record"):
                pages[str(page["record"]["id"])] = page
        # Only products in today's sitemap count as seen today; the rest keep their last_seen.
        listed = set(links)
        return grocery.merge_and_save(RETAILER, [to_spec(p) for p in pages.values() if p["url"] in listed],
                                      tuik_codes)

    fetched = grocery.fetch_pages(session, todo, parse_page, PAGE_DELAY, save, log)
    path, added, updated, kept = save(fetched)
    log.info("%s: %d pages read this run (%d without a product), %d new products",
             path, len(fetched), sum(1 for p in fetched.values() if p.get("missing")), added)
    report(daily)


if __name__ == "__main__":
    main()
