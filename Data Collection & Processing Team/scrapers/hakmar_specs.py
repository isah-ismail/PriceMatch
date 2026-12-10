"""
Hakmar Express (hakmarexpress.com.tr) grocery product specs.

Hakmar's robots.txt disallows /api/, so unlike the earlier version of this script
(archive/scrapers/specs/hakmar_specs.py) this does not call Hakmar's JSON API.
It reads the public sitemap and the product pages, which robots.txt allows:

1. sitemap.xml lists every product link, built from the name and the id:
   /uno-kruvasan-cikolata-kremali-30-gr-1012345-p
2. Each name in the latest daily file (Datas/01_Food/Hakmar/hakmar_YYYY-MM-DD.csv)
   is turned into that link form, which finds its product (1,160 of 1,164 names
   on 2026-11-27; a name listed under two ids is skipped, since a price could
   belong to either).
3. Each product page's schema.org Product data gives the barcode (gtin13),
   brand, image and the store's id (sku); its breadcrumb gives the category.
   The page's Next.js payload adds the store's product record (productInfo:
   unit, package weight, the store's barcode field, ...), the info card and the
   "Ürün Özellikleri" table.

Nothing the page says about the product is thrown away: all of it is kept in
`attributes` (only the price, stock and rating fields, which change daily, are
left out). The barcode is gtin13, else the store's barcode field when it has a
valid check digit (in-store codes such as 2800003 for weighed goods do not).

Only pages of products not yet in the spec file are fetched, so after the first
run (~1,200 pages, ~1 hour at one page every 3 seconds) a run fetches only new
products. Progress is saved every 50 pages, and the run stops after 5 failed pages
in a row, so a stopped run continues where it left off.

`name` is the daily file's name (the join key); the page's own name is kept in
attributes. tuik_code comes from the daily file.

    python scrapers/hakmar_specs.py              # fetch new products and save
    python scrapers/hakmar_specs.py --limit 20   # fetch at most 20 pages (a test)
    python scrapers/hakmar_specs.py --refresh    # fetch the pages of known products again too
    python scrapers/hakmar_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/hakmar_specs.csv
"""

import argparse
import json
import logging
import re
import sys
import time
from collections import defaultdict

import requests

import common
import grocery

SITE_URL = "https://www.hakmarexpress.com.tr"
SITEMAP = f"{SITE_URL}/sitemap.xml"
PAGE_DELAY = 3.0  # the site stops answering after ~500 pages at any pace, for up to an hour
SAVE_EVERY = 50  # pages; a stopped run keeps what it fetched, and the next run continues
MAX_FAILURES_IN_A_ROW = 5  # the site stopped answering: stop instead of retrying for hours
LOC_RE = re.compile(r"<loc>([^<]*)</loc>")
# /<slug>-<id>-p, and variants of one product /<slug>-<id>-<hex>-p
PRODUCT_URL_RE = re.compile(r"^" + re.escape(SITE_URL) + r"/(.+?)-(\d+)(?:-[0-9a-f]{6,7})?-p$")  # = product_url_re()
LD_JSON_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
# Next.js streams the page's data as JS string literals: self.__next_f.push([1,"..."])
PUSH_RE = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')
# productInfo fields that change from day to day (prices, stock, ratings): not product facts.
VOLATILE_INFO_KEYS = {
    "price", "oldPrice", "discountPrice", "discountRate", "pricePerKg", "pricePerUnitText",
    "currencyUnit", "currencyAmount", "outOfStock", "outOfStockTitle", "status", "badges",
    "ratingCount", "averageRating", "isFavorite",
}

log = logging.getLogger("hakmar_specs")


def slug(name):
    """A name the way Hakmar's links write it: 'Kellogg's Granola 250 Gr' -> 'kelloggs-granola-250-gr'."""
    s = re.sub(r"['’`]", "", name).replace("I", "ı").replace("İ", "i").lower()
    s = s.translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def product_url_re(site_url):
    """/<slug>-<id>-p, and variants of one product /<slug>-<id>-<hex>-p, on site_url."""
    return re.compile(r"^" + re.escape(site_url) + r"/(.+?)-(\d+)(?:-[0-9a-f]{6,7})?-p$")


def product_links(session, sitemap=SITEMAP, url_re=PRODUCT_URL_RE):
    """{slug: {(id, url), ...}} for every product in the sitemap (Hakmar's, unless another
    store on the same shop software is given: Gurmar)."""
    response = session.get(sitemap, timeout=120)
    response.raise_for_status()
    links = defaultdict(set)
    for url in LOC_RE.findall(response.text):
        m = url_re.match(url.strip())
        if m:
            links[m.group(1)].add((m.group(2), url.strip()))
    return links


def structured_data(page):
    """(Product, BreadcrumbList) from a page's schema.org JSON-LD; {} when missing."""
    product, crumbs = {}, {}
    for block in LD_JSON_RE.findall(page):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for item in data.get("@graph", [data]) if isinstance(data, dict) else data:
            if item.get("@type") == "Product":
                product = item
            elif item.get("@type") == "BreadcrumbList":
                crumbs = item
    return product, crumbs


def next_payload(page):
    """The page's Next.js data as one decoded string ('' when there is none)."""
    parts = []
    for literal in PUSH_RE.findall(page):
        try:
            parts.append(json.loads('"' + literal + '"'))
        except ValueError:
            continue
    return "".join(parts)


def json_after(text, marker):
    """The JSON value that follows marker (e.g. '"productInfo":') in text, or None."""
    i = text.find(marker)
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text, i + len(marker))[0]
    except ValueError:
        return None


