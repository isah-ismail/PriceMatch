"""
D&R (dr.com.tr) electronics specs.

Built on the inflation study's D&R scraper (Codes/08_Communication/DR/dr_scraper.py):
the same technology categories, found the same way. That scraper keeps what a price
row needs (name, price, brand, category, link, one image) and drops the rest. This one
keeps everything that says what a product is, and also opens each product's page
once, because only the page has the barcode, the colour and the store's spec list.

Three sources, all kept raw in `attributes` so nothing is thrown away and the columns
can be rebuilt from the file without new requests:

1. The inflation study's daily files (no requests). Every dr_YYYY-MM-DD.csv from
   2026-05-31 on (older ones have no ids): the TÜİK item, first_seen / last_seen, and
   the products that have left the site, so their old prices still join.
2. Category pages (~70 requests). Each card's data-gtm payload, kept whole
   (attributes["card"]) except the values that change every day (price, stock,
   favourites; prices are in the daily files). It adds what the daily file lacks:
   the fourth category level, `item_group_id` (all colours of one product share it)
   and every image.
3. Product pages (one request per product, only for products not fetched before):
   - schema.org Product: `gtin13` -> barcode, colour, brand, sku, images
   - "Tüm Formatlar": the product's other colours with their ids, so a sibling's
     colour is known even before its page is fetched
   - "Ürün Açıklaması": the store's spec list ("• Güç: 24W", "• Bağlantı: Bluetooth 5.3")
     -> description (one line) and attributes["page"]["specs"] ({"Güç": "24W", ...})
   A page that no longer exists is recorded as missing and not asked for again.

Columns: model_code, storage, RAM and screen size come from the name (name_parser), and
the spec list fills what the name lacks. color comes from the page, brand from the store.

Join key: retailer_product_id == `Product ID` in the daily CSV.

    python scrapers/dr_specs.py                 # crawl, fetch new product pages, save
    python scrapers/dr_specs.py --limit 30      # fetch at most 30 product pages (a test)
    python scrapers/dr_specs.py --no-pages      # crawl only, no product pages
    python scrapers/dr_specs.py --offline       # no requests: rebuild the columns from the file
    python scrapers/dr_specs.py --refresh       # fetch every product page again

First run: ~2,500 product pages at one a second, about an hour. Progress is saved every
100 pages, and the run stops after 5 failed pages in a row, so a stopped run continues
where it left off.

Output: data/tech/clean/dr_specs.csv (cleaned by clean_tech.py on save)
"""

import argparse
import csv
import html
import json
import logging
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup

import common
import name_parser

BASE_URL = "https://www.dr.com.tr"
ELECTRONICS_INDEX_URL = f"{BASE_URL}/kategori/elektronik"
OFFICE_TECH_URL = f"{BASE_URL}/kategori/ofis-teknolojileri"

# The study's allowlist (dr_scraper.py): technology categories only.
TECH_CATEGORY_ROOTS = [
    "Ev Elektroniği", "Tablet & PC Aksesuarları", "Oyun & Konsol", "Telefon Aksesuarları",
    "Foto & Kamera", "Küçük Ev Aletleri", "Telefon", "Giyilebilir Teknoloji", "Isıtma ve Soğutma",
    "Kişisel Bakım & Sağlık", "Kobo E-kitap Okuyucular", "Outdoor",
]
EXCLUDED_SUBCATEGORIES = {"Bavul & Valiz", "Cricut Sarf Malzemeleri", "Giyotinler"}

LIST_DELAY = 0.5
PAGE_DELAY = 1.0
SAVE_EVERY = 100  # product pages; a stopped run keeps what it fetched
MAX_FAILURES_IN_A_ROW = 5

# data-gtm values that change from day to day; prices and stock are in the daily files.
VOLATILE_CARD_KEYS = {"index", "price", "quantity", "item_stock", "item_discount", "discount_rate",
                      "number_of_favorites", "number_of_comments", "item_rating", "new_badge",
                      "item_list_id", "item_list_name"}
VOLATILE_PAGE_GTM_KEYS = {"price", "quantity"}

DAILY_RE = re.compile(r"^dr_(\d{4}-\d{2}-\d{2})\.csv$")
LD_JSON_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
SPEC_LINE_RE = re.compile(r"^[•\-*·]?\s*([^:]{2,40}?)\s*:\s*(.+)$")
BULLET_RE = re.compile(r"\s*•\s*")

