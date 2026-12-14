"""Collect public Teknosa tech listings with Chrome. See scrapers/README.md."""

import argparse
import asyncio
from collections import deque
import csv
import gzip
import logging
import re
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urljoin

from lxml import html

import clean
import common
import name_parser
import product_images

BASE_URL = "https://www.teknosa.com"
log = logging.getLogger("teknosa_tech_specs")

# Public category paths from Teknosa's Category-tr-TRY sitemap, grouped as
# in mediamarkt_tech_specs. Use ordinary pagination only (no search or filters).
CATEGORIES = {
    "0812002": [
        "cep-telefonu-c-100001", "masaustu-telsiz-telefon-c-100005",
    ],
    "0813101": [
        "laptop-notebook-c-116004", "tablet-c-116012", "masaustu-bilgisayar-c-116011",
        "gaming-laptop-c-116006001", "gaming-masaustu-c-116006002",
        "e-kitap-okuyucu-c-116002",
    ],
    "0814007": [
        "televizyonlar-c-101001", "media-player-akilli-tv-kutusu-c-101014",
    ],
    "0819103": [
        "akilli-saat-c-100004001", "akilli-bileklik-c-100004002", "akilli-cocuk-saati-c-100004005",
    ],
    "0814001": [
        "bluetooth-kulaklik-c-10000601", "kulak-ici-kulaklik-c-10000603",
        "kulak-ustu-kulaklik-c-10000604", "oyuncu-kulakligi-c-119005003",
        "bluetooth-hoparlor-c-101005001", "bilgisayar-hoparloru-c-116010003",
        "soundbar-c-101005004", "mikrofon-c-123005005", "projeksiyon-cihazi-c-101004007",
        "fotograf-makinesi-c-10701", "aksiyon-kamera-c-1070201",
        "drone-multikopter-c-123002001", "ip-network-kamera-c-101013003",
        "oyun-konsolu-c-119007",
    ],
    "0813209": [
        "monitor-ekran-c-116010011", "oyuncu-monitoru-c-119005001",
        "klavye-c-116010005", "oyuncu-klavyesi-c-119005008", "mouse-c-116010008",
        "oyuncu-faresi-c-119005002", "klavye-mouse-seti-c-116010006",
        "lazer-yazici-c-116008001", "tankli-yazici-c-116008002",
        "tarayici-c-116008009", "3d-yazici-c-116008004",
        "tasinabilir-hard-disk-c-116013004", "ssd-c-116001008", "tasinabilir-ssd-c-116013005",
        "usb-bellek-c-116013006", "ekran-karti-c-116001004", "anakart-c-116001002",
        "ram-c-116001003", "bilgisayar-kasasi-c-116001009", "guc-kaynagi-c-116001005",
        "vdsl-modem-c-116005001", "router-c-116005009", "wireless-adaptor-c-116005010",
        "webcam-c-116010010", "grafik-tabletler-c-116010004",
    ],
    "0819201": [
        "tasinabilir-sarj-aleti-c-100002001", "sarj-aleti-c-100002003",
        "sarj-kablosu-c-100002012", "hdmi-kablo-c-101002013",
        "kablo-cevirici-coklayici-c-116010002", "laptop-adaptor-c-116003005",
        "joystick-gamepad-c-119005007", "oyun-konsolu-aksesuari-c-119003",
        "tablet-kalemi-c-116007002",
    ],
}


def page_url(path, index):
    return f"{BASE_URL}/{path}" + (f"?page={index}" if index else "")


def read_page(body, index):
    doc = html.fromstring(body, parser=html.HTMLParser(encoding="utf-8"))
    cards = doc.xpath('//div[@id="product-item" and @data-product-id]')
    if not cards:
        raise ValueError("missing product cards")
    pages = doc.xpath('//*[@data-plp-page]/@data-plp-page')
    if pages and str(index) not in pages:
        raise ValueError(f"wrong page returned ({pages[0]})")
    more = doc.xpath('//a[@rel="next"]/@href')
    has_next = any(link.endswith(f"?page={index + 1}") for link in more)
    return doc, has_next


