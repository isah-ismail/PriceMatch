"""
Pazarama (pazarama.com) tech product specs, read from the inflation study's daily CSVs
and optionally enriched with product URLs, images, and EAN-13 barcodes from Pazarama's
public K04 (Elektronik, Telefon, Bilgisayar) category pages.

Daily CSVs (Datas/08_Communication/Pazarama/pazarama_YYYY-MM-DD.csv) carry only
product_name, price, category_number, and sub_category_number (no product_id).
Join key: base_id == md5(" ".join(name.split()))[:10], prefixed with
<category_number><sub_category_number>- by common.merge_and_save().

    python scrapers/pazarama_specs.py              # build specs from daily CSVs + cached catalog
    python scrapers/pazarama_specs.py --enrich     # also fetch K04 category pages for url/image/barcode
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import hashlib
import json
import logging
import random
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import requests

import clean
import common
import name_parser
import product_images

DAILY_RE = re.compile(r"^pazarama_(\d{4}-\d{2}-\d{2})\.csv$")
K04_RE = re.compile(r"-k-K04\d*$", re.IGNORECASE)
CATEGORY_SITEMAP = "https://www.pazarama.com/sitemaps/kategoriler/sitemap_0.xml"
BASE_URL = "https://www.pazarama.com"
CATALOG_CACHE = common.CLEAN_DIR / "pazarama_catalog.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}

log = logging.getLogger("pazarama_specs")


def name_id(name):
    """Deterministic 10-hex-char join id from normalized product name."""
    return hashlib.md5(" ".join((name or "").split()).encode("utf-8")).hexdigest()[:10]


def daily_files(datas):
    folder = datas / "08_Communication" / "Pazarama"
    files = sorted(
        (m.group(1), path)
        for path in folder.glob("pazarama_*.csv")
        if (m := DAILY_RE.match(path.name))
    )
    return folder, files


def parse_category_cards(html_text):
    """Extract (normalized_name, url, image_url, productcode) from Pazarama category HTML."""
    soup = BeautifulSoup(html_text, "html.parser")
    items = []
    for card in soup.select("div.product-card"):
        code = (card.get("productcode") or "").strip()
        link = card.find("a", href=lambda h: h and "-p-" in h)
        if not link:
            continue
        name = " ".join((link.get("title") or link.get_text(" ", strip=True)).split())
        if not name:
            continue
        url = urljoin(BASE_URL, link["href"])
        imgs = [
            v
            for img in card.select('picture[data-testid="product-card-image-list"] img, img')
            for v in (img.get("data-src"), img.get("src"))
            if v
        ]
        img_url = product_images.image_url(imgs, url)
        items.append((name, url, img_url, code))
    return items


def _fetch_html(session, url, max_retries=3):
    for attempt in range(max_retries):
        try:
            resp = session.get(url, timeout=25)
            if resp.status_code == 200 and "product-card" in resp.text:
                return resp.text
            if resp.status_code == 429:
                wait = 12 * (attempt + 1) + random.uniform(1, 3)
                log.warning("HTTP 429 on %s; waiting %.1fs", url, wait)
                time.sleep(wait)
                continue
            if resp.status_code in (403, 500, 502, 503, 504):
                time.sleep(3 * (attempt + 1))
                continue
            return resp.text if resp.status_code == 200 else None
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
    return None


def _scrape_k04_category(cat_url, max_pages=2):
    results = []
    first_codes = set()
    with requests.Session() as session:
        session.headers.update(HEADERS)
        for page in range(1, max_pages + 1):
            url = cat_url if page == 1 else f"{cat_url}?sayfa={page}"
            html_text = _fetch_html(session, url)
            if not html_text:
                break
            batch = parse_category_cards(html_text)
            if not batch:
                break
            codes = {c[3] or c[1] for c in batch}
            if page == 1:
                first_codes = codes
            elif codes == first_codes:
                break
            results.extend(batch)
            time.sleep(random.uniform(0.9, 1.5))
    return results


def collect_k04_catalog(max_pages=2, workers=3):
    """Fetch K04 tech category pages from Pazarama and return {url: {name, image_url, barcode}}."""
    with requests.Session() as session:
        session.headers.update(HEADERS)
        resp = session.get(CATEGORY_SITEMAP, timeout=30)
        resp.raise_for_status()
    locs = re.findall(r"<loc>(https://www\.pazarama\.com/[^<]+)</loc>", resp.text)
    k04_urls = [u for u in locs if K04_RE.search(u.rstrip("/"))]
    log.info("Pazarama K04 sitemap: %d tech categories (max_pages=%d, workers=%d)",
             len(k04_urls), max_pages, workers)

    catalog = {}
    if CATALOG_CACHE.exists():
        try:
            catalog = json.loads(CATALOG_CACHE.read_text(encoding="utf-8"))
        except ValueError:
            catalog = {}

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_scrape_k04_category, u, max_pages): u for u in k04_urls}
        for fut in as_completed(futures):
            done += 1
            try:
                for name, url, img_url, code in fut.result():
                    catalog[url] = {
                        "name": name,
                        "image_url": img_url,
                        "barcode": clean.barcode(code),
                        "product_code": code,
                    }
            except Exception as exc:
                log.warning("Category %s failed: %s", futures[fut], exc)
            if done % 30 == 0 or done == len(k04_urls):
                log.info("Pazarama K04 progress: %d/%d categories, %d unique product URLs",
                         done, len(k04_urls), len(catalog))

    CATALOG_CACHE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CATALOG_CACHE.with_suffix(".json.part")
    tmp.write_text(json.dumps(catalog, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(CATALOG_CACHE)
    return catalog


def build_name_lookup(catalog):
    """Return {name: {url, image_url, barcode, product_code}} only for unambiguous names."""
    by_name = {}
    for url, info in (catalog or {}).items():
        name = " ".join((info.get("name") or "").split())
        if not name:
            continue
        prev = by_name.get(name)
        if prev is None:
            by_name[name] = {**info, "url": url}
        elif prev is not False and prev.get("url") != url:
            # Ambiguous: two different product pages share the exact same title
            by_name[name] = False
    return {k: v for k, v in by_name.items() if v}


def to_spec(row, date, meta=None):
    name = " ".join(row["product_name"].split())
    cat_num = (row.get("category_number") or "8").strip()
    item = (row.get("sub_category_number") or "0").strip()
    specs = name_parser.parse_name(name, device=item != common.TUIK08_ACCESSORIES)
    meta = meta or {}
    attrs = {"source": "name", "tuik_item": item}
    if meta.get("product_code"):
        attrs["product_code"] = meta["product_code"]
    return {
        **specs,
        "retailer": "Pazarama",
        "retailer_product_id": name_id(name),
        "category_number": cat_num,
        "sub_category_number": item,
        "barcode": meta.get("barcode", ""),
        "name": name,
        "category": common.TUIK08_CATEGORIES.get(item, "Diğer"),
        "capacity": "",
        "processor": "",
        "connectivity": "",
        "condition": "display" if "teşhir" in name.lower() else "new",
        "is_bundle": False,
        "url": meta.get("url", ""),
        "image_url": meta.get("image_url", ""),
        "attributes": attrs,
        "first_seen": date,
        "last_seen": date,
    }


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--datas", type=Path, default=common.INFLATION_DATAS,
                        help="the inflation study's Datas folder (default: %(default)s)")
    parser.add_argument("--enrich", action="store_true",
                        help="fetch Pazarama K04 category pages to populate url, image_url, and barcode")
    parser.add_argument("--max-pages", type=int, default=2,
                        help="pages per K04 category when --enrich is set (default: 2)")
    parser.add_argument("--workers", type=int, default=3,
                        help="concurrent category workers when --enrich is set (default: 3)")
    args = parser.parse_args()

    folder, files = daily_files(args.datas)
    if not files:
        log.error("no pazarama_YYYY-MM-DD.csv in %s; set --datas or INFLATION_DATAS", folder)
        sys.exit(1)

    catalog = {}
    if args.enrich:
        catalog = collect_k04_catalog(max_pages=args.max_pages, workers=args.workers)
    elif CATALOG_CACHE.exists():
        catalog = json.loads(CATALOG_CACHE.read_text(encoding="utf-8"))
    by_name = build_name_lookup(catalog)
    if by_name:
        log.info("Loaded %d unambiguous Pazarama catalog matches", len(by_name))

    products = {}
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
            for row in csv.DictReader(f):
                raw_name = row.get("product_name")
                if not raw_name or not raw_name.strip():
                    continue
                norm = " ".join(raw_name.split())
                bid = name_id(norm)
                spec = to_spec(row, date, by_name.get(norm))
                old = products.get(bid)
                if old:
                    spec["first_seen"] = old["first_seen"]
                products[bid] = spec

    log.info("%d daily files (%s .. %s), %d unique products", len(files), files[0][0], files[-1][0], len(products))

    # Copy latest raw CSV into data/tech/raw/
    latest_date, latest_src = files[-1]
    raw_dir = common.DATA_DIR / "tech" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_dst = raw_dir / latest_src.name
    raw_dst.write_bytes(latest_src.read_bytes())
    log.info("Copied latest raw file to %s", raw_dst)

    path, added, updated, kept = common.merge_and_save("Pazarama", list(products.values()))
    log.info("%s: %d new, %d updated, %d not in the daily files (kept)", path, added, updated, kept)


if __name__ == "__main__":
    main()