# The store's spec labels that fill a column the name left empty (first label found wins).
# Not "Kapasite": on a camera it is "128GB'a kadar Micro SD Desteği", what it accepts.
STORAGE_KEYS = ["Dahili Hafıza", "Depolama", "Depolama Kapasitesi", "Hafıza", "Dahili Depolama"]
RAM_KEYS = ["RAM", "Ram", "RAM Kapasitesi", "Bellek"]
SCREEN_KEYS = ["Ekran Boyutu", "Ekran", "Ekran Boyutu (inç)"]
PROCESSOR_KEYS = ["İşlemci", "Çipset", "İşlemci Modeli"]
# Not "Bluetooth": mostly "Evet" / "Hayır".
CONNECTIVITY_KEYS = ["Bağlantı", "Bağlantılar", "Bağlantı Türü", "Bağlantı Tipi", "Bağlantı Teknolojisi"]
CAPACITY_KEYS = ["Batarya Kapasitesi", "Pil Kapasitesi", "Kapasite", "Hacim", "Batarya", "Pil",
                 "Hazne Kapasitesi", "Su Haznesi"]
MODEL_KEYS = ["Model", "Model Kodu", "Model No", "Model Numarası", "Ürün Kodu", "Üretici Kodu"]
CAPACITY_RE = re.compile(r"\d[\d.,]*\s*(?:mAh|Wh|litre|lt|L|ml|kg|Btu\S*)(?![a-zçğıöşü])", re.IGNORECASE)
# Memory cards, USB sticks and drives are accessories, but their size is what they are.
STORAGE_MEDIA = ("Veri Depolama", "Hafıza Kartları")

log = logging.getLogger("dr_specs")


# ── 1. the inflation study's daily files ────────────────────────────────────

def daily_history(datas):
    """Product ID -> {first_seen, last_seen, row (latest)}, from every daily file that has ids."""
    folder = datas / "08_Communication" / "DR"
    files = sorted((m.group(1), path) for path in folder.glob("dr_*.csv") if (m := DAILY_RE.match(path.name)))
    history, used = {}, []
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if "Product ID" not in (reader.fieldnames or []):
                continue  # before 2026-05-31 (or an empty file): no ids
            used.append(date)
            for row in reader:
                pid = row.get("Product ID")
                if not pid or not row.get("product_name"):
                    continue
                old = history.get(pid)
                history[pid] = {"first_seen": old["first_seen"] if old else date, "last_seen": date, "row": row}
    if used:
        log.info("daily files: %d (%s .. %s), %d products", len(used), used[0], used[-1], len(history))
    else:
        log.warning("no dr_YYYY-MM-DD.csv with Product ID in %s; set --datas or INFLATION_DATAS", folder)
    return history


# ── 2. category pages ───────────────────────────────────────────────────────

def norm(text):
    return " ".join((text or "").split())


def get(session, url):
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return response


def categories(session):
    """(name, url) of the allowlisted technology categories, plus office technology."""
    soup = BeautifulSoup(get(session, ELECTRONICS_INDEX_URL).text, "lxml")
    found = {}
    for link in soup.select("a.dr-flex-between[href]"):
        name, href = norm(link.get_text(" ", strip=True)), link.get("href", "").strip()
        if name in TECH_CATEGORY_ROOTS and href.startswith("/kategori/"):
            found[name] = urljoin(BASE_URL, href)
    for name in TECH_CATEGORY_ROOTS:
        if name not in found:
            log.warning("category missing from the electronics index: %s", name)
    return [(name, found[name]) for name in TECH_CATEGORY_ROOTS if name in found] + \
           [("Ofis Teknolojileri", OFFICE_TECH_URL)]


def page_url(url, number):
    if number <= 1:
        return url
    split = urlsplit(url)
    params = dict(parse_qsl(split.query, keep_blank_values=True), Page=str(number))
    return urlunsplit((split.scheme, split.netloc, split.path, urlencode(params), split.fragment))


def json_attr(element, name):
    try:
        return json.loads(element.get(name) or "{}")
    except json.JSONDecodeError:
        return {}