async def fetch(page, path, index, date):
    if page is None:
        raise RuntimeError(f"Missing cached page: {path} page {index}")
    await asyncio.sleep(1)
    if common.today() != date:
        raise RuntimeError("Date changed during collection. Start a new snapshot.")
    response = await page.goto(page_url(path, index), wait_until="commit", timeout=45000)
    if response.status in (403, 429):
        retry = response.headers.get("retry-after")
        hint = f" Retry-After: {retry}." if retry else ""
        raise RuntimeError(f"HTTP {response.status} on {path} page {index}. Stopping.{hint}")
    if not response.ok:
        raise ValueError(f"HTTP {response.status}")
    return await response.body()


async def collect(max_pages, workers, cache, date, offline=False):
    """Cycle through categories, following the site's zero-based next links."""
    from playwright.async_api import async_playwright, Error as BrowserError

    pending = deque((path, 0) for path in CATEGORY_CODES)
    failures = []
    results = {}
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()

    async def worker(page):
        while pending:
            path, index = pending.popleft()
            file = cache / f"{path}_{index}.html.gz" if cache else None
            try:
                if file and file.exists():
                    body = gzip.decompress(file.read_bytes())
                else:
                    body = await fetch(page, path, index, date)
                doc, more = read_page(body, index)
                rows = extract_items(doc, path)
                if not rows:
                    raise ValueError("no organic product cards parsed")
                if file and not file.exists():
                    tmp = file.with_suffix(".part")
                    tmp.write_bytes(gzip.compress(body, compresslevel=1))
                    tmp.replace(file)
                results[path, index] = rows
                if more and index + 1 < max_pages:
                    pending.append((path, index + 1))
                if len(results) % 25 == 0:
                    log.info("%d pages in %.0fs, %d categories still active", len(results),
                             time.monotonic() - started, len(pending))
            except (BrowserError, ValueError) as exc:
                log.warning("%s page %d failed: %s", path, index, exc)
                failures.append((path, index))

    if offline:
        await worker(None)
    else:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(channel="chrome", headless=False)
            try:
                context = await browser.new_context(locale="tr-TR", java_script_enabled=False)
                # Only the main HTML is needed. Avoid ads, images and tracking requests.
                await context.route("**/*", lambda r: r.continue_() if r.request.resource_type == "document" else r.abort())
                tabs = [await context.new_page() for _ in range(workers)]
                await asyncio.gather(*(worker(tab) for tab in tabs))
            finally:
                await browser.close()
    log.info("Collected %d pages, %d failed", len(results), len(failures))
    return results, failures


RAW_FIELDS = [
    "product_id", "product_name", "price", "currency", "category_number",
    "sub_category_number", "ean", "brand", "url", "image_url", "in_stock",
    "is_marketplace", "is_bundle", "category_slug", "mpn", "shop_id", "shop_name",
    "category_path",
]
CATEGORY_CODES = {path: code for code, paths in CATEGORIES.items() for path in paths}


def offer_price(card):
    # This is the final amount shown on the card. data-product-price can
    # still contain the old amount when a seller offers a discount.
    value = card.get("data-price-with-discount") or card.get("data-product-price")
    try:
        price = Decimal(value or "")
    except InvalidOperation:
        return ""
    return f"{price:.2f}" if price.is_finite() and price > 0 else ""


def is_bundle(name, slug):
    # A plus sign also joins specs such as GPS + Cellular and RAM + storage.
    return bool(re.search(r"\b(bundle|hediye(?:li)?|ürün seti)\b", name, re.I)
                or re.search(r"\b(?:[2-9]|\d{2,})\s*(?:adet$|['’]?(?:li|lı|lu|lü) (?:set|paket)\b)", name, re.I)
                or (slug == "oyun-konsolu" and " + " in name))


