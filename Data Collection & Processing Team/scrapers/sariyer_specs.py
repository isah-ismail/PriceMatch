"""
Sarıyer Market (sariyermarket.com) grocery product specs.

The site is nopCommerce. Like the inflation study's daily scraper
(InflationItems/Codes/01_Food/Sariyer), the product cards come from
POST /Catalog/OBAjaxFilterProducts, one category at a time. Two differences:

- robots.txt disallows /search?, which is where category links redirect
  (/meyve-ve-sebze -> /search?cid=1294...). So this reads the category id from
  the redirect header without following it, and takes the form's anti-forgery
  token from /contactus.
- Only the top-level menu categories are read; the listing includes their
  subcategories (isc=true), so this is ~350 requests instead of ~1,000.

Each card gives the product id, name, link, the store's code (sku), image and
the sale unit (kg / adet). Then each product page is read once for what the
cards lack: the barcode (GTIN), the manufacturer, the full category path and the
description (nutrition values, ingredients, net amount, origin, ...). Pages are
fetched for products in the latest daily file that have no page yet
(~6,300 pages, ~2.5 hours at one page every 1.5 seconds on the first run; afterwards only
new products). Progress is saved every 100 pages.

Nothing is thrown away: the card (without its price) and everything parsed from
the page are kept in `attributes`, and the columns are rebuilt from them. A
later run reuses the saved pages, and products no longer listed are kept
unchanged (their last_seen says when they were last listed).

Join key: the daily file (Datas/01_Food/Sariyer/sariyer_YYYY-MM-DD.csv) has no
id, so a price row is linked through its name. `name` is the card's name with
whitespace collapsed, exactly as the daily scraper writes it.

    python scrapers/sariyer_specs.py              # crawl, fetch new product pages, save
    python scrapers/sariyer_specs.py --limit 20   # fetch at most 20 product pages (a test)
    python scrapers/sariyer_specs.py --no-pages   # cards only
    python scrapers/sariyer_specs.py --refresh    # fetch pages of known products again too
    python scrapers/sariyer_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/sariyer_specs.csv
"""

import argparse
import logging
import re
import sys
import time
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import brands
import common
import grocery

RETAILER = "Sariyer"
BASE_URL = "https://www.sariyermarket.com"
LIST_URL = f"{BASE_URL}/Catalog/OBAjaxFilterProducts"
TOKEN_PAGE = f"{BASE_URL}/contactus"
PAGE_SIZE = 24
MAX_LIST_PAGES = 300   # per category; safety cap
LIST_DELAY = 0.7       # the daily scraper's pace
PAGE_DELAY = 1.5     # the site answers 429 at one page a second
# Menu entries that are not product categories (the daily scraper skips the same).
SKIP_WORDS = ("kampanya", "gurme", "ferahevler", "indirim", "katalog", "iletisim", "hakkimizda",
              "giris", "uye", "sepet", "hesap")
TOKEN_RE = re.compile(r'name="?__RequestVerificationToken"?\s+type="?hidden"?\s+value="?([^\s">]+)')

log = logging.getLogger("sariyer_specs")


def daily_name(text):
    return " ".join((text or "").split())


# ── listing ─────────────────────────────────────────────────────────────────

def top_categories(session):
    """[(name, url)] of the top-level menu categories."""
    response = session.get(BASE_URL, timeout=30)
    response.raise_for_status()
    found = {}
    for a in BeautifulSoup(response.text, "lxml").select(".header-menu a, .top-menu a, .mega-menu a"):
        href, name = a.get("href", ""), a.get_text(strip=True)
        url = urljoin(BASE_URL, href)
        if not href or not name or not url.startswith(BASE_URL) or href.startswith("javascript"):
            continue
        folded = brands.fold(unquote(url) + " " + name)
        if any(word in folded for word in SKIP_WORDS):
            continue
        # Menu nesting: top-level links sit in two <ul>s, their children deeper.
        if len([p for p in a.parents if p.name == "ul"]) - 1 == 1:
            found.setdefault(url, name)
    return [(name, url) for url, name in found.items()]


def category_id(session, url):
    """The cid a category link redirects to (the redirect itself is not followed)."""
    response = session.get(url, timeout=30, allow_redirects=False)
    cid = parse_qs(urlparse(response.headers.get("Location", "")).query).get("cid")
    return cid[0] if cid else None


def parse_card(box, category):
    item = box.select_one(".product-item") or box
    link = item.select_one("h2.product-title a")
    if not link or not item.get("data-productid"):
        return None
    img = item.select_one("img.picture-img, img")
    image = (img.get("data-lazyloadsrc") or img.get("src") or "") if img else ""
    qty = item.select_one("input.qty-input")
    description = item.select_one(".description")
    return {
        "id": item["data-productid"],
        "name": daily_name(link.get_text(strip=True)),
        "url": urljoin(BASE_URL, link.get("href", "")),
        "sku": " ".join(item.select_one(".sku").get_text().split()) if item.select_one(".sku") else "",
        "image": "" if image.startswith("data:") else urljoin(BASE_URL, image),
        "unit": qty.get("data-postfix", "") if qty else "",
        "quantity_step": {k: qty.get(f"data-{k}") for k in ("min", "max", "step", "decimals")
                          if qty is not None and qty.get(f"data-{k}")},
        "description": daily_name(description.get_text(" ")) if description else "",
        "category": category,
    }


