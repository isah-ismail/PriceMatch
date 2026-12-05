"""
İdeal (ideal.com.tr) grocery product specs.

The site has no product API; the product cards are read from the category pages'
HTML (50 per page), as the inflation study's daily scraper does
(InflationItems/Codes/01_Food/Ideal/ideal_scraper.py). That scraper reads only
the name and price; each card also has the product id (the end of
/urun/<slug>/<id>, also the cart button's data-id), the link and the image
(data-src; src is a loading gif). The daily scraper walks all ~64 category links;
the top-level ones (/kategori/<name>) include their subcategories, so this reads
only those (~70 requests).

Each product page is then read once (schema.org Product data, breadcrumb and any
property table) for the barcode, brand and category path. Pages are fetched for
products in the latest daily file that have no page yet (~2,700 pages, ~1 hour on
the first run). Progress is saved every 100 pages.

Nothing is thrown away: the card (without its price) and everything parsed from
the page are kept in `attributes`. A later run reuses the saved pages, and
products no longer listed are kept unchanged.

Join key: the daily file (Datas/01_Food/Ideal/ideal_YYYY-MM-DD.csv) has no id, so
a price row is linked through its name; `name` is the card's name with
whitespace collapsed, exactly as the daily scraper writes it.

    python scrapers/ideal_specs.py              # crawl, fetch new product pages, save
    python scrapers/ideal_specs.py --limit 20   # fetch at most 20 product pages (a test)
    python scrapers/ideal_specs.py --no-pages   # cards only
    python scrapers/ideal_specs.py --refresh    # fetch pages of known products again too
    python scrapers/ideal_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/ideal_specs.csv
"""

import argparse
import json
import logging
import re
import sys
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import common
import grocery

RETAILER = "Ideal"
BASE_URL = "https://www.ideal.com.tr"
TOP_CATEGORY_RE = re.compile(r"^/kategori/[^/?#]+/?$")
PRODUCT_ID_RE = re.compile(r"/urun/[^/]+/(\d+)")
LD_JSON_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
MAX_LIST_PAGES = 200   # per category; the largest has ~25 pages
LIST_DELAY = 0.5       # the daily scraper's pace
PAGE_DELAY = 1.0

log = logging.getLogger("ideal_specs")


def daily_name(text):
    return " ".join((text or "").split())