def parse_card(card, source):
    gtm = json_attr(card, "data-gtm")
    pid = str(card.get("data-id") or gtm.get("item_id") or "").strip()
    if not pid or norm(str(gtm.get("item_category3", ""))) in EXCLUDED_SUBCATEGORIES:
        return None
    link = card.select_one("a[href*='urunno=']")
    images = [el.get("data-image-url") for el in card.select("[data-image-url]") if el.get("data-image-url")]
    if not images:
        img = card.select_one("img[data-src], img[src]")
        images = [img.get("data-src") or img.get("src")] if img else []
    return pid, {
        "gtm": {k: v for k, v in gtm.items() if k not in VOLATILE_CARD_KEYS},
        "variation_id": card.get("variationid") or "",
        "group_id": str(json_attr(card, "data-gtm-vl").get("item_group_id") or ""),
        "url": urljoin(BASE_URL, link["href"]) if link else "",
        "images": images,
        "sources": [source],
    }


def crawl(session, page_limit=None):
    """Product ID -> card data, for every product the technology categories list today."""
    cards = {}
    for name, url in categories(session):
        number, pages = 1, None
        while pages is None or number <= pages:
            try:
                soup = BeautifulSoup(get(session, page_url(url, number)).text, "lxml")
            except requests.RequestException as e:
                log.error("%s page %d skipped: %s", name, number, e)
                if pages is None:
                    break
                number += 1
                continue
            if pages is None:
                numbers = [int(a["data-number"]) for a in soup.select(".pagination a[data-number]")
                           if a.get("data-number", "").isdigit()]
                pages = min(max(numbers, default=1), page_limit or 10 ** 6)
            for card in soup.select(".prd.js-prd-item"):
                parsed = parse_card(card, name)
                if parsed:
                    pid, data = parsed
                    if pid in cards:
                        cards[pid]["sources"] = sorted(set(cards[pid]["sources"]) | {name})
                    else:
                        cards[pid] = data
            number += 1
            time.sleep(LIST_DELAY)
        log.info("%s: %d pages, %d products so far", name, pages or 0, len(cards))
    return cards


# ── 3. product pages ────────────────────────────────────────────────────────

def ld_product(text):
    """The schema.org Product block of a product page, or {}."""
    for block in LD_JSON_RE.findall(text):
        try:
            data = json.loads(block, strict=False)  # descriptions can hold raw line breaks
        except json.JSONDecodeError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") == "Product":
                return item
    return {}


def spec_lines(container):
    """The description's lines: <br>, <p> and <li> are line breaks, and so is a '•'."""
    if container is None:
        return []
    for br in container.find_all("br"):
        br.replace_with("\n")
    for block in container.find_all(["p", "li", "div", "tr"]):
        block.insert_after("\n")
    text = container.get_text("")
    lines = []
    for line in text.split("\n"):
        lines += [norm(part) for part in BULLET_RE.split(line)]
    return [line for line in lines if line]


def specs_from(lines):
    """{'Güç': '24W (12W + 12W)', ...} from 'Key: value' lines; the first value of a key wins."""
    specs = {}
    for line in lines:
        match = SPEC_LINE_RE.match(line)
        if match and not match.group(1).strip().lower().startswith("http"):
            specs.setdefault(norm(match.group(1)), norm(match.group(2)))
    return specs


def parse_page(text, date):
    soup = BeautifulSoup(text, "lxml")
    ld = ld_product(text)
    cart = soup.select_one(".prd-cart[data-gtm]")
    gtm = {k: v for k, v in json_attr(cart, "data-gtm").items() if k not in VOLATILE_PAGE_GTM_KEYS} if cart else {}
    variants = {}
    for button in soup.select(".js-variant-item[data-code]"):
        label = button.select_one(".variant-item-wrapper span")
        variants[button["data-code"]] = norm(label.get_text(" ", strip=True)) if label else ""
    lines = spec_lines(soup.select_one(".js-detail-product"))
    offers = ld.get("offers") or {}
    images = ld.get("image") or []
    return {
        "fetched": date,
        "name": norm(html.unescape(ld.get("name") or "")),
        "brand": norm(ld.get("brand") if isinstance(ld.get("brand"), str) else (ld.get("brand") or {}).get("name", "")),
        "color": norm(ld.get("color") or gtm.get("dimension13") or ""),
        "gtin13": str(ld.get("gtin13") or "").strip(),
        "sku": str(ld.get("sku") or "").strip(),
        "category": norm(html.unescape(ld.get("category") or "")),
        "condition": (offers.get("itemCondition") or "").rsplit("/", 1)[-1],
        "images": images if isinstance(images, list) else [images],
        "gtm": gtm,
        "variants": variants,
        "description": lines,
        "specs": specs_from(lines),
    }


