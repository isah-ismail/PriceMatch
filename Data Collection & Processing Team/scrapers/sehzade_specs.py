"""
Şehzade Online (sehzadeonline.com) grocery product specs.

The site is a Next.js shop. Like the inflation study's daily scraper
(InflationItems/Codes/01_Food/sehzade), the product cards come from the category pages
listed on /sitemap (/<slug>-c-<id>, pages ?sayfa=2..N). A card gives the product id
(the end of /<slug>-<code>-p-<id>), the name as the listing shows it (long names are
cut short: "... Kedi Maması 1,4.."), and the link. The page's Next.js data adds the full
title, the image and the store's product code.

Then each product page is read once for the barcode (shown under the store's code), the
full name and the breadcrumb. The site gives no brand. Pages are read for products in
the latest daily file that have none yet (~9,100 pages, ~3.5 hours at one a second on
the first run; afterwards only new products). Progress is saved every 100 pages.
robots.txt disallows only the cart, account and search pages.

Nothing is thrown away: the card (without its price) and everything parsed from the
page are kept in `attributes`. Products no longer listed are kept (last_seen says when
they were last listed).

Join key: the daily file (Datas/01_Food/sehzade/sehzade_YYYY-MM-DD.csv) has no id, so
a price row is linked through its name. `name` is the listing's (shortened) name with
whitespace collapsed, exactly as the daily scraper writes it; the full name is in
attributes.

    python scrapers/sehzade_specs.py              # list, read new product pages, save
    python scrapers/sehzade_specs.py --limit 20   # read at most 20 product pages (a test)
    python scrapers/sehzade_specs.py --no-pages   # cards only
    python scrapers/sehzade_specs.py --refresh    # read the pages of known products again too
    python scrapers/sehzade_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/sehzade_specs.csv
"""

import argparse
import json
import logging
import re
import sys
import time
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import common
import grocery
import hakmar_specs  # Next.js payload helper

RETAILER = "Sehzade"
BASE_URL = "https://sehzadeonline.com"
CATEGORY_INDEX = f"{BASE_URL}/sitemap"
LIST_DELAY = 1.0
PAGE_DELAY = 1.0
MAX_LIST_PAGES = 300
PRODUCT_RE = re.compile(r"-(\d+)-p-(\d+)$")   # /<slug>-<store code>-p-<id>
CATEGORY_RE = re.compile(r"-c-\d+$")
# Listing record fields that change from day to day or are about the visitor.
VOLATILE = {"oldPrice", "price", "favorite", "favoriteId", "cartProducts", "maxQuantity", "orderLimitMessage",
            "unitWeightPrice"}

log = logging.getLogger("sehzade_specs")


# ── listing ─────────────────────────────────────────────────────────────────

def categories(session):
    """[(slug, url)] of the category links on /sitemap."""
    response = session.get(CATEGORY_INDEX, timeout=30)
    response.raise_for_status()
    found = {}
    for a in BeautifulSoup(response.text, "html.parser").select("a[href]"):
        url = urljoin(BASE_URL, a["href"].strip()).split("#")[0].split("?")[0]
        if url.startswith(BASE_URL) and CATEGORY_RE.search(url):
            found.setdefault(url, urlparse(url).path.strip("/"))
    return [(slug, url) for url, slug in sorted(found.items())]


def card_box(a, max_up=6):
    """The card around a product link: the first parent whose text has 'Sepete Ekle'
    (the daily scraper's rule)."""
    box = a
    for _ in range(max_up):
        if box is None:
            return None
        if "Sepete Ekle" in box.get_text(" ", strip=True):
            return box
        box = box.parent
    return None


def listing_records(html):
    """{id: record} of the product records in a listing page's Next.js data (full title,
    image, seName)."""
    payload = hakmar_specs.next_payload(html)
    decoder, records = json.JSONDecoder(), {}
    for match in re.finditer(r'\{"id":\d+,"title":', payload):
        try:
            record = decoder.raw_decode(payload, match.start())[0]
        except ValueError:
            continue
        if record.get("seName"):
            records[str(record["id"])] = {k: v for k, v in record.items() if k not in VOLATILE}
    return records