def list_category(session, token, name, url, cid):
    cards, page = [], 1
    while page <= MAX_LIST_PAGES:
        form = {"q": "", "cid": cid, "isc": "true", "mid": "0", "vid": "0", "sid": "true", "adv": "true",
                "asv": "false", "PagingFilteringContext[PageNumber]": str(page),
                "PagingFilteringContext[PageSize]": str(PAGE_SIZE), "__RequestVerificationToken": token}
        response = session.post(LIST_URL, data=form, timeout=30,
                                headers={"X-Requested-With": "XMLHttpRequest", "Referer": url})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "lxml")
        found = [c for c in (parse_card(box, name) for box in soup.select(".item-box")) if c]
        cards.extend(found)
        if not found or not soup.select_one(".next-page a, a[rel='next']"):
            break
        page += 1
        time.sleep(LIST_DELAY)
    return cards


def crawl(session):
    """{product id: card}; a product listed under two categories keeps both names."""
    response = session.get(TOKEN_PAGE, timeout=30)
    response.raise_for_status()
    token = TOKEN_RE.search(response.text)
    if not token:
        raise RuntimeError(f"no anti-forgery token on {TOKEN_PAGE}")
    categories = top_categories(session)
    if not categories:
        raise RuntimeError("no categories in the menu")
    log.info("%d top-level categories", len(categories))
    cards = {}
    for i, (name, url) in enumerate(categories, 1):
        cid = category_id(session, url)
        if not cid:
            log.warning("[%d/%d] %s: no category id, skipped", i, len(categories), name)
            continue
        found = list_category(session, token.group(1), name, url, cid)
        for card in found:
            if card["id"] in cards:
                cards[card["id"]]["categories"].append(name)
            else:
                cards[card["id"]] = {**card, "categories": [name]}
        log.info("[%d/%d] %s: %d products (total %d)", i, len(categories), name, len(found), len(cards))
        time.sleep(LIST_DELAY)
    return cards


# ── product pages ───────────────────────────────────────────────────────────

def text_lines(element):
    return [line for line in (daily_name(t) for t in element.get_text("\n").split("\n")) if line] if element else []


def parse_page(response):
    date = common.today()
    if response.status_code == 404 or not response.url.startswith(BASE_URL):
        return {"fetched": date, "missing": True}
    soup = BeautifulSoup(response.text, "lxml")
    essential = soup.select_one(".product-essential")
    if not essential:
        return {"fetched": date, "missing": True}  # redirected to a category or the home page
    crumbs = [daily_name(e.get_text()) for e in soup.select(".breadcrumb [itemprop=name]")]
    gtin = soup.select_one(".additional-details .gtin .value")
    maker = soup.select_one(".manufacturers .value") or soup.select_one(".manufacturers a")
    name = soup.select_one(".product-name h1") or soup.select_one("h1")
    specs = {}
    for row in soup.select(".product-specs-box tr"):
        cells = [daily_name(td.get_text(" ")) for td in row.select("td")]
        if len(cells) >= 2 and cells[0]:
            specs[cells[0]] = cells[1]
    images = []
    for a in essential.select("[data-full-image-url]"):
        if a["data-full-image-url"] not in images:
            images.append(a["data-full-image-url"])
    return {
        "fetched": date,
        "name": daily_name(name.get_text()) if name else "",
        "gtin": daily_name(gtin.get_text()) if gtin else "",
        "manufacturer": daily_name(maker.get_text()) if maker else "",
        "breadcrumb": crumbs[:-1] if crumbs and name and crumbs[-1] == daily_name(name.get_text()) else crumbs,
        "short_description": text_lines(soup.select_one(".short-description")),
        "description": text_lines(soup.select_one(".full-description")),
        "specs": specs,
        "images": images,
    }


# ── one spec row ────────────────────────────────────────────────────────────

def to_spec(pid, card, page):
    """One spec row from the card and the product page (None when not fetched yet)."""
    found = page if page and not page.get("missing") else {}
    path = found.get("breadcrumb") or [card.get("category", "")]
    return {
        "retailer": RETAILER,
        "retailer_product_id": pid,
        "barcode": grocery.barcode(found.get("gtin")),
        "name": card["name"],
        "brand": found.get("manufacturer", ""),
        "category": " > ".join(p for p in path if p),
        "size": grocery.pack_size(card["name"]),
        "url": card.get("url", ""),
        "image_url": card.get("image") or (found.get("images") or [""])[0],
        "attributes": {
            "card": {k: v for k, v in card.items() if k not in ("id", "categories")},
            "listing_categories": card.get("categories") or [],
            "page": page or {},
        },
    }


def report(daily):
    if not daily:
        log.error("no sariyer_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "Sariyer")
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
    daily = grocery.latest_daily("Sariyer", "sariyer")
    if args.check:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1]) if daily else {}

    session = common.make_session({"Accept": "text/html,application/xhtml+xml", "Referer": BASE_URL + "/",
                                   "Origin": BASE_URL})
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

    def rows():
        return [to_spec(pid, card, pages.get(pid)) for pid, card in cards.items()]

    def save(new_pages=None):
        pages.update(new_pages or {})
        return grocery.merge_and_save(RETAILER, rows(), tuik_codes)

    path, added, updated, kept = save()
    log.info("%s: %d listed (%d new), %d no longer listed (kept)", path, len(cards), added, kept)

    if not args.no_pages:
        todo = [(pid, card["url"]) for pid, card in cards.items()
                if card["name"] in tuik_codes and card["url"] and (args.refresh or pid not in pages)]
        log.info("%d product pages to fetch (products in %s without a page)", len(todo), daily[1].name if daily else "-")
        if args.limit:
            todo = todo[:args.limit]
        page_session = common.make_session({"Accept": "text/html,application/xhtml+xml"})
        fetched = grocery.fetch_pages(page_session, todo, parse_page, PAGE_DELAY, save, log)
        path, *_ = save(fetched)
        log.info("%s: %d pages fetched this run (%d gone)", path, len(fetched),
                 sum(1 for p in fetched.values() if p.get("missing")))
    report(daily)


if __name__ == "__main__":
    main()
