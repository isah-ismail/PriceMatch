"""
Happy Center (happycenter.com.tr) grocery product specs.

The site has no product API, so the product cards are read from the aisle pages'
HTML, walked like the inflation study's daily scraper
(InflationItems/Codes/01_Food/HappyCenter/happycenter_scraper.py): from the
Kuru Gıda and Taze Ürünler groups in the menu down the "Reyon Seçiniz" lists to
the smallest aisles, skipping non-food aisles, and reading a parent aisle only
when its children do not already hold all of its products. Only food aisles have
daily prices, so only those are read (~6,000 products).

Each card gives the product id (productCard<id>), name, link and image. Many
images are named after the barcode (.../Uploads/8690504107453-F6DB8.png); those
13 digits are the barcode when they pass the check-digit test. A store sometimes
reuses another product's picture, so an image barcode is a strong hint, not proof.

Each product page is then read once for the brand (the store's "Marka" chip,
upper case ASCII like CAYKUR, written as the name writes it: Çaykur), the
aisle in the breadcrumb, the description (usually empty) and the search tags.
Pages are fetched for products in the latest daily file that have no page yet
(~5,900 pages, ~1 hour on the first run at the daily scraper's pace; afterwards only
new products). Progress is saved every 100 pages.

Nothing is thrown away: the card (without its price) and everything parsed from
the page are kept in `attributes`. A later run reuses the saved pages, and
products no longer listed are kept unchanged.

Join key: the daily file (Datas/01_Food/HappyCenter/happycenter_YYYY-MM-DD.csv)
has no id, so a price row is linked through its name; `name` is cleaned exactly
like the daily scraper cleans it (tags and HTML entities removed, whitespace collapsed).

    python scrapers/happycenter_specs.py              # crawl, fetch new product pages, save
    python scrapers/happycenter_specs.py --limit 20   # fetch at most 20 product pages (a test)
    python scrapers/happycenter_specs.py --no-pages   # cards only
    python scrapers/happycenter_specs.py --refresh    # fetch pages of known products again too
    python scrapers/happycenter_specs.py --offline    # no requests: rebuild the columns from attributes
    python scrapers/happycenter_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/happycenter_specs.csv
"""

import argparse
import html
import json
import logging
import re
import sys
import time
from collections import Counter
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import brands
import common
import grocery

RETAILER = "HappyCenter"
BASE_URL = "https://www.happycenter.com.tr"
LIST_DELAY = 0.5   # the daily scraper's pace
PAGE_DELAY = 0.5
MAX_LIST_PAGES = 150
MAX_DEPTH = 4
# As in the daily scraper: menu groups under these paths are read, and aisles with these words are not.
FOOD_ROOTS = ["Kuru_Gıda", "Taze_Ürünler"]
EXCLUDE = ["alkol", "bira", "sarap", "raki", "viski", "votka", "sigara", "tutun",
           "temizlik", "deterjan", "kozmetik", "bakim", "bezi", "bezleri", "mendil",
           "kedi", "kopek", "evcil", "oyuncak", "kirtasiye"]
NO_DESCRIPTION = "Bu urun icin henuz aciklama bilgisi eklenmemistir."
NO_IMAGE = "/noimage.png"

log = logging.getLogger("happycenter_specs")


# ── helpers copied from the daily scraper, so names come out identical ─────

def norm(s):
    s = (s or "").replace("I", "ı").replace("İ", "i").lower()
    for a, b in zip("çğıöşüâî", "cgiosuai"):
        s = s.replace(a, b)
    return " ".join(re.split(r"[^a-z0-9]+", s)).strip()


def has_kw(text, kws):
    padded = f" {norm(text)} "
    words = padded.split()
    for kw in kws:
        if " " in kw:
            if f" {kw} " in padded:
                return True
        elif any((w.startswith(kw) if len(kw) >= 4 else w == kw) for w in words):
            return True
    return False


