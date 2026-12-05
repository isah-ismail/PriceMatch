"""
Grocery product specs from the Migros group's sites: Migros (migros.com.tr) and
Macrocenter (macrocenter.com.tr). Both run the same shop software with the same JSON
API, so one module serves both; migros_specs.py and macrocenter_specs.py only say which
store to read.

1. The product cards come from the search API (/rest/products/search) one main
   category at a time, 60 per page, as the inflation study's daily scrapers do
   (InflationItems/Codes/01_Food/Migros, .../Macrocenter). A card gives the store's
   product code (sku), name, brand, category path, image, link and sale unit.
2. The product detail API (/rest/products/screens/<id>) adds the barcode
   (productSafetyInfo.barcodes), the description, the property tables (ingredients,
   allergens, nutrition values, net amount, origin, ...) and the supplier.

robots.txt disallows only /arama (search pages) and account pages; the API is allowed.

Nothing is thrown away: the card (without its price, badge and campaign fields) and
everything parsed from the detail API are kept in `attributes`. Detail pages are fetched
only for products in the latest daily file that have none yet (~8,000 on the first run,
~2.5 hours at one a second); progress is saved every 100 pages and a later run continues
where a stopped one left off.

Join key: the daily file (Datas/01_Food/<Store>/<prefix>_YYYY-MM-DD.csv) has no id, so a
price row is linked through its name; `name` is the API's name with whitespace collapsed,
exactly as the daily scraper writes it. `retailer_product_id` is the store's product code
(sku), which also names the product's images.
"""

import argparse
import logging
import sys
import time

import requests
from bs4 import BeautifulSoup

import common
import grocery

STORES = {
    "Migros": {
        "base": "https://www.migros.com.tr",
        "folder": "Migros",
        "prefix": "migros",
        # The study's food sections (Codes/01_Food/Migros/scripts/category_fetcher.py)
        "categories": [(2, "Meyve, Sebze"), (3, "Et, Tavuk, Balık"), (4, "Süt, Kahvaltılık"),
                       (5, "Temel Gıda"), (6, "İçecek"), (70651, "Atıştırmalık"), (1051, "Dondurma"),
                       (124, "Dondurulmuş Gıda"), (125, "Hazır Yemek, Meze"), (126, "Fırın, Pastane"),
                       (9, "Bebek")],
    },
    "Macrocenter": {
        "base": "https://www.macrocenter.com.tr",
        "folder": "Macrocenter",
        "prefix": "macrocenter",
        # The study's sections (Codes/01_Food/Macrocenter/scrape_macrocenter.py)
        "categories": [(30000000071332, "Meyve & Sebze"), (30000000071351, "Süt Ürünleri & Kahvaltılık"),
                       (30000000070965, "Et & Tavuk & Balık"), (30000000071031, "Temel Gıda"),
                       (30000000070760, "Atıştırmalık"), (30000000071352, "Dondurma"),
                       (30000000070802, "İçecek"), (30000000071422, "Unlu Mamul & Tatlı"),
                       (30000000071209, "Homemade by Macrocenter"), (30000000071219, "Temizlik"),
                       (30000000071625, "Kozmetik"), (30000000071280, "Bebek Ürünleri"),
                       (30000000071467, "Ev & Yaşam & Evcil Hayvan"), (30000000071325, "Çiçek & Bahçe"),
                       (30000000070871, "Elektronik")],
    },
}
PAGE_SIZE = 60        # the API's largest page
# Newest first: an order that does not change while the pages are read. The default
# ("onerilenler", suggested) reorders between requests, so some products came twice
# and others never.
SORT = "son-eklenenler"
LIST_DELAY = 1.0
PAGE_DELAY = 1.0
MAX_LIST_PAGES = 300  # per category; the largest has ~30
# Card and detail fields that change from day to day or are not about the product.
VOLATILE = {
    "regularPrice", "shownPrice", "salePrice", "loyaltyPrice", "discountRate", "badges", "groupBadgeMap",
    "crmDiscountTags", "referrerEventId", "socialProofInfo", "sponsored", "status", "saleable", "analytics",
    "productNoteAppendable", "buyNowApplicable", "returnPolicy", "propertyLegalText", "productInstallmentInfo",
    "generalInformation", "maxAmountDescription", "lists", "sellerInfo", "storeId", "warehouseId",
    "unitPrice", "campaigns", "promotions", "shadowCategory", "shadowCategoryAscendants", "categoriesForSorting",
}
SKIP_PROPERTIES = {"SEARCH_SEGMENT"}  # search ranking scores

