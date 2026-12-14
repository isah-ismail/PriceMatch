"""Build compact 30-day daily price history per category directly from InflationResearchStudy/Datas.

Each output file contains only (listing_id, date, price) for products present in data/<category>/clean/*_specs.csv,
matching the exact filtering and join rules of price_match/build_price_sample.py.
Join on listing_id to get name, retailer, brand, barcode, url, and image_url from the spec or latest price files.

    python price_match/build_price_history.py
    python price_match/build_price_history.py --days 30 --format csv.gz
"""
import argparse
import csv
import gzip
import hashlib
import html
import logging
import re
import sys
from datetime import date, timedelta
from pathlib import Path

TEAM_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEAM_ROOT / "scrapers"))
import common
import cosmetics_specs
import store_barcodes

log = logging.getLogger("build_price_history")

TECH_STORES = [
    ("Beymen", "08_Communication/Beymen", "beymen", "UrunID", None),
    ("Pozitif", "08_Communication/PozitifTeknoloji", "pozitifTeknoloji", "product_id", "in_stock"),
    ("Samsung", "08_Communication/Samsung", "samsung", "id", None),
    ("Vatan", "08_Communication/VatanComputer", "vatan_computer", "product_url", None),
    ("Xiaomi", "08_Communication/Xiaomi", "xiaomi_urunler", "Commodity ID", None),
    ("Huawei", "08_Communication/Huawei", "huawei", "Product ID", None),
    ("DR", "08_Communication/DR", "dr", "Product ID", "In Stock"),
    ("Pazarama", "08_Communication/Pazarama", "pazarama", "__name_md5__", None),
    ("MediaMarkt", "08_Communication/MediaMarkt", "mediamarkt", "product_id", "in_stock"),
    ("Teknosa", "08_Communication/Teknosa", "teknosa", "product_id", "in_stock"),
]
LOCAL_TECH = {"mediamarkt", "teknosa"}

GROCERY_STORES = [
    ("A101", "01_Food/A101", "a101"),
    ("Basdas", "01_Food/Basdas", "basdas"),
    ("Cagri", "01_Food/Cagri", "cagri"),
    ("Gurmar", "01_Food/Gurmar", "gurmar_prices"),
    ("Hakmar", "01_Food/Hakmar", "hakmar"),
    ("HappyCenter", "01_Food/HappyCenter", "happycenter"),
    ("Macrocenter", "01_Food/Macrocenter", "macrocenter"),
    ("Marketzade", "01_Food/Marketzade", "marketzade"),
    ("Migros", "01_Food/Migros", "migros"),
    ("Mopas", "01_Food/Mopas", "mopas"),
    ("Sariyer", "01_Food/Sariyer", "sariyer"),
    ("Sehzade", "01_Food/sehzade", "sehzade"),
]

PET_STORES = [
    ("Petlebi", "09_Recreation/Petlebi", "petlebi"),
    ("Petzzshop", "09_Recreation/Petzzshop", "petzzshop"),
    ("Petchef", "09_Recreation/Petchef", "petchef"),
    ("TemizMama", "09_Recreation/TemizMama", "temizmama"),
    ("Getir", "09_Recreation/Getir", "getir"),
]

_PREFIXED_ID_RE = re.compile(r"^(\d+)-(.+)$")


def base_product_id(pid):
    text = str(pid or "")
    m = _PREFIXED_ID_RE.match(text)
    return m.group(2) if m else text


def vatan_id(url):
    path = (url or "").split("vatanbilgisayar.com", 1)[-1].strip("/")
    return path.removesuffix(".html")


def pet_name_id(name):
    return hashlib.md5(" ".join((name or "").split()).encode("utf-8")).hexdigest()[:10]


def parse_price(raw, allow_turkish=False):
    text = str(raw or "").strip()
    if not text:
        return None
    if allow_turkish:
        text = text.replace("₺", "").replace("TL", "").strip()
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
    try:
        val = float(text)
    except ValueError:
        return None
    return val if val > 0 else None


def fmt_price(val):
    return f"{val:.2f}".rstrip("0").rstrip(".") if val == int(val) else f"{val:.2f}".rstrip("0")


def list_dated_files(datas_dir, folder, prefix_template):
    d = datas_dir / folder
    if not d.exists():
        log.warning("Missing folder: %s", d)
        return []
    tmpl = prefix_template if "{date}" in prefix_template else prefix_template + "_{date}"
    pat = re.compile("^" + re.escape(tmpl).replace(re.escape("{date}"), r"(\d{4}-\d{2}-\d{2})") + r"\.csv$")
    return sorted((m.group(1), p) for p in d.glob("*.csv") if (m := pat.match(p.name)))


def daily_files(datas_dir, folder, prefix):
    """Use the local catalog for days without an inflation-study copy."""
    if prefix not in LOCAL_TECH or not folder.startswith("08_Communication/"):
        return list_dated_files(datas_dir, folder, prefix)
    files = dict(list_dated_files(TEAM_ROOT / "data/tech", "raw", prefix))
    if (datas_dir / folder).is_dir():
        files.update(list_dated_files(datas_dir, folder, prefix))
    return sorted(files.items())