def page_details(page):
    """What the Next.js payload says about the product: productInfo (without the daily
    price/stock fields), the info card and the "Ürün Özellikleri" table."""
    payload = next_payload(page)
    info = json_after(payload, '"productInfo":')
    info = {k: v for k, v in info.items() if k not in VOLATILE_INFO_KEYS} if isinstance(info, dict) else {}
    card = {}
    i = payload.find('"component":"info-card"')
    for block in (json_after(payload[i:], '"content":') or []) if i >= 0 else []:
        for entry in block.get("cardValues") or [] if isinstance(block, dict) else []:
            if entry.get("key") and entry.get("value") not in (None, ""):
                card[entry["key"]] = entry["value"]
    features = {}
    i = payload.find('"component":"table-with-sections"')
    for section in (json_after(payload[i:], '"content":') or []) if i >= 0 else []:
        if isinstance(section, dict):
            features[section.get("header") or ""] = {
                a.get("key"): a.get("value") for a in section.get("attributes") or [] if a.get("key")}
    return {"info": info, "card": card, "features": features}


def to_spec(name, product_id, url, product, crumbs, details, fetched, retailer="Hakmar"):
    info = details.get("info") or {}
    brand = product.get("brand") or info.get("brand") or {}
    images = product.get("image") or info.get("imageUrl") or []
    if isinstance(images, str):
        images = [images]
    path = [e.get("name") or (e.get("item") or {}).get("name") or "" for e in crumbs.get("itemListElement") or []]
    path = [p for p in path if p and p != "Anasayfa"] or [c.get("name", "") for c in info.get("categories") or []]
    attrs = {
        "page_name": product.get("name") or info.get("name", ""),
        "fetched": fetched,
        "product": {k: v for k, v in product.items() if k not in ("offers", "@context")},
        "breadcrumb": path,
        **details,
    }
    return {
        "retailer": retailer,
        "retailer_product_id": product_id,
        "barcode": grocery.barcode(product.get("gtin13")) or grocery.barcode(info.get("barcode")),
        "name": name,
        "brand": brand.get("name", "") if isinstance(brand, dict) else str(brand),
        "category": " > ".join(path),
        "size": grocery.pack_size(name),
        "url": url,
        "image_url": images[0] if images else "",
        "attributes": attrs,
    }


def report(daily):
    if not daily:
        log.error("no hakmar_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "Hakmar")
        return
    names = list(grocery.read_daily(daily[1]))
    linked, ambiguous, missing = grocery.name_join_report("Hakmar", names)
    log.info("%s: %d names, %d link to one id (%.1f%%), %d ambiguous, %d not in specs",
             daily[1].name, len(names), linked, 100 * linked / max(len(names), 1), ambiguous, len(missing))


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="only report how the latest daily file links to the specs (no requests)")
    parser.add_argument("--limit", type=int, default=0, help="fetch at most this many product pages (0 = all)")
    parser.add_argument("--refresh", action="store_true", help="fetch the pages of products already in the file too")
    args = parser.parse_args()
    daily = grocery.latest_daily("Hakmar", "hakmar")
    if args.check or not daily:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1])

    session = common.make_session({"Accept": "text/html,application/xhtml+xml"})
    try:
        links = product_links(session)
    except requests.RequestException as e:
        log.error("sitemap fetch failed: %s; specs not written", e)
        sys.exit(1)
    log.info("sitemap: %d products; %s: %d names", sum(len(v) for v in links.values()), daily[1].name, len(tuik_codes))

    known = set() if args.refresh else set(common.load_specs(grocery.specs_path("Hakmar")))
    todo, ambiguous, unknown = [], 0, 0
    for name in tuik_codes:
        found = links.get(slug(name), set())
        if len(found) > 1:
            ambiguous += 1
        elif not found:
            unknown += 1
        else:
            product_id, url = next(iter(found))
            if product_id not in known:
                todo.append((name, product_id, url))
    log.info("%d names already in specs, %d to fetch, %d listed under two ids (skipped), %d not in the sitemap",
             len(tuik_codes) - len(todo) - ambiguous - unknown, len(todo), ambiguous, unknown)
    if args.limit:
        todo = todo[:args.limit]

    rows, failed, in_a_row, saved = [], 0, 0, 0
    page_session = common.make_session({"Accept": "text/html,application/xhtml+xml"}, retries=2)
    for i, (name, product_id, url) in enumerate(todo, 1):
        try:
            response = page_session.get(url, timeout=30)
            response.raise_for_status()
            product, crumbs = structured_data(response.text)
            details = page_details(response.text)
        except requests.RequestException as e:
            product, crumbs, details = {}, {}, {}
            log.warning("%s: %s", url, e)
        if product:
            rows.append(to_spec(name, product_id, url, product, crumbs, details, common.today()))
            in_a_row = 0
        else:
            failed += 1
            in_a_row += 1
            if in_a_row >= MAX_FAILURES_IN_A_ROW:
                log.error("%d pages in a row failed; the site is not answering, stopping", in_a_row)
                break
        if i % SAVE_EVERY == 0:
            grocery.merge_and_save("Hakmar", rows[saved:], tuik_codes)
            saved = len(rows)
            log.info("%d/%d pages (saved)", i, len(todo))
        time.sleep(PAGE_DELAY)

    path, added, updated, kept = grocery.merge_and_save("Hakmar", rows[saved:], tuik_codes)
    log.info("%s: %d fetched this run, %d pages failed", path, len(rows), failed)
    report(daily)


if __name__ == "__main__":
    main()
