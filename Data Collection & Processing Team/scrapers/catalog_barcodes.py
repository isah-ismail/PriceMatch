"""Fill missing barcodes from verified URL/image_url EAN-13 patterns and public Akinon catalog SKUs.

    python scrapers/catalog_barcodes.py --offline          # Tier 1: extract from existing url / image_url
    python scrapers/catalog_barcodes.py --catalogs         # Tier 2: fetch MadameCoco and Chakra JSON SKUs
    python scrapers/catalog_barcodes.py --offline --catalogs
"""
import argparse
import csv
import html
import json
import logging
import math
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin

import requests

import brands
import clean
import common
import cosmetics_specs as specs
import image_catalogs
import product_images as photos
import store_barcodes
import store_images

log = logging.getLogger("catalog_barcodes")
MAX_NAMES_PER_BARCODE = 10

# Verified store-specific filename / URL patterns where a 13-digit segment is a real EAN-13 / ISBN-13.
# Stores with hex hashes or Hybris media PKs (e.g. Vivense, Rossmann, Mopas) are intentionally excluded.
URL_PATTERNS = {
    ("cosmetics", "beymenbeauty"): [("image_url", re.compile(r"_IMG_\d+_(\d{13})\.(?:jpg|jpeg|png|webp)", re.I))],
    ("homegoods", "karaca"): [("image_url", re.compile(r"/(\d{13})(?:[-_]\d+)?\.(?:jpg|jpeg|png|webp)", re.I))],
    ("hobby", "zuhalmuzik"): [("image_url", re.compile(r"/images/product/(\d{13})(?:_\d+)?\.(?:jpg|jpeg|png|webp)", re.I))],
    ("homegoods", "chakra"): [("url", re.compile(r"-(\d{13})/?$"))],
    ("cosmetics", "flormar"): [("url", re.compile(r"-(\d{13})/?$"))],
    ("cosmetics", "gratis"): [("image_url", re.compile(r"/getImage/(\d{13})-"))],
    ("grocery", "marketzade"): [("image_url", re.compile(r"-(\d{13})\.(?:jpg|jpeg|png|webp)", re.I))],
    ("grocery", "happycenter"): [("image_url", re.compile(r"/Uploads/(\d{13})-"))],
    ("grocery", "macrocenter"): [("image_url", re.compile(r"/TUR(\d{13})_"))],
    ("tech", "pozitif"): [
        ("url", re.compile(r"-(\d{13})/?$")),
        ("image_url", re.compile(r"-(\d{13})(?:-\d+)?\.(?:jpg|jpeg|png|webp)", re.I)),
    ],
}