log = logging.getLogger("migros_platform")


def make_session(base):
    return common.make_session({"Accept": "application/json, text/plain, */*", "X-Device-PWA": "true",
                                "X-FORWARDED-REST": "true", "X-PWA": "true", "Referer": base + "/", "Origin": base})


def category_path(product):
    """'Süt, Kahvaltılık > Süt > Uzun Ömürlü Süt' from a card or detail record."""
    path = [c.get("name", "") for c in reversed(product.get("categoryAscendants") or [])]
    path.append((product.get("category") or {}).get("name", ""))
    return [p for p in path if p]


def image_url(product):
    for image in product.get("images") or []:
        urls = image.get("urls") or {}
        url = urls.get("PRODUCT_DETAIL") or urls.get("PRODUCT_HD") or urls.get("PRODUCT_LIST")
        if url:
            return url
    return ""


# ── listing ─────────────────────────────────────────────────────────────────

def read_pages(session, base, category_id, cards):
    """Read every page of a category into cards {sku: raw card}; returns the API's hitCount.
    Pages are numbered from 1 to pageCount: page 0 returns the same products as page 1."""
    page, pages, hits = 1, 1, 0
    while page <= pages and page <= MAX_LIST_PAGES:
        response = session.get(f"{base}/rest/products/search", timeout=30,
                               params={"category-id": category_id, "page": page, "page-size": PAGE_SIZE,
                                       "sirala": SORT})
        response.raise_for_status()
        data = response.json().get("data") or {}
        pages, hits = data.get("pageCount") or 0, data.get("hitCount") or hits
        for raw in data.get("storeProductInfos") or []:
            sku = str(raw.get("sku") or raw.get("id") or "")
            if sku:
                cards.setdefault(sku, raw)
        page += 1
        time.sleep(LIST_DELAY)
    return hits


def list_category(session, base, category_id):
    """{sku: raw card} of one category. When fewer products come back than the API counts,
    the pages are read once more and the new ones added. A few (about 3%) never come back:
    the API counts some products it does not show."""
    cards = {}
    hits = read_pages(session, base, category_id, cards)
    if len(cards) < hits:
        read_pages(session, base, category_id, cards)
    if len(cards) < hits:
        log.warning("category %s: %d of %d products listed", category_id, len(cards), hits)
    return cards


def crawl(session, store):
    """{sku: card} for every product in the store's sections; card["listed_in"] names them."""
    cards = {}
    categories = store["categories"]
    for i, (category_id, name) in enumerate(categories, 1):
        found = list_category(session, store["base"], category_id)
        for sku, raw in found.items():
            if sku in cards:
                cards[sku]["listed_in"].append(name)
            else:
                cards[sku] = {**{k: v for k, v in raw.items() if k not in VOLATILE}, "listed_in": [name]}
        log.info("[%d/%d] %s: %d products (total %d)", i, len(categories), name, len(found), len(cards))
    return cards


# ── product detail ──────────────────────────────────────────────────────────

def text_lines(html):
    return [line for line in (" ".join(t.split()) for t in BeautifulSoup(html or "", "html.parser").get_text("\n").split("\n")) if line]


def parse_detail(response):
    date = common.today()
    try:
        body = response.json()
    except ValueError:
        body = {}
    data = (body.get("data") or {}) if body.get("successful") else {}
    dto = data.get("storeProductInfoDTO") or (data if data.get("sku") else {})
    if response.status_code == 404 or not dto:
        return {"fetched": date, "missing": True}
    safety = dto.get("productSafetyInfo") or {}
    properties = {}
    for group, entries in (dto.get("propertyInfosMap") or {}).items():
        if group in SKIP_PROPERTIES:
            continue
        properties[group] = {e.get("name"): e.get("value") for e in entries or [] if e.get("name")}
    supplier = {d.get("name"): d.get("value") for d in (safety.get("productSupplierInfo") or {}).get("supplierDetails") or []}
    return {
        "fetched": date,
        "name": dto.get("name", ""),
        "barcodes": [str(b) for b in safety.get("barcodes") or []],
        "brand": (dto.get("brand") or {}).get("name", ""),
        "category": category_path(dto),
        "description": text_lines(dto.get("description")),
        "short_description": text_lines(dto.get("shortDescription")),
        "properties": properties,
        "supplier": supplier,
        "images": [img.get("urls", {}).get("PRODUCT_HD") or img.get("urls", {}).get("PRODUCT_DETAIL")
                   for img in dto.get("images") or [] if img.get("urls")],
        "unit": dto.get("unit", ""),
        "unit_amount": dto.get("unitAmount"),
    }


