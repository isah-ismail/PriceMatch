"""
MediaMarkt Türkiye (mediamarkt.com.tr) tech catalog & daily price scraper.

Reads MediaMarkt's public tech category pages (allowed by robots.txt), parses the
embedded Apollo state (`window.__PRELOADED_STATE__`), and writes:
  1. Daily raw snapshot:  data/tech/raw/mediamarkt_YYYY-MM-DD.csv
  2. Clean spec catalog:  data/tech/clean/mediamarkt_specs.csv (merged via common.merge_and_save)
  3. Optional InflationResearchStudy copy via --datas-out

Each category page yields 12 products with id, productName, manufacturerName (brand),
ean (barcode), price, onlineStatus, urlRelative, and productMainImage — no per-product
detail page requests are needed.

Cron-friendly usage:
    python scrapers/mediamarkt_tech_specs.py
    python scrapers/mediamarkt_tech_specs.py --own-only
    python scrapers/mediamarkt_tech_specs.py --max-pages 10 --workers 3
    python price_match/build_price_sample.py
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import json
import logging
import math
import random
import re
import sys
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import clean
import common
import name_parser
import product_images

BASE_URL = "https://www.mediamarkt.com.tr"
STATE_RE = re.compile(r"window\.__PRELOADED_STATE__\s*=\s*(\{.*?\});?\s*</script>", re.S)

# Curated MediaMarkt tech categories mapped to TÜİK COICOP 08 sub-category codes.
# Format: (category_slug, category_id, tuik_sub_category_number)
TECH_CATEGORIES = [
    # 0812002 - Cep telefonu
    ("cep-telefonlari", 504171, "0812002"),
    ("katlanabilir-telefonlar", 903527, "0812002"),
    ("tuslu-telefon", 676008, "0812002"),
    ("ev-telefonu", 465602, "0812002"),
    ("telsiz-telefon", 465604, "0812002"),
    # 0813101 - Bilgisayar
    ("laptop", 504926, "0813101"),
    ("oyuncu-laptop", 878043, "0813101"),
    ("tabletler", 639520, "0813101"),
    ("masaustu-bilgisayarlar", 504957, "0813101"),
    ("masaustu-oyun-bilgisayari", 636099, "0813101"),
    ("mini-masaustu-bilgisayar", 90511, "0813101"),
    ("e-kitap-okuyucu", 814519, "0813101"),
    # 0813209 - Bilgisayar çevre birimleri
    ("monitor", 818179, "0813209"),
    ("oyuncu-monitoru", 818180, "0813209"),
    ("klavye", 798012, "0813209"),
    ("oyuncu-klavye", 875086, "0813209"),
    ("mouse", 798014, "0813209"),
    ("oyuncu-mouse", 798054, "0813209"),
    ("klavye-mouse-set", 798013, "0813209"),
    ("yazici", 90474, "0813209"),
    ("tarayici", 90475, "0813209"),
    ("3d-yazici", 90476, "0813209"),
    ("harici-diskler", 504973, "0813209"),
    ("solid-state-disk-drive-ssd", 798099, "0813209"),
    ("tasinabilir-ssd", 90469, "0813209"),
    ("usb-bellekler", 504972, "0813209"),
    ("microsd-sd-kartlar", 830024, "0813209"),
    ("ekran-karti", 679035, "0813209"),
    ("anakart", 798063, "0813209"),
    ("ram", 798060, "0813209"),
    ("bilgisayar-kasasi", 798061, "0813209"),
    ("guc-kaynagi-power-supply", 797541, "0813209"),
    ("kesintisiz-guc-kaynagi-ups", 504942, "0813209"),
    ("modemler", 798017, "0813209"),
    ("router", 90470, "0813209"),
    ("wi-fi-adaptor", 90500, "0813209"),
    ("web-kameralar", 798019, "0813209"),
    ("grafik-tablet", 90513, "0813209"),
    # 0814007 - Televizyon
    ("televizyon", 465019, "0814007"),
    ("oled-tv", 675550, "0814007"),
    ("qled-tv", 676010, "0814007"),
    ("tv-box", 795021, "0814007"),
    ("tv-stick", 90478, "0814007"),
    # 0814001 - Ses ve görüntü ekipmanı
    ("kulakliklar", 795538, "0814001"),
    ("tws-kulaklik", 836519, "0814001"),
    ("kulak-ustu-kulakliklar", 795551, "0814001"),
    ("oyuncu-kulakliklari", 837510, "0814001"),
    ("hoparlor", 795527, "0814001"),
    ("bluetooth-hoparlorler", 795521, "0814001"),
    ("soundbar", 795536, "0814001"),
    ("mikrofon", 795529, "0814001"),
    ("projeksiyon-cihazlari", 465027, "0814001"),
    ("fotograf-makineleri", 811020, "0814001"),
    ("aksiyon-kamerasi", 811039, "0814001"),
    ("drone", 811034, "0814001"),
    ("guvenlik-kamerasi", 817508, "0814001"),
    ("oyun-konsollari", 465863, "0814001"),
    # 0819103 - Diğer iletişim cihazları (giyilebilir)
    ("akilli-saatler", 862018, "0819103"),
    ("akilli-bileklik", 644040, "0819103"),
    ("akilli-cocuk-saati", 90413, "0819103"),
    # 0819201 - Bilgi ve iletişim aksesuarları
    ("tasinabilir-sarj-cihazlari", 612548, "0819201"),
    ("sarj-adaptorleri", 830015, "0819201"),
    ("kablosuz-sarj-cihazlari", 830011, "0819201"),
    ("sarj-kablolari", 830013, "0819201"),
    ("hdmi-kablo", 675564, "0819201"),
    ("usb-hub-coklayici", 504952, "0819201"),
    ("laptop-sarj-aletleri", 640542, "0819201"),
    ("pc-joystick-ve-gamepad", 798056, "0819201"),
    ("direksiyon-seti", 786019, "0819201"),
    ("oyun-konsolu-aksesuarlari", 640601, "0819201"),
    ("tablet-kalemi", 640547, "0819201"),
]

RAW_FIELDS = [
    "product_id",
    "product_name",
    "price",
    "currency",
    "category_number",
    "sub_category_number",
    "ean",
    "brand",
    "url",
    "image_url",
    "in_stock",
    "is_marketplace",
    "is_bundle",
    "category_slug",
]

log = logging.getLogger("mediamarkt_tech_specs")


def make_session():
    retry = Retry(
        total=4,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({
        "User-Agent": common.USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    })
    return session


def check_robots(session):
    robots = urllib.robotparser.RobotFileParser()
    resp = session.get(f"{BASE_URL}/robots.txt", timeout=30)
    resp.raise_for_status()
    robots.parse(resp.text.splitlines())
    sample_url = f"{BASE_URL}/tr/category/{TECH_CATEGORIES[0][0]}-{TECH_CATEGORIES[0][1]}.html?page=2"
    if not robots.can_fetch(common.USER_AGENT, sample_url):
        raise RuntimeError("robots.txt disallows MediaMarkt category pagination")
    return robots.crawl_delay(common.USER_AGENT) or 0


def parse_state(html_text):
    match = STATE_RE.search(html_text)
    if not match:
        return None
    return json.loads(re.sub(r":undefined([,}\]])", r":null\1", match.group(1)))


def parse_page(state, slug, tuik_item):
    """Extract (total_products, max_page, items_list) from MediaMarkt Apollo state."""
    cache = state.get("apolloState") or {}
    root = cache.get("ROOT_QUERY") or {}
    cat_v = next((v for k, v in root.items() if k.startswith("categoryV4")), None)
    if not cat_v:
        return 0, 1, []
    total = int(cat_v.get("totalProducts") or 0)
    paging = cat_v.get("paging") or {}
    page_count = int(paging.get("pageCount") or 1)
    max_page = min(page_count, int(paging.get("maxPage") or 30))

    cores = {}
    prices = {}
    media = {}
    status = {}
    for key, val in cache.items():
        if not isinstance(val, dict) or not val.get("id"):
            continue
        pid = val["id"]
        if key.startswith("CofrCoreFeature:"):
            cores[pid] = val
        elif key.startswith("CofrPriceFeature:"):
            prices[pid] = val
        elif key.startswith("CofrMediaAssetsFeature:"):
            media[pid] = val
        elif key.startswith("CofrOnlineStatusFeature:"):
            status[pid] = val

    items = []
    for full_id, core in cores.items():
        if (core.get("isProductOfTypeService")
                or core.get("isProductOfTypeWarranty")
                or core.get("isProductOfTypeDigitalDownload")
                or core.get("isProductOfTypeDigitalSubscription")):
            continue
        short_id = full_id.rsplit(":", 1)[-1].strip()
        name = " ".join((core.get("productName") or "").split())
        if not short_id or not name:
            continue
        pfeat = prices.get(full_id) or {}
        amount = (pfeat.get("price") or {}).get("amount")
        currency = pfeat.get("currency") or "TRY"
        mfeat = media.get(full_id) or {}
        rel_url = mfeat.get("urlRelative") or core.get("urlRelative") or ""
        url = urljoin(BASE_URL, rel_url) if rel_url else ""
        img_raw = (mfeat.get("productMainImage") or {}).get("link") or ""
        img_url = product_images.image_url(img_raw, url) if img_raw else ""
        sfeat = status.get(full_id) or {}
        online = sfeat.get("onlineStatus") or ""
        in_stock = bool(sfeat.get("isAvailableAndBuyable")) or online == "AVAILABLE"
        is_mkt = bool(core.get("isProductOfTypeMarketplace") or pfeat.get("isProductOfTypeMarketplace"))
        is_bundle = bool(core.get("isProductOfTypeBundle") or pfeat.get("isProductOfTypeBundle"))
        items.append({
            "product_id": short_id,
            "product_name": name,
            "price": f"{float(amount):.2f}" if amount else "",
            "currency": currency,
            "category_number": "8",
            "sub_category_number": tuik_item,
            "ean": clean.barcode(core.get("ean")),
            "brand": (core.get("manufacturerName") or "").strip(),
            "url": url,
            "image_url": img_url,
            "in_stock": "True" if in_stock else "False",
            "is_marketplace": "True" if is_mkt else "False",
            "is_bundle": "True" if is_bundle else "False",
            "category_slug": slug,
        })
    return total, max_page, items


def scrape_category(slug, cat_id, tuik_item, max_pages, delay):
    url = f"{BASE_URL}/tr/category/{slug}-{cat_id}.html"
    found = {}
    with make_session() as session:
        page = 1
        limit = max_pages
        while page <= limit:
            time.sleep(delay + random.uniform(0.6, 1.3))
            try:
                resp = session.get(url, params={"page": page} if page > 1 else None, timeout=45)
                resp.raise_for_status()
            except requests.RequestException as exc:
                log.warning("%s page %d failed: %s", slug, page, exc)
                break
            state = parse_state(resp.text)
            if not state:
                log.warning("%s page %d: no __PRELOADED_STATE__", slug, page)
                break
            total, site_max, batch = parse_page(state, slug, tuik_item)
            if page == 1:
                limit = min(max_pages, site_max, math.ceil(total / 12) if total else 1)
            if not batch:
                break
            new_count = 0
            for item in batch:
                pid = item["product_id"]
                if pid not in found:
                    found[pid] = item
                    new_count += 1
            if new_count == 0:
                break
            page += 1
    return slug, found


def to_spec(item, date):
    name = item["product_name"]
    tuik = item["sub_category_number"]
    parsed = name_parser.parse_name(name, device=tuik != common.TUIK08_ACCESSORIES)
    brand = item["brand"] or parsed["brand"]
    return {
        **parsed,
        "retailer": "MediaMarkt",
        "retailer_product_id": item["product_id"],
        "category_number": item["category_number"],
        "sub_category_number": tuik,
        "barcode": item["ean"],
        "name": name,
        "brand": brand,
        "category": common.TUIK08_CATEGORIES.get(tuik, "Diğer"),
        "capacity": "",
        "processor": "",
        "connectivity": "",
        "condition": "display" if "teşhir" in name.lower() else ("used" if "yenilenmiş" in name.lower() else "new"),
        "is_bundle": item["is_bundle"] == "True",
        "url": item["url"],
        "image_url": item["image_url"],
        "attributes": {
            "source": "mediamarkt_category_apollo",
            "tuik_item": tuik,
            "category_slug": item["category_slug"],
            "is_marketplace": item["is_marketplace"] == "True",
            "ean": item["ean"],
        },
        "first_seen": date,
        "last_seen": date,
    }


def write_raw_csv(path, items):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RAW_FIELDS, lineterminator="\n")
        writer.writeheader()
        for pid in sorted(items):
            writer.writerow(items[pid])
    tmp.replace(path)


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--max-pages", type=int, default=30,
                        help="maximum pages per category (site max is 30, default: 30)")
    parser.add_argument("--workers", type=int, default=3,
                        help="concurrent category threads (default: 3)")
    parser.add_argument("--own-only", action="store_true",
                        help="keep only MediaMarkt's own retail offers (exclude 3rd-party marketplace)")
    parser.add_argument("--datas-out", type=Path, default=None,
                        help="optional directory to also write mediamarkt_YYYY-MM-DD.csv (e.g. Datas/08_Communication/MediaMarkt)")
    args = parser.parse_args()

    started = time.time()
    with make_session() as session:
        delay = check_robots(session)
    log.info("robots.txt ok (crawl-delay=%s); scraping %d tech categories (max_pages=%d, workers=%d)",
             delay or "none", len(TECH_CATEGORIES), args.max_pages, args.workers)

    products = {}
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(scrape_category, slug, cid, tuik, args.max_pages, delay): slug
            for slug, cid, tuik in TECH_CATEGORIES
        }
        for fut in as_completed(futures):
            done += 1
            slug = futures[fut]
            try:
                _, batch = fut.result()
                for pid, item in batch.items():
                    if args.own_only and item["is_marketplace"] == "True":
                        continue
                    # Prefer MediaMarkt's own offer or an in-stock offer with a price if seen in two categories
                    prev = products.get(pid)
                    if prev is None:
                        products[pid] = item
                    elif (prev["is_marketplace"] == "True" and item["is_marketplace"] == "False") or (
                            not prev["price"] and item["price"]):
                        products[pid] = item
            except Exception as exc:
                log.warning("%s failed: %s", slug, exc)
            if done % 10 == 0 or done == len(TECH_CATEGORIES):
                log.info("Progress: %d/%d categories, %d unique products (%.0fs)",
                         done, len(TECH_CATEGORIES), len(products), time.time() - started)

    if not products:
        log.error("No products collected; skipping output.")
        sys.exit(1)

    date = common.today()
    raw_path = common.DATA_DIR / "tech" / "raw" / f"mediamarkt_{date}.csv"
    write_raw_csv(raw_path, products)
    log.info("Saved daily raw CSV: %s (%d products)", raw_path, len(products))

    if args.datas_out:
        extra_path = args.datas_out / f"mediamarkt_{date}.csv"
        write_raw_csv(extra_path, products)
        log.info("Also saved copy to %s", extra_path)

    specs = [to_spec(item, date) for item in products.values()]
    spec_path, added, updated, kept = common.merge_and_save("MediaMarkt", specs)
    log.info("%s: %d new, %d updated, %d kept (duration %.0fs)",
             spec_path, added, updated, kept, time.time() - started)


if __name__ == "__main__":
    main()