def fetch_pages(session, todo, pages, date, save):
    """Fetch the pages in todo [(pid, url)], adding to pages; save() every SAVE_EVERY pages."""
    in_a_row = 0
    for i, (pid, url) in enumerate(todo, 1):
        try:
            response = session.get(url, timeout=30)
            if response.status_code == 404 or "urunno=" not in response.url.lower():
                pages[pid] = {"fetched": date, "missing": True}  # gone, or redirected to a category
            else:
                response.raise_for_status()
                pages[pid] = parse_page(response.text, date)
            in_a_row = 0
        except requests.RequestException as e:
            in_a_row += 1
            log.warning("%s: %s", url, e)
            if in_a_row >= MAX_FAILURES_IN_A_ROW:
                log.error("%d pages failed in a row; stopping (a new run continues from here)", in_a_row)
                break
        if i % SAVE_EVERY == 0:
            log.info("product pages: %d/%d", i, len(todo))
            save()
        time.sleep(PAGE_DELAY)


# ── one spec row ────────────────────────────────────────────────────────────

def first(specs, keys):
    return next((specs[k] for k in keys if specs.get(k)), "")


def to_spec(pid, card, page, daily, colors, today, listed):
    """One spec row from whatever is known about the product: card (its listing card),
    page (its product page), daily (its latest daily-file row and dates). listed: on the site today."""
    card, page = card or {}, page or {}
    row = (daily or {}).get("row") or {}
    gtm = card.get("gtm") or {}
    specs = page.get("specs") or {}

    name = page.get("name") or norm(gtm.get("item_name")) or norm(row.get("product_name"))
    item = row.get("sub_category_number") or ""
    device = item != common.TUIK08_ACCESSORIES
    parsed = name_parser.parse_name(name, device=device)

    levels = [norm(str(gtm.get(k) or "")) for k in ("item_category", "item_category2", "item_category3", "item_category4")]
    category = " > ".join(level for level in levels if level) or page.get("category", "").replace("/", " > ") \
        or row.get("Category Path") or ""

    # "BSWX5 / Bilicra Mini" -> "BSWX5"; a name such as "H626BT Pro" is dropped by clean_tech.py (kept in quality_reason)
    model = parsed["model_code"] or first(specs, MODEL_KEYS).split(" / ")[0].strip()
    storage, ram, screen = parsed["storage_gb"], parsed["ram_gb"], parsed["screen_size_in"]
    if any(media in category for media in STORAGE_MEDIA):
        storage = name_parser.storage_and_ram(name)[0] or common.storage_gb(first(specs, STORAGE_KEYS + ["Kapasite"]))
    if device:
        storage = storage or common.storage_gb(first(specs, STORAGE_KEYS))
        ram = ram or common.storage_gb(first(specs, RAM_KEYS))
        screen = screen or common.screen_size_in(first(specs, SCREEN_KEYS))
    capacity = CAPACITY_RE.search(first(specs, CAPACITY_KEYS))

    images = page.get("images") or card.get("images") or ([row["Image URL"]] if row.get("Image URL") else [])
    seen = [d for d in ((daily or {}).get("first_seen"), (daily or {}).get("last_seen")) if d]
    if listed and card:
        seen.append(today)

    return {
        "retailer": "DR",
        "retailer_product_id": pid,
        "model_code": model,
        "barcode": page.get("gtin13", ""),
        "name": name,
        "brand": page.get("brand") or norm(gtm.get("item_brand")) or row.get("Brand") or parsed["brand"],
        "category": category,
        "family": parsed["family"],
        "color": page.get("color") or colors.get(pid) or parsed["color"],
        "storage_gb": storage,
        "ram_gb": ram,
        "screen_size_in": screen,
        "capacity": capacity.group(0) if capacity else "",
        "processor": first(specs, PROCESSOR_KEYS),
        "connectivity": first(specs, CONNECTIVITY_KEYS),
        "condition": "used" if page.get("condition") == "UsedCondition" else "new",
        "is_bundle": False,
        "url": card.get("url") or row.get("Product URL") or "",
        "image_url": images[0] if images else "",
        "description": " | ".join(page.get("description") or []),
        "attributes": {
            "tuik_item": item,
            "variation_id": card.get("variation_id") or row.get("Variation ID") or "",
            "group_id": card.get("group_id", ""),
            "listed_on_site": bool(listed),
            "source": "page" if page.get("name") else ("listing" if card else "daily_file"),
            "card": gtm,
            "categories": card.get("sources", []),
            "images": images,
            "page": {k: v for k, v in page.items() if k not in ("description", "images")},
        },
        "first_seen": min(seen) if seen else today,
        "last_seen": max(seen) if seen else today,
    }


