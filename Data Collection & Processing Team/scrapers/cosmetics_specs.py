"""
Spec files for eight cosmetics stores, from the inflation study's daily files only (no requests).

Stores: Gratis, Watsons, Rossmann, Eveshop, Dermomarket, Dermoeczanem, Kozmela and BeymenBeauty, read from
<INFLATION_DATAS>/13_Personal_Care/Cosmetics/<Store>/<prefix>_YYYY-MM-DD.csv. Like the grocery
files, these have only product_name, price and the two TÜİK codes: no id, link, brand or
barcode. So, as for the grocery stores, a price is joined to its product through the name.

Each store is saved to data/cosmetics/clean/<store>_specs.csv with the grocery columns
(grocery.GROCERY_FIELDS) and cleaned by clean_grocery.clean_row() (size, brand spelling,
not-a-product):

- retailer_product_id: the name as a link-style slug ("Nivea Krem 100 ml" -> "nivea-krem-100-ml"),
  since the daily files carry no id. A name gives one id, so every name links.
- brand: read from the start of the name (see brand_finder()). Best effort, as for Beymen and
  Xiaomi; Eveshop names often leave the brand out, so few Eveshop products have one.
- size, pack_count, amount, base_unit: from the name (clean_grocery.pack_size): "200 ml", "50 g".
- tuik_code: the latest daily file's sub_category_number.
- first_seen / last_seen: the first and last daily file that listed the name.
- barcode, category, url, image_url: empty; the daily files do not have them.

Run: python scrapers/cosmetics_specs.py            (all eight stores)
     python scrapers/cosmetics_specs.py Gratis     (one store)
"""

import csv
import html
import logging
import re
import sys
from collections import Counter, defaultdict

import brands
import common
import grocery

COSMETICS_DIR = common.DATA_DIR / "cosmetics"
CLEAN_DIR = COSMETICS_DIR / "clean"
RAW_DIR = COSMETICS_DIR / "raw"
COSMETICS_DATAS = common.INFLATION_DATAS / "13_Personal_Care" / "Cosmetics"

STORES = {  # retailer: (folder in the inflation study, daily file prefix)
    "Gratis": ("Gratis", "gratis"),
    "Watsons": ("Watsons", "watsons"),
    "Rossmann": ("Rossmann", "rossmann"),
    "Eveshop": ("Eveshop", "eveshop"),
    "Dermomarket": ("Dermomarket", "dermomarket"),
    "Dermoeczanem": ("Dermoeczanem", "dermoeczanem"),
    "Kozmela": ("Kozmela", "kozmela"),
    "BeymenBeauty": ("BeymenBeauty", "beymen_beauty"),
}
MAX_BRAND_WORDS = 3
MIN_NEXT_WORDS = 4   # a brand start is followed by at least 4 different words
TOP_NEXT_SHARE = 0.9  # ... and no one of them follows it in 90% of its names
# Short words that begin brand names but are not brands themselves ("La Roche Posay", "The Ordinary").
NOT_A_BRAND = {"la", "le", "les", "the", "de", "dr", "dr.", "by", "mr", "miss", "my", "be", "so", "i", "a"}

log = logging.getLogger("cosmetics_specs")


def daily_files(folder, prefix):
    """[(date, path)] of the store's daily files, oldest first."""
    pattern = re.compile(r"^" + re.escape(prefix) + r"_(\d{4}-\d{2}-\d{2})\.csv$")
    return sorted((m.group(1), p) for p in (COSMETICS_DATAS / folder).glob(f"{prefix}_*.csv")
                  if (m := pattern.match(p.name)))


def daily_name(name):
    """A name as the daily file writes it, with HTML codes decoded (Watsons: 'Arm&amp;Hammer' ->
    'Arm&Hammer'). The price builder reads the daily file's names the same way, so they still join."""
    return grocery.daily_name(html.unescape(name or ""))