def latest_global_date(datas_dir):
    latest = ""
    checks = [(f, p) for _, f, p, _, _ in TECH_STORES]
    checks += [(f, p) for _, f, p in GROCERY_STORES]
    checks += [(f, p) for _, f, p in PET_STORES]
    for cat in store_barcodes.CATEGORIES:
        for cfg in cat.stores.values():
            checks.append((cfg[0], cfg[1]))
    for folder, pfx in checks:
        files = daily_files(datas_dir, folder, pfx)
        if files and files[-1][0] > latest:
            latest = files[-1][0]
    return latest


def collect_tech(datas_dir, start_date, end_date):
    records = []
    specs_dir = TEAM_ROOT / "data/tech/clean"
    for retailer, folder, pfx, id_col, stock_col in TECH_STORES:
        spec_path = specs_dir / f"{retailer.lower()}_specs.csv"
        if not spec_path.exists():
            continue
        id_to_lid = {}
        with spec_path.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("condition") == "new" and r.get("is_bundle") == "False" and r.get("quality_status") == "ok":
                    id_to_lid[base_product_id(r["retailer_product_id"])] = r["listing_id"]
        files = [(dt, p) for dt, p in daily_files(datas_dir, folder, pfx) if start_date <= dt <= end_date]
        store_rows = 0
        for dt, path in files:
            day_best = {}
            with path.open(encoding="utf-8-sig", errors="replace", newline="") as f:
                reader = csv.DictReader(f)
                req_col = "product_name" if id_col == "__name_md5__" else id_col
                if not reader.fieldnames or req_col not in reader.fieldnames or "price" not in reader.fieldnames:
                    continue
                for r in reader:
                    if stock_col and r.get(stock_col) != "True":
                        continue
                    price = parse_price(r.get("price"))
                    if price is None:
                        continue
                    if id_col == "__name_md5__":
                        raw_id = pet_name_id(r.get("product_name"))
                    elif id_col == "product_url":
                        raw_id = vatan_id(r.get(id_col))
                    else:
                        raw_id = (r.get(id_col) or "").strip()
                    lid = id_to_lid.get(raw_id)
                    if not lid:
                        continue
                    if lid not in day_best or price < day_best[lid]:
                        day_best[lid] = price
            for lid, price in day_best.items():
                records.append((lid, dt, price))
            store_rows += len(day_best)
        log.info("tech/%s: %d files, %d history rows", retailer, len(files), store_rows)
    return records


def collect_grocery(datas_dir, start_date, end_date):
    records = []
    specs_dir = TEAM_ROOT / "data/grocery/clean"
    for retailer, folder, pfx in GROCERY_STORES:
        spec_path = specs_dir / f"{retailer.lower()}_specs.csv"
        if not spec_path.exists():
            continue
        # Only names belonging to exactly one retailer_product_id (same rule as build_price_sample.py)
        name_ids = {}
        name_ok = {}
        with spec_path.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                name = " ".join((r.get("name") or "").split())
                lid = r["listing_id"]
                if name_ids.setdefault(name, lid) != lid:
                    name_ids[name] = None
                if r.get("quality_status") == "ok":
                    name_ok[lid] = True
        name_to_lid = {n: lid for n, lid in name_ids.items() if lid and name_ok.get(lid)}
        files = [(dt, p) for dt, p in list_dated_files(datas_dir, folder, pfx) if start_date <= dt <= end_date]
        store_rows = 0
        for dt, path in files:
            day_best = {}
            with path.open(encoding="utf-8-sig", errors="replace", newline="") as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames or "product_name" not in reader.fieldnames or "price" not in reader.fieldnames:
                    continue
                for r in reader:
                    price = parse_price(r.get("price"))
                    if price is None:
                        continue
                    name = " ".join((r.get("product_name") or "").split())
                    lid = name_to_lid.get(name)
                    if not lid:
                        continue
                    if lid not in day_best or price < day_best[lid]:
                        day_best[lid] = price
            for lid, price in day_best.items():
                records.append((lid, dt, price))
            store_rows += len(day_best)
        log.info("grocery/%s: %d files, %d history rows", retailer, len(files), store_rows)
    return records


def collect_pet(datas_dir, start_date, end_date):
    records = []
    specs_dir = TEAM_ROOT / "data/pet/clean"
    for retailer, folder, pfx in PET_STORES:
        spec_path = specs_dir / f"{retailer.lower()}_specs.csv"
        if not spec_path.exists():
            continue
        id_to_lid = {}
        with spec_path.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("quality_status") == "ok":
                    id_to_lid[base_product_id(r["retailer_product_id"])] = r["listing_id"]
        files = [(dt, p) for dt, p in list_dated_files(datas_dir, folder, pfx) if start_date <= dt <= end_date]
        store_rows = 0
        for dt, path in files:
            day_first = {}
            with path.open(encoding="utf-8-sig", errors="replace", newline="") as f:
                reader = csv.DictReader(f)
                cols = reader.fieldnames or []
                if "price" not in cols:
                    continue
                has_pid = "product_id" in cols
                for r in reader:
                    price = parse_price(r.get("price"))
                    if price is None:
                        continue
                    raw_id = (r.get("product_id") or "").strip() if has_pid else pet_name_id(r.get("product_name"))
                    lid = id_to_lid.get(raw_id)
                    if not lid or lid in day_first:
                        continue
                    day_first[lid] = price
            for lid, price in day_first.items():
                records.append((lid, dt, price))
            store_rows += len(day_first)
        log.info("pet/%s: %d files, %d history rows", retailer, len(files), store_rows)
    return records


