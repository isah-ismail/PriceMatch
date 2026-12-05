"""
Mopaş (mopas.com.tr) grocery product specs.

The site is SAP Commerce (Hybris). Like the inflation study's daily scraper
(InflationItems/Codes/01_Food/Mopas), the product cards come from the category pages
linked on the home page (/<slug>/c/<code>?q=:relevance&page=N, 24 per page, from 0).
A card gives the product code (the id here), title, pack quantity ("1 Adet"), brand,
link and image.

Then each product page is read once for its schema.org Product data: the barcode
(gtin13), brand, images and description, plus the breadcrumb. Pages are read for
products in the latest daily file that have none yet (~5,400 pages, ~2 hours at one
a second on the first run; afterwards only new products). Progress is saved every
100 pages. robots.txt disallows only the cart, checkout and account pages.

Nothing is thrown away: the card (without its price) and everything parsed from the
page are kept in `attributes`. Products no longer listed are kept (last_seen says when
they were last listed).

Join key: the daily file (Datas/01_Food/Mopas/mopas_YYYY-MM-DD.csv) has no id, so a
price row is linked through its name. The daily scraper writes the card's title and
quantity ("Cappy Vişne 1 L" + "1 Adet"), and so does `name`.

    python scrapers/mopas_specs.py              # list, read new product pages, save
    python scrapers/mopas_specs.py --limit 20   # read at most 20 product pages (a test)
    python scrapers/mopas_specs.py --no-pages   # cards only
    python scrapers/mopas_specs.py --refresh    # read the pages of known products again too
    python scrapers/mopas_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/mopas_specs.csv
"""

import argparse
import logging
import re
import sys
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import common
import grocery
import hakmar_specs  # schema.org helper

RETAILER = "Mopas"
BASE_URL = "https://mopas.com.tr"
LIST_DELAY = 1.0
PAGE_DELAY = 1.0
MAX_LIST_PAGES = 300  # per category; the largest has ~40
SKIP_CRUMBS = {"", "Mopaş Kategoriler", "Anasayfa", "Ana Sayfa"}
# Loose fruit and vegetables are listed under the store's own name; they have no maker.
PRODUCE_BRAND = "Mopaş"
PRODUCE_SECTION = "Sebze, Meyve"

log = logging.getLogger("mopas_specs")


def quantity_text(text):
    """The card's quantity the way the daily scraper writes it: '1&nbspAdet' -> '1 Adet'."""
    return (text or "").replace("\xa0", " ").replace("&nbsp;", " ").replace("&nbsp", " ").strip()


# ── listing ─────────────────────────────────────────────────────────────────

def categories(session):
    """[(slug, url)] of the category links on the home page (as the daily scraper finds them)."""
    response = session.get(BASE_URL, timeout=30)
    response.raise_for_status()
    found = {}
    for a in BeautifulSoup(response.text, "html.parser").find_all("a", href=True):
        if "/c/" not in a["href"]:
            continue
        url = urljoin(BASE_URL, a["href"]).split("?")[0].split("#")[0]
        found.setdefault(url, urlparse(url).path.split("/c/")[0].strip("/").split("/")[-1])
    return [(slug, url) for url, slug in found.items()]


def parse_card(card, category):
    title = card.find("a", class_="product-title")
    code = card.find("input", attrs={"name": "productCodePost"})
    if not title or not code:
        return None
    quantity = card.find("p", class_="quantity")
    brand = card.find("input", attrs={"name": "productBrand"})
    img = card.find("img")
    title_text = title.get_text().strip()
    qty = quantity_text(quantity.get_text()) if quantity else ""
    return {
        "id": code.get("value", ""),
        "name": grocery.daily_name(f"{title_text} {qty}"),
        "title": title_text,
        "quantity": qty,
        "brand": brand.get("value", "") if brand else "",
        "url": urljoin(BASE_URL, title.get("href", "")),
        "image": img.get("src", "") if img else "",
        "category": category,
    }


def list_category(session, slug, url):
    cards, previous = [], None
    for page in range(MAX_LIST_PAGES):
        response = session.get(url, params={"q": ":relevance", "page": page}, timeout=30)
        response.raise_for_status()
        found = [c for c in (parse_card(card, slug) for card in
                             BeautifulSoup(response.text, "html.parser").find_all("div", class_="card")) if c]
        ids = [c["id"] for c in found]
        if not found or ids == previous:  # past the last page the site repeats it
            break
        cards.extend(found)
        previous = ids
        time.sleep(LIST_DELAY)
    return cards