def clean(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


# ── listing ─────────────────────────────────────────────────────────────────

def get_html(session, url, params=None):
    response = session.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.content.decode("utf-8", errors="replace")


def start_groups(session):
    page = get_html(session, BASE_URL + "/")
    groups = []
    for href in re.findall(r'<a[^>]+href="([^"]+)"', page):
        full = urljoin(BASE_URL, html.unescape(href))
        parts = unquote(urlparse(full).path).strip("/").split("/")
        if len(parts) >= 2 and parts[0] in FOOD_ROOTS:
            groups.append((full, " > ".join(p.replace("_", " ") for p in parts)))
    return sorted(dict.fromkeys(groups), key=lambda g: g[1].count(">"))


def parse_reyons(page, page_url):
    """The 'Reyon Seçiniz' list: [(url, name)]."""
    m = re.search(r'<ul class="dropdown-menu" aria-labelledby="dropdownMenu1">(.*?)</ul>', page, re.S)
    if not m:
        return []
    out = [(urljoin(page_url, html.unescape(href)), clean(text))
           for href, text in re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>', m.group(1), re.S)]
    return list(dict.fromkeys((u, n) for u, n in out if n))


def last_page(page):
    nums = [int(n) for n in re.findall(r'href="\?page=(\d+)"', page)]
    return max(nums) if nums else 1


def parse_cards(page):
    cards = []
    for chunk in page.split('<div class="desktop-product-card"')[1:]:
        id_m = re.search(r'id="productCard\w*?(\d+)"', chunk)
        name_m = re.search(r'<p class="desktop-product-name">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', chunk, re.S)
        if not id_m or not name_m:
            continue
        img_m = re.search(r'<img[^>]+src="([^"]+)"', chunk)
        image = urljoin(BASE_URL, html.unescape(img_m.group(1))) if img_m else ""
        cards.append({
            "id": id_m.group(1),
            "card_type": re.search(r'id="productCard(\D*)\d', chunk).group(1),
            "name": clean(name_m.group(2)),
            "url": urljoin(BASE_URL, html.unescape(name_m.group(1))),
            "image": "" if image.endswith(NO_IMAGE) else image,
        })
    return cards


def read_aisle(session, url, first_page):
    """Every card on every page of one aisle."""
    cards, seen = [], set()
    for number in range(1, min(last_page(first_page), MAX_LIST_PAGES) + 1):
        page = first_page if number == 1 else get_html(session, url, {"page": number})
        for card in parse_cards(page):
            if card["id"] not in seen:
                seen.add(card["id"])
                cards.append(card)
        if number > 1:
            time.sleep(LIST_DELAY)
    return cards


def aisle_size(session, url, first_page):
    """How many products the aisle lists: (last page - 1) x per page + those on the last page."""
    first, last = parse_cards(first_page), last_page(first_page)
    if last <= 1:
        return len(first)
    time.sleep(LIST_DELAY)
    return (last - 1) * len(first) + len(parse_cards(get_html(session, url, {"page": last})))


def walk(session, url, path, depth, visited, cards):
    """Down to the leaf aisles, adding their cards to cards; returns the ids seen below this aisle."""
    leaf = path.split(" > ")[-1]
    visited.add(norm(leaf))
    if has_kw(leaf, EXCLUDE):
        return set()
    try:
        page = get_html(session, url)
    except requests.RequestException as e:
        log.warning("%s: %s", path, e)
        return set()
    children = [(u, n) for u, n in parse_reyons(page, url) if norm(n) not in visited] if depth < MAX_DEPTH else []
    below = set()
    if children:
        visited.update(norm(n) for _, n in children)
        for child_url, child in children:
            time.sleep(LIST_DELAY)
            below |= walk(session, child_url, f"{path} > {child}", depth + 1, visited, cards)
        try:
            if aisle_size(session, url, page) == len(below):
                return below  # the children hold all of this aisle's products
        except requests.RequestException:
            pass
    try:
        found = read_aisle(session, url, page)
    except requests.RequestException as e:
        log.warning("%s: %s", path, e)
        return below
    for card in found:
        cards.setdefault(card["id"], {**card, "aisle": path})
    log.info("  %s: %d products (total %d)", path, len(found), len(cards))
    return below | {c["id"] for c in found}


def crawl(session):
    groups = start_groups(session)
    if not groups:
        raise RuntimeError("no food groups in the menu")
    log.info("%d start groups", len(groups))
    cards, visited = {}, set()
    for url, path in groups:
        if norm(path.split(" > ")[-1]) not in visited:
            walk(session, url, path, 0, visited, cards)
            time.sleep(LIST_DELAY)
    return cards


# ── product pages ───────────────────────────────────────────────────────────

def text(element):
    return " ".join(element.get_text(" ").split()) if element else ""


def parse_page(response):
    date = common.today()
    soup = BeautifulSoup(response.content.decode("utf-8", errors="replace"), "html.parser")
    title = soup.select_one(".product-detail-title")
    if response.status_code == 404 or not title:
        return {"fetched": date, "missing": True}
    brand = soup.select_one(".product-detail-chip a[href$='_marka_urunler']")
    crumbs = [text(li) for li in soup.select(".product-detail-breadcrumb li")]
    description = [line for line in (text(p) for p in soup.select("#contAciklama p, #contAciklama li"))
                   if line and line != NO_DESCRIPTION]
    image = soup.select_one(".product-detail-image-link")
    return {
        "fetched": date,
        "name": text(title),
        "brand": text(brand),
        "brand_url": urljoin(BASE_URL, brand["href"]) if brand else "",
        "breadcrumb": crumbs[:-1] if crumbs and crumbs[-1] == text(title) else crumbs,
        "description": description,
        "tags": [text(a) for a in soup.select(".product-detail-tags a")],
        "image": urljoin(BASE_URL, image["href"]) if image and image.get("href") and
                 not image["href"].endswith(NO_IMAGE) else "",
        "weight_options": [text(o) for o in soup.select(".product-detail-kg-row select option") if text(o)],
    }


# ── one spec row ────────────────────────────────────────────────────────────

def to_spec(pid, card, page):
    found = page if page and not page.get("missing") else {}
    return {
        "retailer": RETAILER,
        "retailer_product_id": pid,
        "barcode": grocery.image_barcode(card.get("image")) or grocery.image_barcode(found.get("image")),
        "name": card["name"],
        "brand": grocery.brand_as_named(found.get("brand"), card["name"]),
        "category": card.get("aisle", ""),
        "size": grocery.pack_size(card["name"]),
        "url": card.get("url", ""),
        "image_url": card.get("image") or found.get("image", ""),
        "attributes": {
            "card": {k: v for k, v in card.items() if k != "id"},
            "page": page or {},
        },
    }


def brand_key(brand):
    return re.sub(r"[^a-z0-9]", "", brands.fold(brand or ""))


def unify_brands(rows):
    """One spelling per brand within the file: every product of a store brand takes the
    spelling most of that brand's product names use ('Dr.Oetker', not 'Dr. Oetker' or
    'DR.OETKER'). This also covers products whose name does not start with the brand
    (ALGIDA's 'Magnum ...' -> Algida). Upper-case names do not vote."""
    counts = {}
    for row in rows:
        raw = ((row["attributes"].get("page") or {}).get("brand") or "")
        if raw and row["brand"] != raw and not row["brand"].isupper():
            counts.setdefault(brand_key(raw), Counter())[row["brand"]] += 1
    for row in rows:
        raw = ((row["attributes"].get("page") or {}).get("brand") or "")
        if raw and counts.get(brand_key(raw)):
            row["brand"] = counts[brand_key(raw)].most_common(1)[0][0]
    return rows


def offline_rows():
    """Rows rebuilt from the saved file's attributes, without requests (keeps each row's dates)."""
    rows = []
    for pid, row in common.load_specs(grocery.specs_path(RETAILER)).items():
        attrs = json.loads(row.get("attributes") or "{}")
        if attrs.get("card"):
            spec = to_spec(pid, {**attrs["card"], "id": pid}, attrs.get("page"))
            spec.update(first_seen=row["first_seen"], last_seen=row["last_seen"])
            rows.append(spec)
    return unify_brands(rows)


def report(daily):
    if not daily:
        log.error("no happycenter_YYYY-MM-DD.csv under %s (set INFLATION_DATAS)", grocery.FOOD_DATAS / "HappyCenter")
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
    parser.add_argument("--offline", action="store_true", help="no requests: rebuild the columns from the saved attributes")
    args = parser.parse_args()
    daily = grocery.latest_daily("HappyCenter", "happycenter")
    if args.check:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1]) if daily else {}
    if args.offline:
        path, *_ = grocery.merge_and_save(RETAILER, offline_rows(), tuik_codes)
        log.info("%s: rebuilt from the saved attributes", path)
        report(daily)
        return

    session = common.make_session({"Accept": "text/html,application/xhtml+xml"})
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
        rows = unify_brands([to_spec(pid, card, pages.get(pid)) for pid, card in cards.items()])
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