def parse_listing(html, slug):
    """[card] of one listing page."""
    soup = BeautifulSoup(html, "html.parser")
    records = listing_records(html)
    cards = {}
    for a in soup.select('a[href*="-p-"]'):
        url = urljoin(BASE_URL, a.get("href", "").strip())
        match = PRODUCT_RE.search(urlparse(url).path)
        box = card_box(a) if match else None
        if not box:
            continue
        name = None
        for link in box.select('a[href*="-p-"]'):
            text = link.get_text(" ", strip=True)
            if text and "₺" not in text:
                name = text
                break
        if not name:
            continue
        pid = match.group(2)
        cards[pid] = {"id": pid, "name": grocery.daily_name(name), "url": url, "code": match.group(1),
                      "record": records.get(pid, {}), "category": slug}
    return list(cards.values())


def last_page(html):
    pages = [int(n) for n in re.findall(r"[?&]sayfa=(\d+)", html)]
    return min(max(pages), MAX_LIST_PAGES) if pages else 1


def list_category(session, slug, url):
    response = session.get(url, timeout=30)
    response.raise_for_status()
    cards = parse_listing(response.text, slug)
    for page in range(2, last_page(response.text) + 1):
        time.sleep(LIST_DELAY)
        response = session.get(url, params={"sayfa": page}, timeout=30)
        response.raise_for_status()
        cards += parse_listing(response.text, slug)
    return cards


def crawl(session):
    """{product id: card}; a product listed under several categories keeps them all."""
    cats = categories(session)
    if not cats:
        raise RuntimeError(f"no category links on {CATEGORY_INDEX}")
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

def by_class(soup, prefix):
    """The first element whose CSS-module class starts with prefix ('page_product_details_stock')."""
    return soup.find(class_=lambda c: c and any(x.startswith(prefix + "__") for x in c.split()))


def image_source(src):
    """The original image behind a /_next/image?url=... link."""
    if src.startswith("/_next/image"):
        return (parse_qs(urlparse(src).query).get("url") or [""])[0]
    return src


def parse_page(response):
    date = common.today()
    if response.status_code == 404:
        return {"fetched": date, "missing": True}
    soup = BeautifulSoup(response.text, "html.parser")
    head = by_class(soup, "page_product_details_head") or soup
    name = head.find("h1") or soup.find("h1")
    if not name:
        return {"fetched": date, "missing": True}
    crumbs_box = by_class(soup, "page_product_details_breadcumbs")
    crumbs = [grocery.daily_name(a.get_text(" ")) for a in crumbs_box.find_all("a")] if crumbs_box else []
    stock = by_class(soup, "page_product_details_stock")  # holds the barcode
    left = by_class(soup, "page_product_details_left")
    images = []
    for img in (left.find_all("img") if left else []):
        src = image_source(img.get("src") or "")
        if src.startswith("http") and src not in images:
            images.append(src)
    return {
        "fetched": date,
        "name": grocery.daily_name(name.get_text(" ")),
        "barcode_text": grocery.daily_name(stock.get_text(" ")) if stock else "",
        "breadcrumb": [c for c in crumbs if c and c != "Ana Sayfa"],
        "images": images,
    }


# ── one spec row ────────────────────────────────────────────────────────────

def to_spec(pid, card, page):
    found = page if page and not page.get("missing") else {}
    path = found.get("breadcrumb") or [card.get("category", "")]
    if path and path[-1] == found.get("name"):
        path = path[:-1]
    record = card.get("record") or {}
    full_name = found.get("name") or record.get("title") or card["name"]
    return {
        "retailer": RETAILER,
        "retailer_product_id": pid,
        "barcode": grocery.barcode(found.get("barcode_text")),
        "name": card["name"],
        "brand": "",
        "category": " > ".join(p for p in path if p),
        # The listing cuts long names short, so the size is read from the full name.
        "size": grocery.pack_size(full_name),
        "url": card.get("url", ""),
        "image_url": record.get("image") or (found.get("images") or [""])[0],
        "attributes": {
            "full_name": full_name,
            "card": {k: v for k, v in card.items() if k not in ("id", "listed_in")},
            "listed_in": card.get("listed_in") or [],
            "page": page or {},
        },
    }


def report(daily):
    if not daily:
        log.error("no sehzade_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "sehzade")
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
    daily = grocery.latest_daily("sehzade", "sehzade")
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