def extract_items(doc, path):
    slug = path.rsplit("-c-", 1)[0]
    # The add-to-cart form is a sibling of the product card. The offer
    # can be in stock even when the card reports no direct retail stock.
    available = {(b.get("data-product-id"), b.get("data-product-shop-id"))
                 for b in doc.xpath('//button[@data-product-stock="Y" and @data-product-id]')}
    rows = []
    for card in doc.xpath('//div[@id="product-item" and @data-product-id]'):
        if card.xpath('.//a[@data-findgowitidplp!=""]'):
            continue  # sponsored placements can be unrelated to the selected category
        pid = card.get("data-product-id").strip()
        name = clean.text(card.get("data-product-name"))
        link = card.get("data-product-url") or ""
        if not pid.isdigit() or not name or not re.fullmatch(r"/[^/?#]+-p-" + pid, link):
            continue
        url = urljoin(BASE_URL, link)
        shop = card.get("data-shop-id", "").strip()
        seller = clean.text(card.get("data-shop-name"))
        marketplace = shop != "1001" if shop else seller.upper() != "TEKNOSA"
        rows.append({
            "product_id": pid,
            "product_name": name,
            "price": offer_price(card),
            "currency": "TRY",
            "category_number": "8",
            "sub_category_number": CATEGORY_CODES[path],
            "ean": card.get("data-product-ean", "").strip(),
            "brand": clean.text(card.get("data-product-brand")),
            "url": url,
            "image_url": product_images.image_url(card.get("data-insider-img"), url),
            "in_stock": str((pid, shop) in available),
            "is_marketplace": str(marketplace),
            "is_bundle": str(is_bundle(name, slug)),
            "category_slug": slug,
            "mpn": clean.text(card.get("data-product-mpn")),
            "shop_id": shop,
            "shop_name": seller,
            "category_path": clean.text(card.get("data-product-category-structure")),
        })
    return rows


def choose_products(results, own_only=False):
    """Prefer buyable offers, then direct retail, then the lowest price."""
    def rank(row):
        return (row["in_stock"] != "True" or not row["price"],
                row["is_marketplace"] != "False", Decimal(row["price"] or "Infinity"))

    products = {}
    for key in sorted(results):
        for row in results[key]:
            if own_only and row["is_marketplace"] != "False":
                continue
            pid = row["product_id"]
            if pid not in products or rank(row) < rank(products[pid]):
                products[pid] = row
    return products


def unique_barcode(value):
    """Some cards join a GTIN and a store code with |. Reject conflicting GTINs."""
    codes = {clean.barcode(token) for token in value.split("|")} - {""}
    if len({code.zfill(14) for code in codes}) == 1:
        return min(codes, key=len)
    return ""


# Common components and measurements that look like part numbers to the
# generic title parser. Strip them only when inferring a model from a title.
TECH_TOKEN = re.compile(
    r"\b(?:\d{1,2}/\d+(?:GB|TB)|\d+(?:GB|TB)(?:SSD|HDD|RAM)|\d+-\d+MM"
    r"|F\d+(?:\.\d+)?-\d+(?:\.\d+)?|(?:SATA|PCIE|LGA|AC|BE|GT)\d+"
    r"|\d{4,5}(?:X3D|X|F|KF|K|U|HX|HS|R))\b"
)


def name_specs(name, slug, code):
    title = re.sub(r"(\d)(GB|TB)(SSD|HDD|RAM)\b", r"\1\2 \3", name, flags=re.I)
    title = re.sub(r"(?<=\d)-inch\b", " inch", title, flags=re.I)
    specs = name_parser.parse_name(title, device=code != common.TUIK08_ACCESSORIES)
    model_title = re.sub(r"\bRTX A\d{4}\b", " ", title, flags=re.I)
    if model_title != title or TECH_TOKEN.fullmatch(specs["model_code"]):
        specs["model_code"] = name_parser.model_code(TECH_TOKEN.sub(" ", model_title))
    # Drive form factors (2.5" SSD), speaker diameters and sensor sizes
    # should not be compared with display diagonals.
    if code not in {"0812002", "0813101", "0819103"} and slug not in {
        "monitor-ekran", "oyuncu-monitoru", "televizyonlar", "grafik-tabletler",
        "oyun-konsolu", "projeksiyon-cihazi",
    }:
        specs["screen_size_in"] = None
    if slug == "ram":
        if not re.search(r"\bSSD\b", name, re.I):
            specs["ram_gb"] = specs["storage_gb"] or specs["ram_gb"]
            specs["storage_gb"] = None
    elif slug == "ekran-karti":
        specs["ram_gb"] = specs["storage_gb"] = None
    elif code == "0813101":
        if re.search(r"\d\s*TB\s*(?:RAM|Bellek)\b", name, re.I):
            specs["ram_gb"] = None  # ambiguous units on some marketplace listings
        cpu = re.search(r"\b(?:i[3579][ -]\d{4,5}[A-Z]{0,3}|(?:Core Ultra|Ryzen) [3579][ -]\d{3,5}(?:X3D|[A-Z]{0,3})"
                        r"|[MA]\d{1,2}(?: Pro| Max| Ultra)?(?= (?:Chip|Çip)))\b", name, re.I)
        if cpu:
            specs["processor"] = cpu.group()
    if slug == "tasinabilir-sarj-aleti":
        capacity = re.search(r"\b\d[\d.,]*\s*mAh\b", name, re.I)
        if capacity:
            specs["capacity"] = capacity.group()
    if slug in {"tablet", "akilli-saat", "akilli-cocuk-saati"}:
        connection = re.search(r"\b(?:GPS|Wi-?Fi)(?:\s*\+\s*Cellular)?\b", name, re.I)
        if connection:
            specs["connectivity"] = connection.group()
    return specs