MADAMECOCO_CATEGORIES = (
    "ev-yasam", "dekorasyon", "sofra", "mutfak", "banyo",
    "yatak-odasi", "hali-kilim", "kozmetik", "yeni-urunler",
)
AKINON_STORES = {
    "MadameCoco": ("homegoods", "https://www.madamecoco.com", MADAMECOCO_CATEGORIES, {"format": "json"}, {}),
    "Chakra": (
        "homegoods", "https://www.chakra.com.tr", image_catalogs.CHAKRA_CATEGORIES, {},
        {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"},
    ),
}


def norm_name(name):
    return " ".join(html.unescape(name or "").split())


def extract_from_row(row, patterns):
    for col, rx in patterns:
        match = rx.search(row.get(col) or "")
        if match:
            code = clean.barcode(match.group(1))
            if code:
                return code
    return ""


def write_rows(path, fields, rows):
    tmp = path.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def apply_offline(data_dir=None, dry_run=False):
    """Tier 1: extract verified EAN-13s from existing url/image_url fields without network requests."""
    base = Path(data_dir) if data_dir else common.DATA_DIR
    totals = {}
    for (cat, store), patterns in URL_PATTERNS.items():
        path = base / cat / "clean" / f"{store}_specs.csv"
        if not path.exists():
            continue
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fields = list(reader.fieldnames)
            rows = list(reader)
        existing_counts = Counter(r["barcode"] for r in rows if r.get("barcode"))
        candidates = {}
        for idx, row in enumerate(rows):
            if (row.get("barcode") or "").strip():
                continue
            code = extract_from_row(row, patterns)
            if code:
                candidates[idx] = code
        combined = existing_counts + Counter(candidates.values())
        placeholders = {code for code, count in combined.items() if count > MAX_NAMES_PER_BARCODE}
        added = 0
        for idx, code in candidates.items():
            if code in placeholders:
                continue
            rows[idx]["barcode"] = code
            added += 1
        if added and not dry_run:
            write_rows(path, fields, rows)
        totals[f"{cat}/{store}"] = added
        log.info("Tier 1 %s/%s: +%d barcodes", cat, store, added)
    return totals


def fetch_akinon_skus(store):
    """Collect {url: (name, valid_ean13, image_url)} from an Akinon JSON catalog."""
    _, base_url, slugs, base_params, extra_headers = AKINON_STORES[store]
    records = {}
    with requests.Session() as session:
        session.headers.update({"User-Agent": common.USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"})
        session.headers.update(extra_headers)
        for slug in slugs:
            url = f"{base_url}/{slug}/"
            page, num_pages = 1, 1
            while page <= num_pages:
                time.sleep(0.5 if store == "MadameCoco" else 1.0)
                params = dict(base_params)
                if page > 1:
                    params["page"] = page
                try:
                    resp = image_catalogs._get_with_retry(session, url, params=params, store=store)
                    data = resp.json()
                except (requests.RequestException, ValueError) as exc:
                    log.warning("%s: %s page %d interrupted (%s)", store, slug, page, exc)
                    break
                pagination = data.get("pagination") or {}
                if pagination.get("current_page") and int(pagination["current_page"]) != page:
                    break
                num_pages = int(pagination.get("num_pages") or page)
                batch = data.get("products") or []
                if not batch:
                    break
                for item in batch:
                    href = item.get("absolute_url") or ""
                    if not href:
                        continue
                    link = urljoin(base_url, href)
                    name = norm_name(item.get("name"))
                    sku = clean.barcode(str(item.get("sku") or ""))
                    imgs = item.get("productimage_set") or []
                    img = photos.image_url([p.get("image") for p in imgs if isinstance(p, dict)], link)
                    if name and (sku or img):
                        records[link] = (name, sku, img)
                page += 1
            log.info("%s: %d catalog records after %s", store, len(records), slug)
    return records


def apply_akinon(store, records, data_dir=None, dry_run=False):
    """Apply unique name -> barcode matches from Akinon catalog records to clean specs."""
    cat = AKINON_STORES[store][0]
    base = Path(data_dir) if data_dir else common.DATA_DIR
    path = base / cat / "clean" / f"{store.lower()}_specs.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames)
        rows = list(reader)

    # Require every URL with the same product name to agree on one barcode (no guessing across variants).
    by_name_bc = {}
    by_name_meta = {}
    for link, (name, sku, img) in records.items():
        if sku:
            if by_name_bc.setdefault(name, sku) != sku:
                by_name_bc[name] = None
        if img:
            if by_name_meta.setdefault(name, (link, img)) != (link, img):
                by_name_meta[name] = None

    existing_counts = Counter(r["barcode"] for r in rows if r.get("barcode"))
    candidates = {}
    for idx, row in enumerate(rows):
        name = norm_name(row["name"])
        if not (row.get("barcode") or "").strip():
            code = by_name_bc.get(name)
            if code:
                candidates[idx] = code
    combined = existing_counts + Counter(candidates.values())
    placeholders = {code for code, count in combined.items() if count > MAX_NAMES_PER_BARCODE}

    added_bc = added_img = 0
    for idx, row in enumerate(rows):
        name = norm_name(row["name"])
        if idx in candidates and candidates[idx] not in placeholders:
            row["barcode"] = candidates[idx]
            added_bc += 1
        meta = by_name_meta.get(name)
        if meta and not (row.get("image_url") or "").strip() and row.get("quality_status") == "ok":
            row["url"] = row.get("url") or meta[0]
            row["image_url"] = meta[1]
            added_img += 1

    if (added_bc or added_img) and not dry_run:
        write_rows(path, fields, rows)
    log.info("Tier 2 %s: +%d barcodes, +%d images", store, added_bc, added_img)
    return added_bc, added_img


def fetch_ticimax_catalog(base_url, slugs, store, want_barcode=True):
    """Collect {url: (name, barcode, image_url)} from a Ticimax /api/product/GetProductList store."""
    api = f"{base_url}/api/product/GetProductList"
    records = {}
    with requests.Session() as session:
        session.headers.update({"User-Agent": common.USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"})
        for slug in slugs:
            path_part = slug if slug.startswith("/") else f"/{slug}"
            time.sleep(0.5)
            try:
                resp = image_catalogs._get_with_retry(session, f"{base_url}{path_part}", store=store)
                start = resp.text.index("{", resp.text.index("var productsModel"))
                model, _ = json.JSONDecoder().raw_decode(resp.text, start)
            except (requests.RequestException, ValueError, KeyError) as exc:
                log.warning("%s: category %s skipped (%s)", store, slug, exc)
                continue
            field = image_catalogs.ENGLISHHOME_PAGE_TYPE.get(model.get("pageType"))
            if not field:
                continue
            flt = dict(image_catalogs.ENGLISHHOME_BASE_FILTER, **{field: [model["targetId"]]})
            page, count = 1, 1
            while page <= count:
                time.sleep(0.5)
                paging = {"PageItemCount": 0, "PageNumber": page, "OrderBy": "uk.ID", "OrderDirection": "DESC"}
                params = {
                    "c": "trtry0000",
                    "FilterJson": json.dumps(flt, separators=(",", ":")),
                    "PagingJson": json.dumps(paging, separators=(",", ":")),
                    "CreateFilter": "false", "TransitionOrder": 0,
                    "PageType": model["pageType"], "PageId": model["targetId"],
                }
                try:
                    r = image_catalogs._get_with_retry(
                        session, api, params=params,
                        headers={"X-Requested-With": "XMLHttpRequest", "Referer": f"{base_url}/"},
                        store=store,
                    )
                    data = r.json()
                    if data.get("isError"):
                        raise ValueError(data.get("errorMessage") or "API error")
                except (requests.RequestException, ValueError) as exc:
                    log.warning("%s: %s page %d interrupted (%s)", store, slug, page, exc)
                    break
                total = int(data.get("totalProductCount") or 0)
                per_page = int(data.get("productCountPerPage") or 1)
                count = math.ceil(total / per_page) if total else page
                batch = data.get("products") or []
                if not batch:
                    break
                for item in batch:
                    href = item.get("url") or item.get("defaultUrl") or ""
                    if not href:
                        continue
                    link = urljoin(base_url, href)
                    raw_name = item.get("name") or ""
                    if store == "EnglishHome":
                        raw_name = re.sub(r"[\"']", "", raw_name)
                    name = norm_name(raw_name)
                    bc = clean.barcode(str(item.get("barcode") or "")) if want_barcode else ""
                    imgs = [item.get("imageThumbPath")] + [
                        p.get("imagePath") for p in (item.get("imageList") or []) if isinstance(p, dict)
                    ]
                    img = photos.image_url(imgs, link)
                    if name:
                        records[link] = (name, bc, img)
                page += 1
            log.info("%s: %d catalog records after %s", store, len(records), slug)
    return records


def apply_name_barcodes(cat, store, records, data_dir=None, dry_run=False):
    """Apply unambiguous name -> barcode matches from {url: (name, barcode, img)} to clean specs."""
    base = Path(data_dir) if data_dir else common.DATA_DIR
    path = base / cat / "clean" / f"{store.lower()}_specs.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames)
        rows = list(reader)

    by_name_bc = {}
    by_name_url = {}
    for link, (name, bc, _) in records.items():
        if bc:
            if by_name_bc.setdefault(name, bc) != bc:
                by_name_bc[name] = None
        if by_name_url.setdefault(name, link) != link:
            by_name_url[name] = None

    existing_counts = Counter(r["barcode"] for r in rows if r.get("barcode"))
    candidates = {}
    for idx, row in enumerate(rows):
        if (row.get("barcode") or "").strip():
            continue
        code = by_name_bc.get(norm_name(row["name"]))
        if code:
            candidates[idx] = code
    combined = existing_counts + Counter(candidates.values())
    placeholders = {code for code, count in combined.items() if count > MAX_NAMES_PER_BARCODE}

    added_bc = added_url = 0
    for idx, row in enumerate(rows):
        name = norm_name(row["name"])
        if idx in candidates and candidates[idx] not in placeholders:
            row["barcode"] = candidates[idx]
            added_bc += 1
        link = by_name_url.get(name)
        if link and not (row.get("url") or "").strip():
            row["url"] = link
            added_url += 1

    if (added_bc or added_url) and not dry_run:
        write_rows(path, fields, rows)
    log.info("Bulk %s/%s: +%d barcodes, +%d urls", cat, store, added_bc, added_url)
    return added_bc, added_url


def priced_missing_names(cat, store, data_dir=None):
    base = Path(data_dir) if data_dir else common.DATA_DIR
    price_files = sorted((base / cat / "prices").glob(f"{store.lower()}_prices_*.csv"))
    if not price_files:
        return set()
    with price_files[-1].open(encoding="utf-8-sig", newline="") as f:
        return {norm_name(r["name"]) for r in csv.DictReader(f) if not (r.get("barcode") or "").strip()}


def collect_englishhome_barcodes(data_dir=None, workers=4, delay=0.4, limit=0, dry_run=False):
    """Discover EnglishHome URLs via GetProductList, then fetch priced product pages for barkod."""
    base = Path(data_dir) if data_dir else common.DATA_DIR
    cat, store = "homegoods", "EnglishHome"
    spec_path = base / cat / "clean" / "englishhome_specs.csv"
    pages_path = base / cat / "clean" / "englishhome_pages.json"
    pages = json.loads(pages_path.read_text(encoding="utf-8")) if pages_path.exists() else {}

    priced_missing = priced_missing_names(cat, store, data_dir=base)
    # Build name -> url map from existing spec urls or Ticimax catalog API
    with spec_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames)
        rows = list(reader)

    name_to_url = {norm_name(r["name"]): r["url"] for r in rows if r.get("url")}
    if len(priced_missing & set(name_to_url)) < len(priced_missing) * 0.5:
        records = fetch_ticimax_catalog("https://www.englishhome.com", image_catalogs.ENGLISHHOME_CATEGORIES,
                                        "EnglishHome", want_barcode=False)
        by_name = {}
        for link, (name, _, _) in records.items():
            if by_name.setdefault(name, link) != link:
                by_name[name] = None
        for name, link in by_name.items():
            if link:
                name_to_url.setdefault(name, link)

    todo = sorted({name_to_url[n] for n in priced_missing if n in name_to_url and name_to_url[n] not in pages})
    if limit:
        todo = todo[:limit]
    log.info("EnglishHome: %d priced missing, %d matched URLs, %d to fetch (%d cached)",
             len(priced_missing), sum(1 for n in priced_missing if n in name_to_url), len(todo), len(pages))

    barkod_re = re.compile(r'"barkod"\s*:\s*"(\d{8,14})"', re.I)

    def fetch_one(url):
        time.sleep(delay)
        try:
            r = requests.get(url, headers={"User-Agent": common.USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"},
                             timeout=25)
            if r.status_code == 404:
                return url, {"barcode": "", "missing": True}
            if r.status_code in (403, 429):
                return url, {"_rate_limited": r.status_code}
            r.raise_for_status()
            codes = {clean.barcode(m) for m in barkod_re.findall(r.text)} - {""}
            if not codes:
                parsed = store_barcodes.parse_page(r.text, r.url)
                bc = parsed["barcode"]
            else:
                bc = next(iter(codes)) if len(codes) == 1 else ""
            return url, {"barcode": bc, "barcodes_on_page": len(codes)}
        except requests.RequestException:
            return url, None

    if todo and not dry_run:
        fetched = 0
        rate_hits = 0
        chunk_size = 100
        for start in range(0, len(todo), chunk_size):
            batch = todo[start:start + chunk_size]
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for url, info in pool.map(fetch_one, batch):
                    if info is None:
                        continue
                    if info.get("_rate_limited"):
                        rate_hits += 1
                        continue
                    pages[url] = info
                    fetched += 1
            tmp = pages_path.with_suffix(".json.part")
            tmp.write_text(json.dumps(pages, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            tmp.replace(pages_path)
            log.info("EnglishHome: fetched %d/%d pages (%d with barcode)",
                     fetched, len(todo), sum(1 for v in pages.values() if v.get("barcode")))
            if rate_hits >= 10:
                log.warning("EnglishHome: stopping early after %d rate-limit responses", rate_hits)
                break

    # Apply cached barcodes + urls back to englishhome_specs.csv
    existing_counts = Counter(r["barcode"] for r in rows if r.get("barcode"))
    candidates = {}
    for idx, row in enumerate(rows):
        if (row.get("barcode") or "").strip():
            continue
        link = name_to_url.get(norm_name(row["name"]))
        bc = (pages.get(link) or {}).get("barcode", "") if link else ""
        if bc:
            candidates[idx] = bc
    combined = existing_counts + Counter(candidates.values())
    placeholders = {code for code, count in combined.items() if count > MAX_NAMES_PER_BARCODE}
    added_bc = added_url = 0
    for idx, row in enumerate(rows):
        link = name_to_url.get(norm_name(row["name"]))
        if link and not (row.get("url") or "").strip():
            row["url"] = link
            added_url += 1
        if idx in candidates and candidates[idx] not in placeholders:
            row["barcode"] = candidates[idx]
            added_bc += 1
    if (added_bc or added_url) and not dry_run:
        write_rows(spec_path, fields, rows)
    log.info("EnglishHome applied: +%d barcodes, +%d urls", added_bc, added_url)
    return added_bc


def collect_eveshop_multi_barcodes(data_dir=None, delay=2.5, limit=0, dry_run=False):
    """Re-fetch Eveshop priced multi-barcode pages using Shopify's single variant 'barcode' field."""
    base = Path(data_dir) if data_dir else common.DATA_DIR
    cat, store = "cosmetics", "Eveshop"
    spec_path = base / cat / "clean" / "eveshop_specs.csv"
    pages_path = base / cat / "clean" / "eveshop_pages.json"
    fixed_path = base / cat / "clean" / "eveshop_shopify_barcodes.json"
    pages = json.loads(pages_path.read_text(encoding="utf-8"))
    fixed = json.loads(fixed_path.read_text(encoding="utf-8")) if fixed_path.exists() else {}

    with spec_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames)
        rows = list(reader)

    priced_missing = priced_missing_names(cat, store, data_dir=base)
    slug_to_name = {}
    for n in priced_missing:
        s = specs.slug(n)
        if s:
            if slug_to_name.setdefault(s, n) != n:
                slug_to_name[s] = None

    name_to_url = {}
    for url, p in pages.items():
        if not isinstance(p, dict) or p.get("barcodes_on_page", 0) <= 1:
            continue
        hs = specs.slug(p.get("h1") or "")
        matched = slug_to_name.get(hs)
        if not matched:
            hits = {slug_to_name.get(s) for s in specs.url_slugs(url)} - {None}
            if len(hits) == 1:
                matched = hits.pop()
        if matched:
            if name_to_url.setdefault(matched, url) != url:
                name_to_url[matched] = None

    todo = sorted({u for u in name_to_url.values() if u and u not in fixed})
    if limit:
        todo = todo[:limit]
    log.info("Eveshop: %d priced multi-bc matched URLs, %d to fetch (%d cached)",
             sum(1 for u in name_to_url.values() if u), len(todo), len(fixed))

    shopify_bc_re = re.compile(r'"barcode"\s*:\s*"(\d{8,14})"', re.I)
    if todo and not dry_run:
        consec_429 = 0
        with requests.Session() as session:
            session.headers.update({
                "User-Agent": common.USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "tr-TR,tr;q=0.9",
            })
            for i, url in enumerate(todo, 1):
                time.sleep(delay)
                try:
                    r = session.get(url, timeout=25)
                    if r.status_code == 429:
                        consec_429 += 1
                        wait = int((r.headers.get("Retry-After") or "0").strip() or 0)
                        wait = max(wait, min(15 * consec_429, 90))
                        log.warning("Eveshop: HTTP 429 at %d/%d (consec=%d), sleeping %ds", i, len(todo), consec_429, wait)
                        if consec_429 >= 5:
                            log.warning("Eveshop: stopping after %d consecutive 429s", consec_429)
                            break
                        time.sleep(wait)
                        r = session.get(url, timeout=25)
                        if r.status_code == 429:
                            continue
                    if r.status_code == 404:
                        fixed[url] = ""
                        consec_429 = 0
                        continue
                    r.raise_for_status()
                    consec_429 = 0
                    codes = {clean.barcode(m) for m in shopify_bc_re.findall(r.text)} - {""}
                    fixed[url] = next(iter(codes)) if len(codes) == 1 else ""
                except requests.RequestException as exc:
                    log.warning("Eveshop: %s (%s)", url, exc)
                    continue
                if i % 50 == 0:
                    tmp = fixed_path.with_suffix(".json.part")
                    tmp.write_text(json.dumps(fixed, ensure_ascii=False, sort_keys=True), encoding="utf-8")
                    tmp.replace(fixed_path)
                    log.info("Eveshop: %d/%d fetched (%d with barcode)",
                             i, len(todo), sum(1 for v in fixed.values() if v))
        tmp = fixed_path.with_suffix(".json.part")
        tmp.write_text(json.dumps(fixed, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        tmp.replace(fixed_path)

    # Apply recovered barcodes
    existing_counts = Counter(r["barcode"] for r in rows if r.get("barcode"))
    candidates = {}
    for idx, row in enumerate(rows):
        if (row.get("barcode") or "").strip():
            continue
        link = name_to_url.get(norm_name(row["name"]))
        bc = fixed.get(link, "") if link else ""
        if bc:
            candidates[idx] = bc
    combined = existing_counts + Counter(candidates.values())
    placeholders = {code for code, count in combined.items() if count > MAX_NAMES_PER_BARCODE}
    added_bc = added_url = 0
    for idx, row in enumerate(rows):
        link = name_to_url.get(norm_name(row["name"]))
        if idx in candidates and candidates[idx] not in placeholders:
            row["barcode"] = candidates[idx]
            added_bc += 1
            if link and not (row.get("url") or "").strip():
                row["url"] = link
                added_url += 1
    if (added_bc or added_url) and not dry_run:
        write_rows(spec_path, fields, rows)
    log.info("Eveshop applied: +%d barcodes, +%d urls", added_bc, added_url)
    return added_bc


def _dr_target_pids(base):
    """Select priced hobby/DR base IDs: all non-books + books overlapping other hobby stores."""
    def norm_txt(s):
        return re.sub(r"[^a-z0-9]+", " ", brands.fold(s or "")).strip()

    def toks(s):
        return {t for t in norm_txt(s).split() if len(t) >= 2}

    with (base / "hobby/clean/dr_specs.csv").open(encoding="utf-8-sig", newline="") as f:
        clean_rows = {r["listing_id"]: r for r in csv.DictReader(f)}
    price_files = sorted((base / "hobby/prices").glob("dr_prices_*.csv"))
    with price_files[-1].open(encoding="utf-8-sig", newline="") as f:
        priced = [r for r in csv.DictReader(f) if not (r.get("barcode") or "").strip()]

    other_exact = set()
    other_entries = []
    for pp in sorted((base / "hobby/prices").glob("*_prices_*.csv")):
        if pp.name.startswith("dr_prices_"):
            continue
        with pp.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                n = norm_txt(r.get("name"))
                if n:
                    other_exact.add(n)
                    t = toks(n)
                    if t:
                        other_entries.append((n, t))
    inv = {}
    for idx, (_, t) in enumerate(other_entries):
        for tok in t:
            inv.setdefault(tok, []).append(idx)
    stop = {tok for tok, lst in inv.items() if len(lst) > 400}

    targets = set()
    book_matches = non_books = 0
    for r in priced:
        lid = r["listing_id"]
        pid = clean.base_product_id(r["retailer_product_id"])
        tuik = (clean_rows.get(lid) or {}).get("tuik_code", "")
        if not tuik.startswith("0971"):
            targets.add(pid)
            non_books += 1
            continue
        n = norm_txt(r["name"])
        if n in other_exact:
            targets.add(pid)
            book_matches += 1
            continue
        dt = toks(n)
        if not dt:
            continue
        cand_counts = Counter()
        for t in dt - stop:
            for idx in inv.get(t, ()):
                cand_counts[idx] += 1
        for idx, shared in cand_counts.most_common(10):
            _, ot = other_entries[idx]
            min_len = min(len(dt), len(ot))
            if (min_len >= 2 and shared >= min_len and shared / max(len(dt), len(ot)) >= 0.5) or (
                shared >= 3 and shared / len(dt | ot) >= 0.55
            ):
                targets.add(pid)
                book_matches += 1
                break
    log.info("DR hobby targets: %d total (%d non-books + %d overlapping books out of %d priced missing)",
             len(targets), non_books, book_matches, len(priced))
    return targets


def _dr_sitemap_urls(target_pids, cache_path):
    """Map {base_pid: url} for target_pids from DR's products.xml sitemap (cached to disk)."""
    cached = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    missing = target_pids - set(cached)
    if not missing:
        return cached
    urunno_re = re.compile(r"/urunno=(\d+)/?$")
    loc_re = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.S | re.I)
    with requests.Session() as session:
        session.headers.update({"User-Agent": common.USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"})
        root_resp = image_catalogs._get_with_retry(
            session, "https://www.dr.com.tr/sitemaps/products.xml", store="DR"
        )
        children = [html.unescape(u.strip()) for u in loc_re.findall(root_resp.text)]
        children.append("https://www.dr.com.tr/sitemaps/stockoutproduct.xml")
        for i, child_url in enumerate(dict.fromkeys(children), 1):
            try:
                r = image_catalogs._get_with_retry(session, child_url, store="DR", timeout=45)
                text = store_images.unpack(r.content)
            except requests.RequestException as exc:
                log.warning("DR sitemap %s skipped (%s)", child_url, exc)
                continue
            for raw_u in loc_re.findall(text):
                u = html.unescape(raw_u.strip())
                m = urunno_re.search(u)
                if m and m.group(1) in target_pids:
                    cached[m.group(1)] = u
            if i % 15 == 0 or i == len(children):
                log.info("DR sitemap %d/%d: matched %d/%d target URLs", i, len(children), len(cached), len(target_pids))
            if len(target_pids - set(cached)) == 0:
                break
    tmp = cache_path.with_suffix(".json.part")
    tmp.write_text(json.dumps(cached, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(cache_path)
    return cached


def collect_dr_hobby_barcodes(data_dir=None, workers=4, delay=0.3, limit=0, dry_run=False):
    """Collect barcodes for priced hobby/DR targets (tech/DR overlap + non-books + overlapping books)."""
    base = Path(data_dir) if data_dir else common.DATA_DIR
    spec_path = base / "hobby/clean/dr_specs.csv"
    tech_spec_path = base / "tech/clean/dr_specs.csv"
    urls_path = base / "hobby/clean/dr_urls.json"
    pages_path = base / "hobby/clean/dr_pages.json"

    with spec_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames)
        rows = list(reader)

    # 1. Free offline copy from tech/DR where base_product_id matches
    tech_bc = {}
    if tech_spec_path.exists():
        with tech_spec_path.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                bc = clean.barcode(r.get("barcode") or "")
                if bc:
                    tech_bc[clean.base_product_id(r["retailer_product_id"])] = (bc, r.get("url") or "")
    copied_tech = 0
    for r in rows:
        if not (r.get("barcode") or "").strip():
            pid = clean.base_product_id(r["retailer_product_id"])
            if pid in tech_bc:
                r["barcode"] = tech_bc[pid][0]
                if not r.get("url") and tech_bc[pid][1]:
                    r["url"] = tech_bc[pid][1]
                copied_tech += 1
    if copied_tech and not dry_run:
        write_rows(spec_path, fields, rows)
    log.info("DR hobby: copied +%d barcodes offline from tech/DR", copied_tech)

    # 2. Compute target base IDs (excluding rows already given a barcode from tech/DR)
    have_bc = {clean.base_product_id(r["retailer_product_id"]) for r in rows if (r.get("barcode") or "").strip()}
    target_pids = _dr_target_pids(base) - have_bc

    # 3. Map target base IDs to exact product URLs via DR sitemap
    pid_to_url = _dr_sitemap_urls(target_pids, urls_path)
    pages = json.loads(pages_path.read_text(encoding="utf-8")) if pages_path.exists() else {}
    todo = [(pid, pid_to_url[pid]) for pid in sorted(target_pids) if pid in pid_to_url and pid not in pages]
    if limit:
        todo = todo[:limit]
    log.info("DR hobby: %d target URLs found, %d to fetch (%d cached)",
             sum(1 for pid in target_pids if pid in pid_to_url), len(todo), len(pages))

    def fetch_one(item):
        pid, url = item
        time.sleep(delay)
        try:
            r = requests.get(
                url,
                headers={"User-Agent": common.USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"},
                timeout=25,
            )
            if r.status_code == 404:
                return pid, {"url": url, "barcode": "", "missing": True}
            if r.status_code in (403, 429):
                return pid, {"_rate_limited": r.status_code}
            r.raise_for_status()
            parsed = store_barcodes.parse_page(r.text, r.url)
            return pid, {
                "url": r.url or url,
                "barcode": parsed["barcode"],
                "barcodes_on_page": parsed["barcodes_on_page"],
            }
        except requests.RequestException:
            return pid, None

    if todo and not dry_run:
        fetched = 0
        rate_hits = 0
        chunk_size = 100
        for start in range(0, len(todo), chunk_size):
            batch = todo[start:start + chunk_size]
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for pid, info in pool.map(fetch_one, batch):
                    if info is None:
                        continue
                    if info.get("_rate_limited"):
                        rate_hits += 1
                        continue
                    pages[pid] = info
                    fetched += 1
            tmp = pages_path.with_suffix(".json.part")
            tmp.write_text(json.dumps(pages, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            tmp.replace(pages_path)
            log.info("DR hobby: fetched %d/%d pages (%d with barcode)",
                     fetched, len(todo), sum(1 for v in pages.values() if v.get("barcode")))
            if rate_hits >= 10:
                log.warning("DR hobby: stopping early after %d rate-limit responses", rate_hits)
                break

    # 4. Apply cached barcodes + urls back to hobby/clean/dr_specs.csv
    existing_counts = Counter(r["barcode"] for r in rows if r.get("barcode"))
    candidates = {}
    for idx, row in enumerate(rows):
        if (row.get("barcode") or "").strip():
            continue
        pid = clean.base_product_id(row["retailer_product_id"])
        bc = clean.barcode((pages.get(pid) or {}).get("barcode") or "")
        if bc:
            candidates[idx] = bc
    combined = existing_counts + Counter(candidates.values())
    placeholders = {code for code, count in combined.items() if count > MAX_NAMES_PER_BARCODE}
    added_bc = added_url = 0
    for idx, row in enumerate(rows):
        pid = clean.base_product_id(row["retailer_product_id"])
        url = (pages.get(pid) or {}).get("url") or pid_to_url.get(pid, "")
        if url and not (row.get("url") or "").strip():
            row["url"] = url
            added_url += 1
        if idx in candidates and candidates[idx] not in placeholders:
            row["barcode"] = candidates[idx]
            added_bc += 1
    if (added_bc or added_url) and not dry_run:
        write_rows(spec_path, fields, rows)
    log.info("DR hobby applied: +%d page barcodes (+%d from tech/DR), +%d urls", added_bc, copied_tech, added_url)
    return added_bc + copied_tech


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="extract Tier 1 barcodes from saved URLs/image_urls")
    parser.add_argument("--catalogs", action="store_true", help="fetch Tier 2 Akinon JSON SKUs (MadameCoco, Chakra)")
    parser.add_argument("--afeks", action="store_true", help="fetch Tier 3 Afeks bulk barcodes via Ticimax API")
    parser.add_argument("--englishhome", action="store_true", help="fetch Tier 3 EnglishHome priced product-page barcodes")
    parser.add_argument("--eveshop", action="store_true", help="re-fetch Tier 3 Eveshop priced multi-barcode pages")
    parser.add_argument("--dr-hobby", action="store_true", help="fetch Tier 3 targeted priced hobby/DR barcodes")
    parser.add_argument("--stores", nargs="*", choices=list(AKINON_STORES), default=list(AKINON_STORES))
    parser.add_argument("--workers", type=int, default=4, help="concurrent workers for EnglishHome/DR page fetches")
    parser.add_argument("--limit", type=int, default=0, help="optional page limit for page-fetch modes")
    parser.add_argument("--dry-run", action="store_true", help="report matches without writing")
    args = parser.parse_args()
    if not any((args.offline, args.catalogs, args.afeks, args.englishhome, args.eveshop, args.dr_hobby)):
        parser.error("choose at least one mode: --offline, --catalogs, --afeks, --englishhome, --eveshop, --dr-hobby")
    if args.offline:
        apply_offline(dry_run=args.dry_run)
    if args.catalogs:
        for store in args.stores:
            records = fetch_akinon_skus(store)
            apply_akinon(store, records, dry_run=args.dry_run)
    if args.afeks:
        records = fetch_ticimax_catalog("https://www.afeksyapimarket.com", image_catalogs.AFEKS_CATEGORIES,
                                        "Afeks", want_barcode=True)
        apply_name_barcodes("construction", "Afeks", records, dry_run=args.dry_run)
    if args.englishhome:
        collect_englishhome_barcodes(workers=args.workers, limit=args.limit, dry_run=args.dry_run)
    if args.eveshop:
        collect_eveshop_multi_barcodes(limit=args.limit, dry_run=args.dry_run)
    if args.dr_hobby:
        collect_dr_hobby_barcodes(workers=args.workers, limit=args.limit, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