# ── one spec row ────────────────────────────────────────────────────────────

def to_spec(retailer, base, sku, card, page):
    found = page if page and not page.get("missing") else {}
    barcodes = found.get("barcodes") or []
    path = category_path(card) or found.get("category") or []
    return {
        "retailer": retailer,
        "retailer_product_id": sku,
        "barcode": next((b for b in barcodes if grocery.barcode(b)), ""),
        "name": grocery.daily_name(card.get("name")),
        "brand": (card.get("brand") or {}).get("name", "") or found.get("brand", ""),
        "category": " > ".join(path),
        "size": grocery.pack_size(card.get("name")),
        "url": f"{base}/{card['prettyName']}" if card.get("prettyName") else "",
        "image_url": image_url(card),
        "attributes": {"card": card, "page": page or {}},
    }


def report(retailer, daily):
    if not daily:
        log.error("no daily file for %s under %s (set INFLATION_DATAS)", retailer, grocery.FOOD_DATAS)
        return
    names = list(grocery.read_daily(daily[1]))
    linked, ambiguous, missing = grocery.name_join_report(retailer, names)
    log.info("%s: %d names, %d link to one id (%.1f%%), %d ambiguous, %d not in specs",
             daily[1].name, len(names), linked, 100 * linked / max(len(names), 1), ambiguous, len(missing))


def main(retailer, description):
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--check", action="store_true", help="only report how the latest daily file links (no requests)")
    parser.add_argument("--limit", type=int, default=0, help="fetch at most this many product details (0 = all)")
    parser.add_argument("--no-pages", action="store_true", help="save the cards without fetching product details")
    parser.add_argument("--refresh", action="store_true", help="fetch the details of products that already have them too")
    args = parser.parse_args()
    store = STORES[retailer]
    daily = grocery.latest_daily(store["folder"], store["prefix"])
    if args.check:
        report(retailer, daily)
        return
    tuik_codes = grocery.read_daily(daily[1]) if daily else {}

    session = make_session(store["base"])
    try:
        cards = crawl(session, store)
    except (requests.RequestException, ValueError) as e:
        log.error("listing failed: %s; specs not written", e)
        sys.exit(1)
    if not cards:
        log.error("no products listed; specs not written")
        sys.exit(1)

    saved = grocery.saved_attributes(retailer)
    pages = {sku: attrs["page"] for sku, attrs in saved.items() if (attrs.get("page") or {}).get("fetched")}

    def save(new_pages=None):
        pages.update(new_pages or {})
        rows = [to_spec(retailer, store["base"], sku, card, pages.get(sku)) for sku, card in cards.items()]
        return grocery.merge_and_save(retailer, rows, tuik_codes)

    path, added, updated, kept = save()
    log.info("%s: %d listed (%d new), %d no longer listed (kept)", path, len(cards), added, kept)

    if not args.no_pages:
        todo = [(sku, f"{store['base']}/rest/products/screens/{card.get('id') or sku}") for sku, card in cards.items()
                if grocery.daily_name(card.get("name")) in tuik_codes and (args.refresh or sku not in pages)]
        log.info("%d product details to fetch (products in %s without one)", len(todo), daily[1].name if daily else "-")
        if args.limit:
            todo = todo[:args.limit]
        fetched = grocery.fetch_pages(session, todo, parse_detail, PAGE_DELAY, save, log)
        path, *_ = save(fetched)
        log.info("%s: %d details fetched this run (%d gone)", path, len(fetched),
                 sum(1 for p in fetched.values() if p.get("missing")))
    report(retailer, daily)