def to_spec(row, date):
    name = row["product_name"]
    code = row["sub_category_number"]
    parsed = name_specs(name, row["category_slug"], code)
    mpn = row["mpn"].upper()
    if re.fullmatch(r"[A-Z0-9][A-Z0-9./-]*", mpn) and mpn not in {row["product_id"], row["ean"], "N/A"}:
        parsed["model_code"] = mpn
    condition = "new"
    if re.search(r"\b(teşhir|outlet)\b", name, re.I):
        condition = "display"
    elif re.search(r"\b(yenilenmiş|ikinci el|2\.\s*el)\b", name, re.I):
        condition = "used"

    return {
        **parsed,
        "retailer": "Teknosa",
        "retailer_product_id": row["product_id"],
        "category_number": row["category_number"],
        "sub_category_number": code,
        "name": name,
        "brand": row["brand"] or parsed["brand"],
        "barcode": unique_barcode(row["ean"]),
        "category": common.TUIK08_CATEGORIES[code],
        "condition": condition,
        "is_bundle": row["is_bundle"] == "True",
        "url": row["url"],
        "image_url": row["image_url"],
        "attributes": {
            "source": "teknosa_category",
            "tuik_item": code,
            "category_slug": row["category_slug"],
            "category_path": row["category_path"],
            "is_marketplace": row["is_marketplace"] == "True",
            "shop_id": row["shop_id"],
            "shop_name": row["shop_name"],
            "ean": row["ean"],
            "mpn": row["mpn"],
        },
        "first_seen": date,
        "last_seen": date,
    }


def write_raw_csv(path, products):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RAW_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(products[pid] for pid in sorted(products))
    tmp.replace(path)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-pages", type=int, default=30, help="pages per category (default 30)")
    parser.add_argument("--workers", type=int, default=1, choices=(1, 2), help="concurrent Chrome tabs (default 1)")
    parser.add_argument("--own-only", action="store_true", help="exclude marketplace sellers")
    parser.add_argument("--datas-out", type=Path, help="also copy the raw snapshot to this directory")
    parser.add_argument("--cache-dir", type=Path, help="save and reuse successful pages by date")
    parser.add_argument("--offline", action="store_true", help="only read today's cached pages")
    args = parser.parse_args()
    if args.max_pages < 1:
        parser.error("--max-pages must be positive")
    if args.offline and not args.cache_dir:
        parser.error("--offline requires --cache-dir")

    date = common.today()
    cache = args.cache_dir / date if args.cache_dir else None
    try:
        results, failures = asyncio.run(collect(args.max_pages, args.workers, cache, date, args.offline))
    except RuntimeError as exc:
        raise SystemExit(f"{exc} No CSV files changed.") from exc
    products = choose_products(results, args.own_only)
    if failures or not any(p["price"] and p["in_stock"] == "True" for p in products.values()):
        raise SystemExit("Incomplete scrape or no buyable offers. No CSV files changed.")
    specs = [to_spec(row, date) for row in products.values()]
    raw = common.DATA_DIR / "tech" / "raw" / f"teknosa_{date}.csv"
    write_raw_csv(raw, products)
    if args.datas_out:
        write_raw_csv(args.datas_out / raw.name, products)
    path, added, updated, kept = common.merge_and_save("Teknosa", specs)
    log.info("Saved %d products to %s", len(products), raw)
    log.info("%s: %d new, %d updated, %d kept", path, added, updated, kept)


if __name__ == "__main__":
    main()