def saved_state(path):
    """What earlier runs kept: Product ID -> (card, page). Rows from before this version have neither."""
    cards, pages = {}, {}
    for pid, row in common.load_specs(path).items():
        try:
            attrs = json.loads(row.get("attributes") or "{}")
        except json.JSONDecodeError:
            continue
        page = attrs.get("page") or {}
        if page.get("fetched"):
            page["description"] = [part for part in (row.get("description") or "").split(" | ") if part]
            page["images"] = attrs.get("images") or []
            pages[pid] = page
        if attrs.get("card"):
            cards[pid] = {"gtm": attrs["card"], "variation_id": attrs.get("variation_id", ""),
                          "group_id": attrs.get("group_id", ""), "url": row.get("url", ""),
                          "images": attrs.get("images") or [], "sources": attrs.get("categories") or [],
                          "listed": bool(attrs.get("listed_on_site"))}
    return cards, pages


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--datas", type=Path, default=common.INFLATION_DATAS,
                        help="the inflation study's Datas folder (default: %(default)s)")
    parser.add_argument("--limit", type=int, help="fetch at most this many product pages")
    parser.add_argument("--page-limit", type=int, help="read at most this many listing pages per category (a test)")
    parser.add_argument("--no-pages", action="store_true", help="crawl the categories, fetch no product pages")
    parser.add_argument("--offline", action="store_true", help="no requests: rebuild the columns from the saved file")
    parser.add_argument("--refresh", action="store_true", help="fetch every product page again")
    args = parser.parse_args()

    today = common.today()
    path = common.specs_path("DR")
    old_cards, pages = saved_state(path)
    history = daily_history(args.datas)

    cards = {}
    session = common.make_session({"Referer": BASE_URL + "/"})
    if not args.offline:
        try:
            cards = crawl(session, args.page_limit)
        except requests.RequestException as e:
            log.error("category crawl failed: %s", e)
        log.info("listed on the site today: %d products", len(cards))
        if not cards:
            log.error("no products listed; nothing fetched (use --offline to rebuild from the file)")
            sys.exit(1)

    def save():
        colors = {code: color for page in pages.values() for code, color in (page.get("variants") or {}).items() if color}
        rows = []
        for pid in set(cards) | set(history) | set(old_cards) | set(pages):
            if args.offline:  # the listing as the last online run saw it
                card, listed = old_cards.get(pid), (old_cards.get(pid) or {}).get("listed", False)
            else:
                card, listed = cards.get(pid), pid in cards
            rows.append(to_spec(pid, card, pages.get(pid), history.get(pid), colors, today, listed))
        return common.merge_and_save("DR", rows)

    if not args.offline and not args.no_pages:
        # Products listed today first, then the ones that left the site (their pages often still exist).
        listed = [(pid, card["url"]) for pid, card in cards.items() if card["url"]]
        gone = [(pid, entry["row"].get("Product URL")) for pid, entry in history.items()
                if pid not in cards and entry["row"].get("Product URL")]
        todo = [(pid, url) for pid, url in listed + gone if args.refresh or pid not in pages]
        if args.limit is not None:
            todo = todo[:args.limit]
        log.info("product pages to fetch: %d (%d already fetched)", len(todo), len(pages))
        fetch_pages(session, todo, pages, today, save)

    out, added, updated, kept = save()
    rows = list(common.load_specs(out).values())
    filled = {c: sum(1 for r in rows if r[c]) for c in
              ("model_code", "barcode", "brand", "color", "storage_gb", "ram_gb", "screen_size_in",
               "capacity", "processor", "connectivity", "description", "image_url")}
    log.info("%s: %d new, %d updated, %d kept; %d product pages fetched", out, added, updated, kept,
             sum(1 for p in pages.values() if not p.get("missing")))
    log.info("filled: %s", ", ".join(f"{c} {n}" for c, n in filled.items()))


if __name__ == "__main__":
    main()