def collect_daily_category(category, datas_dir, start_date, end_date):
    records = []
    for retailer, cfg in category.stores.items():
        folder, pfx = cfg[0], cfg[1]
        spec_path = category.clean_dir / f"{retailer.lower()}_specs.csv"
        if not spec_path.exists():
            continue
        name_to_lid = {}
        with spec_path.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("quality_status") == "ok":
                    name_to_lid[r["name"]] = r["listing_id"]
        files = [(dt, p) for dt, p in list_dated_files(datas_dir, folder, pfx) if start_date <= dt <= end_date]
        store_rows = 0
        for dt, path in files:
            day_best = {}
            with path.open(encoding="utf-8-sig", errors="replace", newline="") as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames or "product_name" not in reader.fieldnames or "price" not in reader.fieldnames:
                    continue
                for r in reader:
                    price = parse_price(r.get("price"), allow_turkish=True)
                    if price is None:
                        continue
                    raw_name = r.get("product_name") or ""
                    name = " ".join(html.unescape(raw_name).split())
                    lid = name_to_lid.get(name)
                    if not lid:
                        repaired = cosmetics_specs.repair_mojibake(name)
                        lid = name_to_lid.get(repaired)
                    if not lid:
                        continue
                    if lid not in day_best or price < day_best[lid]:
                        day_best[lid] = price
            for lid, price in day_best.items():
                records.append((lid, dt, price))
            store_rows += len(day_best)
        log.info("%s/%s: %d files, %d history rows", category.name, retailer, len(files), store_rows)
    return records


def write_history(out_path, records, compress=True):
    records.sort(key=lambda x: (x[0], x[1]))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".part")
    if compress:
        with gzip.open(tmp, "wt", encoding="utf-8", newline="", compresslevel=6) as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["listing_id", "date", "price"])
            for lid, dt, price in records:
                w.writerow([lid, dt, fmt_price(price)])
    else:
        with tmp.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["listing_id", "date", "price"])
            for lid, dt, price in records:
                w.writerow([lid, dt, fmt_price(price)])
    tmp.replace(out_path)
    return out_path.stat().st_size


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--datas", type=Path, default=common.INFLATION_DATAS)
    parser.add_argument("--days", type=int, default=30, help="number of days ending at latest available date")
    parser.add_argument("--end-date", default="", help="override end date (YYYY-MM-DD)")
    parser.add_argument("--uncompressed", action="store_true", help="write plain .csv instead of .csv.gz")
    args = parser.parse_args()

    end_str = args.end_date or latest_global_date(args.datas)
    end_dt = date.fromisoformat(end_str)
    start_str = (end_dt - timedelta(days=args.days - 1)).isoformat()
    log.info("Building %d-day price history (%s .. %s) from %s", args.days, start_str, end_str, args.datas)

    compress = not args.uncompressed
    ext = "csv.gz" if compress else "csv"

    jobs = [
        ("tech", lambda: collect_tech(args.datas, start_str, end_str)),
        ("grocery", lambda: collect_grocery(args.datas, start_str, end_str)),
        ("pet", lambda: collect_pet(args.datas, start_str, end_str)),
    ]
    for cat in store_barcodes.CATEGORIES:
        jobs.append((cat.name, lambda c=cat: collect_daily_category(c, args.datas, start_str, end_str)))

    summary = []
    for cat_name, fn in jobs:
        recs = fn()
        out_path = TEAM_ROOT / "data" / cat_name / "prices" / f"price_history_30d.{ext}"
        size = write_history(out_path, recs, compress=compress)
        unique_lids = len({r[0] for r in recs})
        dates = sorted({r[1] for r in recs})
        summary.append((cat_name, out_path.name, len(recs), unique_lids, dates[0] if dates else "-", dates[-1] if dates else "-", size))
        log.info("SAVED %s: %d rows, %d listings, %.2f MB", out_path, len(recs), unique_lids, size / 1024 / 1024)

    print("\n=== 30-DAY PRICE HISTORY SUMMARY ===")
    tot_rows = tot_lids = tot_bytes = 0
    for cat_name, fname, n_rows, n_lids, d0, d1, sz in summary:
        tot_rows += n_rows; tot_lids += n_lids; tot_bytes += sz
        print(f"  {cat_name:12s} {fname:26s}: {n_rows:9,d} rows | {n_lids:7,d} listings | {d0}..{d1} | {sz/1024/1024:6.2f} MB")
    print(f"  {'TOTAL':12s} {'':26s}: {tot_rows:9,d} rows | {tot_lids:7,d} listings | {'':22s} | {tot_bytes/1024/1024:6.2f} MB")


if __name__ == "__main__":
    main()