def soup_of(session, url, **params):
    response = session.get(url, params=params, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


# ── listing ─────────────────────────────────────────────────────────────────

def top_categories(session):
    """[(name, url)] of the /kategori/<name> links on the home page."""
    found = {}
    for a in soup_of(session, BASE_URL).find_all("a", href=True):
        path = a["href"].strip().replace(BASE_URL, "")
        if TOP_CATEGORY_RE.match(path):
            found.setdefault(BASE_URL + path.rstrip("/"), daily_name(a.get_text()))
    return [(name or url.rsplit("/", 1)[-1], url) for url, name in found.items()]


def parse_card(div, category):
    link = div.find("a", href=True)
    name_tag = link.find("span", class_="urun-baslik") if link else None
    if not name_tag:
        return None
    href = link["href"].strip()
    button = div.find(attrs={"data-id": True})
    id_match = PRODUCT_ID_RE.search(href)
    pid = id_match.group(1) if id_match else (button["data-id"] if button else "")
    if not pid:
        return None
    img = link.find("img")
    image = (img.get("data-src") or "") if img else ""
    # Every data-* attribute on the card's elements except prices, as the site gives it.
    extra = {f"{tag.name}.{k}": v for tag in div.find_all(True) for k, v in tag.attrs.items()
             if k.startswith("data-") and k not in ("data-src",) and "price" not in k.lower()
             and "fiyat" not in k.lower() and isinstance(v, str)}
    return {
        "id": pid,
        "name": daily_name(name_tag.text),
        "url": urljoin(BASE_URL, href),
        "image": urljoin(BASE_URL, image) if image else "",
        "data": extra,
        "category": category,
    }


def list_category(session, name, url):
    cards, seen = [], set()
    for page in range(1, MAX_LIST_PAGES + 1):
        soup = soup_of(session, url, page=page)
        found = [c for c in (parse_card(div, name) for div in soup.find_all("div", class_="product-list")) if c]
        new = [c for c in found if c["id"] not in seen]
        if not new:  # past the last page
            break
        seen.update(c["id"] for c in new)
        cards.extend(new)
        time.sleep(LIST_DELAY)
    return cards


def crawl(session):
    categories = top_categories(session)
    if not categories:
        raise RuntimeError("no /kategori/ links on the home page")
    log.info("%d top-level categories", len(categories))
    cards = {}
    for i, (name, url) in enumerate(categories, 1):
        found = list_category(session, name, url)
        for card in found:
            if card["id"] in cards:
                cards[card["id"]]["categories"].append(name)
            else:
                cards[card["id"]] = {**card, "categories": [name]}
        log.info("[%d/%d] %s: %d products (total %d)", i, len(categories), name, len(found), len(cards))
    return cards


# ── product pages ───────────────────────────────────────────────────────────

def structured_data(text):
    """(schema.org Product, breadcrumb names) from the page's JSON-LD."""
    product, crumbs = {}, []
    for block in LD_JSON_RE.findall(text):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        items = data.get("@graph", [data]) if isinstance(data, dict) else data
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            if item.get("@type") == "Product":
                product = {k: v for k, v in item.items() if k not in ("offers", "@context", "aggregateRating")}
            elif item.get("@type") == "BreadcrumbList":
                crumbs = [e.get("name") or (e.get("item") or {}).get("name") or ""
                          for e in item.get("itemListElement") or [] if isinstance(e, dict)]
    return product, crumbs


def parse_page(response):
    date = common.today()
    if response.status_code == 404 or "/urun/" not in response.url:
        return {"fetched": date, "missing": True}
    product, crumbs = structured_data(response.text)
    soup = BeautifulSoup(response.text, "html.parser")
    if not crumbs:
        crumbs = [daily_name(e.get_text()) for e in soup.select(".breadcrumb li, .breadcrumb a")]
    properties = {}
    for row in soup.select("table tr"):
        cells = [daily_name(c.get_text(" ")) for c in row.find_all(["th", "td"])]
        if len(cells) == 2 and cells[0] and "fiyat" not in cells[0].lower():
            properties[cells[0]] = cells[1]
    title = soup.find("h1")
    meta = {m.get("property") or m.get("name"): m.get("content") for m in soup.find_all("meta")
            if (m.get("property") or m.get("name") or "").startswith(("og:", "product:", "description"))
            and m.get("content") and "price" not in (m.get("property") or "")}
    return {"fetched": date, "name": daily_name(title.get_text()) if title else "", "product": product,
            "breadcrumb": [c for c in crumbs if c and c.lower() != "anasayfa"], "properties": properties, "meta": meta}


# ── one spec row ────────────────────────────────────────────────────────────

def to_spec(pid, card, page):
    found = page if page and not page.get("missing") else {}
    product = found.get("product") or {}
    brand = product.get("brand") or {}
    properties = found.get("properties") or {}
    code = next((str(product[k]) for k in ("gtin13", "gtin", "gtin8", "gtin12", "gtin14", "sku") if product.get(k)), "")
    path = found.get("breadcrumb") or []
    if path and path[-1] == card["name"]:
        path = path[:-1]
    return {
        "retailer": RETAILER,
        "retailer_product_id": pid,
        "barcode": grocery.barcode(code) or grocery.barcode(properties.get("Barkod")),
        "name": card["name"],
        "brand": (brand.get("name", "") if isinstance(brand, dict) else str(brand)) or properties.get("Marka", ""),
        "category": " > ".join(path) or card.get("category", ""),
        "size": grocery.pack_size(card["name"]),
        "url": card.get("url", ""),
        "image_url": card.get("image", ""),
        "attributes": {
            "card": {k: v for k, v in card.items() if k not in ("id", "categories")},
            "listing_categories": card.get("categories") or [],
            "page": page or {},
        },
    }


def report(daily):
    if not daily:
        log.error("no ideal_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "Ideal")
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
    parser.add_argument("--limit", type=int, default=0, help="fetch at most this many product pages (0 = all)")
    parser.add_argument("--no-pages", action="store_true", help="save the cards without fetching product pages")
    parser.add_argument("--refresh", action="store_true", help="fetch the pages of products that already have one too")
    args = parser.parse_args()
    daily = grocery.latest_daily("Ideal", "ideal")
    if args.check:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1]) if daily else {}

    session = common.make_session({"Accept": "text/html,application/xhtml+xml", "Referer": BASE_URL + "/"})
    try:
        cards = crawl(session)
    except (requests.RequestException, RuntimeError) as e:
        log.error("listing failed: %s; specs not written", e)
        sys.exit(1)
    if not cards:
        log.error("no products listed; specs not written")
        sys.exit(1)

    saved = grocery.saved_attributes(RETAILER)
    pages = {pid: attrs["page"] for pid, attrs in saved.items() if (attrs.get("page") or {}).get("fetched")}

    def save(new_pages=None):
        pages.update(new_pages or {})
        rows = [to_spec(pid, card, pages.get(pid)) for pid, card in cards.items()]
        return grocery.merge_and_save(RETAILER, rows, tuik_codes)

    path, added, updated, kept = save()
    log.info("%s: %d listed (%d new), %d no longer listed (kept)", path, len(cards), added, kept)

    if not args.no_pages:
        todo = [(pid, card["url"]) for pid, card in cards.items()
                if card["name"] in tuik_codes and card["url"] and (args.refresh or pid not in pages)]
        log.info("%d product pages to fetch (products in %s without a page)", len(todo), daily[1].name if daily else "-")
        if args.limit:
            todo = todo[:args.limit]
        fetched = grocery.fetch_pages(session, todo, parse_page, PAGE_DELAY, save, log)
        path, *_ = save(fetched)
        log.info("%s: %d pages fetched this run (%d gone)", path, len(fetched),
                 sum(1 for p in fetched.values() if p.get("missing")))
    report(daily)


if __name__ == "__main__":
    main()