def crawl(session):
    """{product code: card}; a product listed under several categories keeps them all."""
    cats = categories(session)
    if not cats:
        raise RuntimeError("no category links on the home page")
    cards = {}
    for i, (slug, url) in enumerate(cats, 1):
        found = list_category(session, slug, url)
        for card in found:
            if card["id"] in cards:
                if slug not in cards[card["id"]]["listed_in"]:
                    cards[card["id"]]["listed_in"].append(slug)
            else:
                cards[card["id"]] = {**card, "listed_in": [slug]}
        log.info("[%d/%d] %s: %d products (total %d)", i, len(cats), slug, len(found), len(cards))
        time.sleep(LIST_DELAY)
    return cards


# ── product pages ───────────────────────────────────────────────────────────

def parse_page(response):
    date = common.today()
    if response.status_code == 404:
        return {"fetched": date, "missing": True}
    product, _ = hakmar_specs.structured_data(response.text)
    if not product:
        return {"fetched": date, "missing": True}
    soup = BeautifulSoup(response.text, "html.parser")
    crumbs = []
    for li in soup.select(".breadcrumb li"):
        text = grocery.daily_name(li.get_text(" "))
        if text not in SKIP_CRUMBS and (not crumbs or crumbs[-1] != text):
            crumbs.append(text)
    images = product.get("image") or []
    return {
        "fetched": date,
        "product": {k: v for k, v in product.items() if k not in ("offers", "@context")},
        "breadcrumb": crumbs,
        "images": [images] if isinstance(images, str) else images,
    }


# ── one spec row ────────────────────────────────────────────────────────────

def size_name(card):
    """The name the size is read from: the title and the card's quantity, without the sale
    unit "1 Adet" that nearly every card shows ("Molfix ... 38'li" + "1 Adet" would read as
    1 piece). A weight ("500 gr" on meat and dried fruit) is the pack size and stays."""
    qty = card.get("quantity", "")
    return grocery.daily_name(card.get("title", "") if qty.lower() == "1 adet" else f"{card.get('title', '')} {qty}")


def to_spec(pid, card, page):
    found = page if page and not page.get("missing") else {}
    product = found.get("product") or {}
    brand = product.get("brand") or {}
    brand = (brand.get("name") if isinstance(brand, dict) else brand) or card.get("brand", "")
    path = list(found.get("breadcrumb") or [card.get("category", "")])
    if len(path) > 1 and grocery.daily_name(path[-1]) in (grocery.daily_name(product.get("name")), card.get("title")):
        path = path[:-1]  # the breadcrumb ends with the product itself
    if brand == PRODUCE_BRAND and path and path[0] == PRODUCE_SECTION:
        brand = ""  # loose produce carries the store's name, not a maker's
    return {
        "retailer": RETAILER,
        "retailer_product_id": pid,
        "barcode": grocery.barcode(product.get("gtin13")),
        "name": card["name"],
        "brand": brand,
        "category": " > ".join(p for p in path if p),
        "size": grocery.pack_size(size_name(card)),
        "url": card.get("url", ""),
        "image_url": (found.get("images") or [card.get("image", "")])[0],
        "attributes": {
            "size_name": size_name(card),
            "card": {k: v for k, v in card.items() if k not in ("id", "listed_in")},
            "listed_in": card.get("listed_in") or [],
            "page": page or {},
        },
    }


def report(daily):
    if not daily:
        log.error("no mopas_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "Mopas")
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
    parser.add_argument("--no-pages", action="store_true", help="save the cards without reading product pages")
    parser.add_argument("--refresh", action="store_true", help="read the pages of products that already have one too")
    args = parser.parse_args()
    daily = grocery.latest_daily("Mopas", "mopas")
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
        return grocery.merge_and_save(RETAILER, [to_spec(pid, card, pages.get(pid)) for pid, card in cards.items()],
                                      tuik_codes)

    path, added, updated, kept = save()
    log.info("%s: %d listed (%d new), %d no longer listed (kept)", path, len(cards), added, kept)

    if not args.no_pages:
        todo = [(pid, card["url"]) for pid, card in cards.items()
                if card["name"] in tuik_codes and card["url"] and (args.refresh or pid not in pages)]
        log.info("%d product pages to read (products in %s without one)", len(todo), daily[1].name if daily else "-")
        if args.limit:
            todo = todo[:args.limit]
        fetched = grocery.fetch_pages(session, todo, parse_page, PAGE_DELAY, save, log)
        path, *_ = save(fetched)
        log.info("%s: %d pages read this run (%d gone)", path, len(fetched),
                 sum(1 for p in fetched.values() if p.get("missing")))
    report(daily)


if __name__ == "__main__":
    main()