def read_names(path):
    """{name: TÜİK item code} of one daily file."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        return {daily_name(row["product_name"]): row.get("sub_category_number") or ""
                for row in csv.DictReader(f) if row.get("product_name")}


def all_cosmetics_names():
    """{store folder: names of its latest daily file} for every store under Cosmetics/."""
    names = {}
    for folder in sorted(p for p in COSMETICS_DATAS.iterdir() if p.is_dir()):
        dated = sorted(p for p in folder.glob("*.csv") if re.search(r"_\d{4}-\d{2}-\d{2}\.csv$", p.name))
        if dated:
            names[folder.name] = read_names(dated[-1])
    return names


def slug(name):
    """'Nivea Krem 100 ml' -> 'nivea-krem-100-ml' (Turkish letters folded)."""
    return re.sub(r"[^a-z0-9]+", "-", brands.fold(name)).strip("-")


def starts(name, n):
    """The first n words of a name, folded for comparing: 'Golden Rose Ruj' -> 'golden rose'."""
    words = name.split()
    return " ".join(brands.fold(w) for w in words[:n]) if len(words) >= n else ""


def brand_finder(names_per_store):
    """A function name -> brand, learned from the names of all cosmetics stores.

    A brand is the shortest start of the name (one to three words) that
    - starts names at two or more stores,
    - is followed by at least MIN_NEXT_WORDS different words, none of them in most of its names
      (a brand has many products; "Golden" is almost always followed by "Rose", so the brand is
      "Golden Rose"), and
    - does not begin with an everyday word: one the names use more often in the middle than at
      the start ("Duş", "El", "Saç", "Leke") or a short word such as "La" or "The".
    No such start: no brand. Some stores (Eveshop) often leave the brand out of the name."""
    stores_per_start, next_words = defaultdict(set), defaultdict(Counter)
    at_start, in_middle = Counter(), Counter()
    for store, names in names_per_store.items():
        for name in names:
            words = [brands.fold(w) for w in name.split()]
            at_start[words[0]] += 1
            for w in words[1:]:
                in_middle[w] += 1
            for n in range(1, min(MAX_BRAND_WORDS, len(words) - 1) + 1):
                start = " ".join(words[:n])
                stores_per_start[start].add(store)
                next_words[start][words[n]] += 1

    def is_brand(start):
        first = start.split()[0]
        if first in in_middle and in_middle[first] > at_start[first]:
            return False
        if start in NOT_A_BRAND or len(stores_per_start[start]) < 2:
            return False
        following = next_words[start]
        return len(following) >= MIN_NEXT_WORDS and following.most_common(1)[0][1] < TOP_NEXT_SHARE * sum(following.values())

    def find(name):
        words = name.split()
        for n in range(1, min(MAX_BRAND_WORDS, len(words) - 1) + 1):
            if is_brand(starts(name, n)):
                return " ".join(words[:n])
        return ""

    return find


def named_brand(retailer, name):
    """The brand a store writes in the name itself: Kozmela ends every name with ' - <brand>'
    ('Nuxe Creme Hydratante ... Bakım Seti - Nuxe' -> 'Nuxe'). '' for the other stores."""
    if retailer == "Kozmela" and " - " in name:
        return name.rsplit(" - ", 1)[1].strip()
    return ""


def build(retailer, files, find_brand):
    """The store's spec rows from its daily files."""
    first, last, tuik = {}, {}, {}
    for date, path in files:
        for name, code in read_names(path).items():
            first.setdefault(name, date)
            last[name] = date
            tuik[name] = code
    rows, ids = [], Counter()
    for name in sorted(first):
        pid = slug(name) or "item"
        ids[pid] += 1
        if ids[pid] > 1:          # two names with the same slug ("Ruj 01" and "RUJ 01")
            pid = f"{pid}-{ids[pid]}"
        rows.append({
            "retailer": retailer, "retailer_product_id": pid, "name": name,
            "brand": named_brand(retailer, name) or find_brand(name), "tuik_code": tuik[name],
            "attributes": '{"source": "inflation study daily files"}',
            "first_seen": first[name], "last_seen": last[name],
        })
    return rows


def save(retailer, rows, latest_codes):
    """Write data/cosmetics/clean/<retailer>_specs.csv (cleaned like the grocery files)."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    path = CLEAN_DIR / f"{retailer.lower()}_specs.csv"
    for row in rows:
        row["tuik_code"] = latest_codes.get(row["name"], row["tuik_code"])
        for field in grocery.GROCERY_FIELDS:
            row.setdefault(field, "")
    return path, grocery.write_specs(path, rows)


def copy_latest_raw(retailer, date, path):
    """Copy the latest daily file to data/cosmetics/raw/, where the price builder reads it."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / f"{STORES[retailer][1]}_{date}.csv"
    target.write_bytes(path.read_bytes())
    return target


def main(selected):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    files = {r: daily_files(*STORES[r]) for r in STORES}
    for retailer, found in files.items():
        if not found:
            log.error("%s: no daily files in %s", retailer, COSMETICS_DATAS / STORES[retailer][0])
            raise SystemExit(1)
    latest = {r: read_names(found[-1][1]) for r, found in files.items()}
    # Brands are learned from the latest names of every cosmetics store in the study (15), not
    # only these eight, so a brand two stores share is found more often.
    find_brand = brand_finder(all_cosmetics_names())

    for retailer in selected:
        date, latest_path = files[retailer][-1]
        rows = build(retailer, files[retailer], find_brand)
        path, cleaned = save(retailer, rows, latest[retailer])
        raw = copy_latest_raw(retailer, date, latest_path)
        log.info("%s: %d products from %d daily files (%s to %s) -> %s; %d with a brand, %d with a size, "
                 "%d excluded; latest daily file %s (%d names)", retailer, len(cleaned), len(files[retailer]),
                 files[retailer][0][0], date, path.name, sum(1 for r in cleaned if r["brand"]),
                 sum(1 for r in cleaned if r["size"]), sum(1 for r in cleaned if r["quality_status"] != "ok"),
                 raw.name, len(latest[retailer]))


if __name__ == "__main__":
    chosen = sys.argv[1:] or list(STORES)
    unknown = [s for s in chosen if s not in STORES]
    if unknown:
        raise SystemExit(f"Unknown store(s): {', '.join(unknown)}. Known: {', '.join(STORES)}")
    main(chosen)
