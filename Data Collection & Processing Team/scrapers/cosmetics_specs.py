"""
Spec files for the cosmetics stores, from the inflation study's daily files only (no requests).

Stores: Gratis, Watsons, Rossmann, Eveshop, Dermomarket, Dermoeczanem, Kozmela, BeymenBeauty,
GoldenRose, Flormar, LOccitane, Pazarium and Avon, read from
<INFLATION_DATAS>/13_Personal_Care/Cosmetics/<Store>/<prefix>_YYYY-MM-DD.csv. Daily files
join to prices through the name. New Watsons and BeymenBeauty files include the SKU and
product and image URLs alongside the price and TÜİK codes.

Each store is saved to data/cosmetics/clean/<store>_specs.csv with the grocery columns
(grocery.GROCERY_FIELDS) and cleaned by clean_grocery.clean_row() (size, brand spelling,
not-a-product):

- retailer_product_id: the store's product id when the daily file has one; otherwise the name as
  a link-style slug ("Nivea Krem 100 ml" -> "nivea-krem-100-ml"). A name gives one id, so every
  name links.
- brand: the store's own brand at a one-brand store (Golden Rose, Flormar, L'Occitane, Avon);
  otherwise read from the start of the name (see brand_finder()). Best effort, as for Beymen and
  Xiaomi; Eveshop names often leave the brand out, so few Eveshop products have one.
- size, pack_count, amount, base_unit: from the name (clean_grocery.pack_size): "200 ml", "50 g".
- url: the daily file's link, when it has one (Flormar); else the product page's link where
  store_barcodes.py found one.
- barcode: from the store's product page, where store_barcodes.py fetched it (see page_barcodes());
  else empty: the daily files do not have it.
- tuik_code: the latest daily file's sub_category_number.
- first_seen / last_seen: the first and last daily file that listed the name.
- image_url: from daily files, product metadata or the independent store_images.py cache.

Run: python scrapers/cosmetics_specs.py            (all cosmetics stores)
     python scrapers/cosmetics_specs.py Gratis     (one store)
"""

import csv
import html
import json
import logging
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

import brands
import clean
import common
import grocery
import product_images


class Category:
    """A category of stores read from the daily files: where they are and where they go."""

    def __init__(self, name, stores, learn_from=None, not_brands=(), store_brand=None, known_brands=None,
                 brands_anywhere=()):
        self.name = name                       # data/<name>/
        # retailer: (folder under Datas, daily file prefix[, prefix of the copy in raw/]). A prefix
        # with "{date}" is the whole file name ("{date}_Ereyonprices" for 2026-12-04_Ereyonprices.csv).
        self.stores = stores
        self.learn_from = learn_from           # folders whose names teach the brand finder; None: the stores'
        self.not_brands = set(not_brands)      # folded first words that start names but are no brand
        self.store_brand = store_brand or {}   # retailer: its own brand, at stores that sell only that
        # A function giving a set of brands: when set, a brand is one of these at the start of the name,
        # and the brand finder is not used
        self.known_brands = known_brands
        self.brands_anywhere = brands_anywhere  # known brands also looked for after the name's first word
        self.clean_dir = common.DATA_DIR / name / "clean"
        self.raw_dir = common.DATA_DIR / name / "raw"


COSMETICS_FOLDER = "13_Personal_Care/Cosmetics"
COSMETICS = Category("cosmetics", {
    "Gratis": (f"{COSMETICS_FOLDER}/Gratis", "gratis"),
    "Watsons": (f"{COSMETICS_FOLDER}/Watsons", "watsons"),
    "Rossmann": (f"{COSMETICS_FOLDER}/Rossmann", "rossmann"),
    "Eveshop": (f"{COSMETICS_FOLDER}/Eveshop", "eveshop"),
    "Dermomarket": (f"{COSMETICS_FOLDER}/Dermomarket", "dermomarket"),
    "Dermoeczanem": (f"{COSMETICS_FOLDER}/Dermoeczanem", "dermoeczanem"),
    "Kozmela": (f"{COSMETICS_FOLDER}/Kozmela", "kozmela"),
    "BeymenBeauty": (f"{COSMETICS_FOLDER}/BeymenBeauty", "beymen_beauty"),
    "GoldenRose": (f"{COSMETICS_FOLDER}/GoldenRose", "goldenrose"),
    "Flormar": (f"{COSMETICS_FOLDER}/Flormar", "flormar"),
    "LOccitane": (f"{COSMETICS_FOLDER}/LOccitane", "LOccitane"),
    "Pazarium": (f"{COSMETICS_FOLDER}/Pazarium", "pazarium"),
    "Avon": (f"{COSMETICS_FOLDER}/Avon", "avon"),
}, learn_from=[COSMETICS_FOLDER],  # every cosmetics store in the study (15), not only these
   # Stores that sell only their own brand, whose names leave it out ("Dream Eyes Eyeliner - 416").
   store_brand={"GoldenRose": "Golden Rose", "Flormar": "Flormar", "LOccitane": "L'Occitane", "Avon": "Avon"})

MAX_BRAND_WORDS = 3
MIN_NEXT_WORDS = 4   # a brand start is followed by at least 4 different words
TOP_NEXT_SHARE = 0.9  # ... and no one of them follows it in 90% of its names
# Short words that begin brand names but are not brands themselves ("La Roche Posay", "The Ordinary").
NOT_A_BRAND = {"la", "le", "les", "the", "de", "dr", "dr.", "by", "mr", "miss", "my", "be", "so", "i", "a"}
DATED = re.compile(r"_\d{4}-\d{2}-\d{2}\.csv$")
BROKEN_PRICE_RE = re.compile(r',"\d+$')
# UTF-8 read as a one-byte code page: "Ã‡" (Ç), "Ä±" (ı), "Åž" (ş). TasciYapi's files of 2026-03 to
# 06 and Chakra's of 2026-10-07 have such names; the same product's later names are correct.
MOJIBAKE_RE = re.compile(r"[ÃÄÅÂ][\x80-\xbf\u0100-\u02ff\u1e00-\u1eff\u2000-\u20ff]")
# The code pages those files were read with; tried for each letter in this order.
MOJIBAKE_CODE_PAGES = ("cp1252", "latin-1", "iso8859_10", "iso8859_14", "cp1250", "cp1257")

log = logging.getLogger("cosmetics_specs")


def daily_files(folder, prefix, raw_prefix=None):
    """[(date, path)] of the store's daily files, oldest first."""
    template = prefix if "{date}" in prefix else prefix + "_{date}"
    pattern = re.compile("^" + re.escape(template).replace(re.escape("{date}"), r"(\d{4}-\d{2}-\d{2})") + r"\.csv$")
    return sorted((m.group(1), p) for p in (common.INFLATION_DATAS / folder).glob("*.csv")
                  if (m := pattern.match(p.name)))


def repair_mojibake(name):
    """The name with UTF-8 read as a one-byte code page undone: 'KÄ±lÄ±f' -> 'Kılıf' (TasciYapi's
    letters come from several code pages in one name: 'DÄąÅŸ' -> 'Dış'). A name without such
    letters, or one that does not turn back into UTF-8, is returned as it is."""
    if not MOJIBAKE_RE.search(name):
        return name
    raw = b""
    for letter in name:
        for code_page in MOJIBAKE_CODE_PAGES:
            try:
                raw += letter.encode(code_page)
                break
            except UnicodeEncodeError:
                pass
        else:
            return name
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return name


def daily_name(name):
    """A name as the daily file writes it, with HTML codes decoded (Watsons: 'Arm&amp;Hammer' ->
    'Arm&Hammer'). The price builder reads the daily file's names the same way, so they still join.

    Avon's files of 2026-10-01 to 10-03 put the lira part of the price inside the quoted name
    ('Saç Serumu 30ml,"219' with 99 as the price); that part is cut off. Broken letters are
    repaired (repair_mojibake()), so the product joins its correctly written name."""
    return grocery.daily_name(repair_mojibake(BROKEN_PRICE_RE.sub("", html.unescape(name or ""))))


def decathlon_price_rows(reader):
    """Keep the photo and URL of the lowest positive price, as in cosmetics_match."""
    by_name = defaultdict(list)
    for row in reader:
        by_name[daily_name(row.get("product_name"))].append(row)
    for group in by_name.values():
        if len(group) == 1:
            yield group[0]
            continue
        priced = []
        for row in group:
            try:
                price = Decimal(row.get("price") or "")
            except InvalidOperation:
                continue
            if price.is_finite() and price > 0:
                priced.append((price, row))
        if not priced:
            yield from group
            continue
        lowest = min(price for price, _ in priced)
        winners = [row for price, row in priced if price == lowest]
        if "image_url" not in group[-1] and group[-1] not in winners:
            # Legacy specs used the last URL. Keep that ID and flag the conflict
            # instead of transferring another variant's photo to an existing listing.
            yield from group
        else:
            yield from winners


def read_rows(path):
    """Read codes, links and photos by daily name, flagging conflicting identities or photos."""
    rows = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        daily = decathlon_price_rows(reader) if Path(path).name.lower().startswith("decathlon_") else reader
        for row in daily:
            if not row.get("product_name"):
                continue
            name = daily_name(row["product_name"])
            link = (row.get("product_url") or row.get("url") or row.get("Product URL") or row.get("link") or "").strip()
            pid = (row.get("product_id") or "").strip()
            image = product_images.image_url([row.get("image_url"), row.get("Image URL"), row.get("resim")], link)
            old = rows.get(name)
            # Card SKUs distinguish variants without replacing the historical name-based IDs.
            sku = (row.get("sku") or "").strip()
            identity = (pid or row.get("Product ID") or sku).strip()
            ambiguous = bool(old and (old["ambiguous"] or old["id"] != pid or old["url"] != link
                                      or old["photo_id"] != identity
                                      or (old["image_url"] and image and old["image_url"] != image)))
            if ambiguous and "sku" in row:
                link = ""
            if old and not image:
                image = old["image_url"]
            rows[name] = {"cat": (row.get("category_number") or "").strip(),
                          "tuik": row.get("sub_category_number") or "", "id": pid, "url": link,
                          "photo_id": identity, "image_url": "" if ambiguous else image, "ambiguous": ambiguous}
    return rows


def learning_names(category):
    """{store folder: names of its latest daily file} for every store in category.learn_from
    (a store folder, or a folder of store folders)."""
    folders = []
    for name in category.learn_from:
        top = common.INFLATION_DATAS / name
        has_files = any(DATED.search(p.name) for p in top.glob("*.csv"))
        folders += [top] if has_files else sorted(p for p in top.iterdir() if p.is_dir())
    names = {}
    for folder in folders:
        dated = sorted(p for p in folder.glob("*.csv") if DATED.search(p.name))
        if dated:
            names[folder.name] = read_rows(dated[-1])
    return names


def slug(name):
    """'Nivea Krem 100 ml' -> 'nivea-krem-100-ml' (Turkish letters folded)."""
    return re.sub(r"[^a-z0-9]+", "-", brands.fold(name)).strip("-")


# A store's own number or code at the end of a link: "...-yagi-400-ml-16605", "...-p2032",
# "...-urun606", "...-27diw015i26", "...-000000000001000585".
URL_ID_RE = re.compile(r"-(?:p-|p|urun)?\d+$|-[a-z0-9]*\d[a-z0-9]*$")
MAX_NAMES_PER_BARCODE = 10  # more names than this on one barcode: not a real barcode (page_barcodes)


def url_slugs(url, exact_only=False):
    """Slugs a product link may give its name: its last two path parts, as slugs, and (unless
    exact_only) the same without a trailing store id. '/kitap/heidi/677063.html' -> {'heidi', ...}."""
    path = re.sub(r"[?#].*$", "", html.unescape(url)).rstrip("/")
    parts = [p for p in path.split("/")[3:] if p][-2:]
    slugs = {slug(re.sub(r"\.html?$", "", p)) for p in parts}
    if not exact_only:
        slugs |= {URL_ID_RE.sub("", s) for s in slugs}
    return {s for s in slugs if s}


def name_keys(retailer, name):
    """Slugs a product page may give this name. Kozmela's names end with ' - <brand>', its pages not."""
    keys = {slug(name)}
    if retailer == "Kozmela" and " - " in name:
        keys.add(slug(name.rsplit(" - ", 1)[0]))
    return keys - {""}


def matched_pages(retailer, names, pages):
    """Yield only pages matching a single spec name, regardless of barcode presence."""
    names_per_key = defaultdict(set)
    for name in names:
        for key in name_keys(retailer, name):
            names_per_key[key].add(name)
    unique = {key: next(iter(found)) for key, found in names_per_key.items() if len(found) == 1}

    for url, page in sorted(pages.items()):
        if page.get("missing"):
            continue
        exact = url_slugs(url, exact_only=True) | {slug(page.get("name", "")), slug(page.get("h1", ""))}
        hits = {unique[k] for k in exact if k in unique}
        if not hits:
            hits = {unique[k] for k in url_slugs(url) if k in unique}
        if len(hits) == 1:
            yield hits.pop(), url, page


def page_data(category, retailer, names):
    """Resolve codes and images separately. Never choose between conflicting pages for a photo."""
    path = category.clean_dir / f"{retailer.lower()}_pages.json"
    if not path.exists():
        return {}, {}
    pages = json.loads(path.read_text(encoding="utf-8"))
    found = defaultdict(dict)
    images = {}
    for name, url, page in matched_pages(retailer, names, pages):
        if page.get("barcode"):
            found[name].setdefault(page["barcode"], url)
        if "#" not in url:
            img = product_images.image_url(page.get("image_url") or page.get("image"), url)
            images[name] = None if name in images else (url, img)
    result = {name: next(iter(codes.items())) for name, codes in found.items() if len(codes) == 1}
    # A barcode on many names is the store's own placeholder (Sanat Yapı puts one code on all 76
    # colours of a paint), not a product's barcode. Renamed products share one with 2-7 names.
    per_code = Counter(code for code, _ in result.values())
    codes = {name: hit for name, hit in result.items() if per_code[hit[0]] <= MAX_NAMES_PER_BARCODE}
    return codes, {n: pair for n, pair in images.items() if pair and pair[1]}


def page_barcodes(category, retailer, names):
    return page_data(category, retailer, names)[0]


def starts(name, n):
    """The first n words of a name, folded for comparing: 'Golden Rose Ruj' -> 'golden rose'."""
    words = name.split()
    return " ".join(brands.fold(w) for w in words[:n]) if len(words) >= n else ""


def brands_in(categories, min_products):
    """Brands with min_products or more products in the spec files of data/<category>/clean/."""
    counts = Counter()
    for category in categories:
        for path in (common.DATA_DIR / category / "clean").glob("*_specs.csv"):
            with open(path, newline="", encoding="utf-8-sig") as f:
                counts.update(row["brand"] for row in csv.DictReader(f) if row.get("brand"))
    return {b for b, n in counts.items() if n >= min_products}


def known_brand_finder(known, anywhere=()):
    """A function name -> the longest brand of known (one to three words) that starts the name,
    compared folded: 'Mudo Home Lismore Kase' -> 'Mudo Home' when 'Mudo Home' is known.
    Brands in anywhere are also found later in the name, the first one from the left
    ('1 Day Acuvue Moist' -> 'Acuvue')."""
    folded = {brands.fold(b) for b in known}
    folded_anywhere = {brands.fold(b) for b in anywhere}

    def find(name):
        words = name.split()
        for n in range(MAX_BRAND_WORDS, 0, -1):
            if len(words) > n and starts(name, n) in folded:
                return " ".join(words[:n])
        for i in range(1, len(words)):
            for n in range(MAX_BRAND_WORDS, 0, -1):
                if " ".join(brands.fold(w) for w in words[i:i + n]) in folded_anywhere and i + n <= len(words):
                    return " ".join(words[i:i + n])
        return ""

    return find


def brand_finder(names_per_store, not_brands=()):
    """A function name -> brand, learned from the names of all stores of the category.

    A brand is the shortest start of the name (one to three words) that
    - starts names at two or more stores,
    - is followed by at least MIN_NEXT_WORDS different words, none of them in most of its names
      (a brand has many products; "Golden" is almost always followed by "Rose", so the brand is
      "Golden Rose"), and
    - does not begin with an everyday word: one the names use more often in the middle than at
      the start ("Duş", "El", "Saç", "Leke"), a short word such as "La" or "The", or one of the
      category's not_brands (hardware: "Yapay", "Karabina", "Trifonlu Kelepçe").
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
        if not start.split():  # a first word with no letters once folded
            return False
        first = start.split()[0]
        if first in in_middle and in_middle[first] > at_start[first]:
            return False
        if start in NOT_A_BRAND or first in not_brands or len(stores_per_start[start]) < 2:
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


def named_brand(retailer, name, store_brand):
    """The brand the store itself gives: its own at a one-brand store (the category's store_brand), or the one
    Kozmela writes at the end of every name (' - <brand>': 'Nuxe Creme ... Bakım Seti - Nuxe' ->
    'Nuxe'). '' for the other stores."""
    if retailer in store_brand:
        return store_brand[retailer]
    if retailer == "Kozmela" and " - " in name:
        return name.rsplit(" - ", 1)[1].strip()
    return ""


def build(retailer, files, find_brand, store_brand, default_cat="0"):
    """The store's spec rows from its daily files."""
    first, last, info = {}, {}, {}
    for date, path in files:
        for name, row in read_rows(path).items():
            first.setdefault(name, date)
            last[name] = date
            previous = info.get(name)
            if (previous and not row["ambiguous"] and not row["url"] and previous["url"]
                    and (not row["photo_id"] or row["photo_id"] == previous["photo_id"])):
                # keep the last known link: newer daily files can drop the column (Flormar, December)
                row["url"] = previous["url"]
            if (previous and not row["ambiguous"] and not row["image_url"]
                    and previous["id"] == row["id"] and (not row["url"] or previous["url"] == row["url"])
                    and (not row["photo_id"] or row["photo_id"] == previous["photo_id"])):
                row["image_url"] = previous["image_url"]
                row["photo_id"] = previous["photo_id"]
            info[name] = row
    rows, ids = [], Counter()
    base_ids = {info[name]["id"] or slug(name) or "item" for name in first}
    for name in sorted(first):
        pid = info[name]["id"] or slug(name) or "item"
        ids[pid] += 1
        if ids[pid] > 1:          # two names with the same id ("Ruj 01" and "RUJ 01", or a renamed product)
            n = ids[pid]
            # the suffix must not be another name's id: Toyzz Shop's "... (Sarı-2)" is "...-sari-2"
            while f"{pid}-{n}" in base_ids or f"{pid}-{n}" in ids:
                n += 1
            ids[f"{pid}-{n}"] += 1
            pid = f"{pid}-{n}"
        prefixed_pid = clean.prefixed_product_id(
            pid, info[name].get("cat", ""), info[name]["tuik"], default_cat=default_cat
        )
        rows.append({
            "retailer": retailer, "retailer_product_id": prefixed_pid, "name": name,
            "brand": named_brand(retailer, name, store_brand) or find_brand(name), "tuik_code": info[name]["tuik"],
            "url": info[name]["url"],
            "image_url": info[name]["image_url"],
            "attributes": '{"source": "inflation study daily files"}',
            "first_seen": first[name], "last_seen": last[name],
        })
    return rows


def same_media_sku(retailer, latest, link, photo):
    """A reused name must not carry an earlier variant's links into a new daily export."""
    sku = latest.get("photo_id")
    if not sku or retailer not in ("Koctas", "Watsons", "BeymenBeauty"):
        return True
    if link:
        suffix = {"Koctas": "/p/", "Watsons": "/p/BP_", "BeymenBeauty": "_"}[retailer]
        path = link.split("?", 1)[0].rstrip("/")
        return path.endswith(suffix + sku) or (retailer == "Watsons" and path.endswith("/p/" + sku))
    # Some older rows have a product image but no product link.
    if retailer == "Koctas":
        return f"/productimages/{sku}/" in photo
    if retailer == "Watsons":
        return bool(re.search(r"prd-front-" + re.escape(sku) + r"[-_]", photo))
    return False


def save(category, retailer, rows, latest_rows):
    """Write data/<category>/clean/<retailer>_specs.csv (cleaned like the grocery files)."""
    category.clean_dir.mkdir(parents=True, exist_ok=True)
    path = category.clean_dir / f"{retailer.lower()}_specs.csv"
    default_cat = clean.CATEGORY_DEFAULTS.get(getattr(category, "name", ""), "0")
    from_pages, photos = page_data(category, retailer, [row["name"] for row in rows])
    # Preserve independent image/url/barcode runs when the daily specs are regenerated.
    saved, saved_urls, saved_barcodes = {}, {}, {}
    for pid, r in common.load_specs(path).items():
        if not same_media_sku(retailer, latest_rows.get(r["name"], {}), r.get("url", ""), r.get("image_url", "")):
            continue
        if r.get("image_url"):
            saved[pid] = (r["name"], r["image_url"])
            saved.setdefault(clean.base_product_id(pid), (r["name"], r["image_url"]))
        if r.get("url") and "#" not in r["url"]:
            saved_urls[pid] = (r["name"], r["url"])
            saved_urls.setdefault(clean.base_product_id(pid), (r["name"], r["url"]))
        if r.get("barcode"):
            saved_barcodes[pid] = (r["name"], r["barcode"])
            saved_barcodes.setdefault(clean.base_product_id(pid), (r["name"], r["barcode"]))
    for row in rows:
        if row["name"] in latest_rows:
            latest_item = latest_rows[row["name"]]
            row["tuik_code"] = latest_item["tuik"]
            base_id = clean.base_product_id(row["retailer_product_id"])
            row["retailer_product_id"] = clean.prefixed_product_id(
                base_id, latest_item.get("cat", ""), latest_item["tuik"], default_cat=default_cat
            )
        latest = latest_rows.get(row["name"], {})
        if (row["name"] in from_pages and not latest.get("ambiguous")
                and same_media_sku(retailer, latest, from_pages[row["name"]][1], "")):
            row["barcode"], link = from_pages[row["name"]]
            if "#" not in link:  # a row of a list page (selcukecza_barcodes.py) is no product link
                row["url"] = row.get("url") or link
        name, pid = row["name"], row["retailer_product_id"]
        base_id = clean.base_product_id(pid)
        if not row.get("barcode") and not latest.get("ambiguous"):
            if pid in saved_barcodes and saved_barcodes[pid][0] == name:
                row["barcode"] = saved_barcodes[pid][1]
            elif base_id in saved_barcodes and saved_barcodes[base_id][0] == name:
                row["barcode"] = saved_barcodes[base_id][1]
        if not row.get("image_url") and not latest.get("ambiguous"):
            if (name in photos and (not row.get("url") or row["url"] == photos[name][0])
                    and same_media_sku(retailer, latest, *photos[name])):
                row["url"], row["image_url"] = photos[name]
            elif (pid in saved and saved[pid][0] == name
                  and (not row.get("url") or saved_urls.get(pid) == (name, row["url"]))):
                row["image_url"] = saved[pid][1]
            elif (base_id in saved and saved[base_id][0] == name
                  and (not row.get("url") or saved_urls.get(base_id) == (name, row["url"]))):
                row["image_url"] = saved[base_id][1]
        if not row.get("url") and not latest.get("ambiguous"):
            if pid in saved_urls and saved_urls[pid][0] == name:
                row["url"] = saved_urls[pid][1]
            elif base_id in saved_urls and saved_urls[base_id][0] == name:
                row["url"] = saved_urls[base_id][1]
        for field in grocery.GROCERY_FIELDS:
            row.setdefault(field, "")
    return path, grocery.write_specs(path, rows)


def copy_latest_raw(category, retailer, date, path):
    """Copy the latest daily file to data/<category>/raw/, where the price builder reads it, as
    <prefix>_<date>.csv (the raw prefix where the store has one: a plain-letter name)."""
    category.raw_dir.mkdir(parents=True, exist_ok=True)
    store = category.stores[retailer]
    target = category.raw_dir / f"{store[2] if len(store) > 2 else store[1]}_{date}.csv"
    target.write_bytes(path.read_bytes())
    return target


def main(category, selected):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    files = {r: daily_files(*category.stores[r]) for r in category.stores}
    for retailer, found in files.items():
        if not found:
            log.error("%s: no daily files in %s", retailer, common.INFLATION_DATAS / category.stores[retailer][0])
            raise SystemExit(1)
    latest = {r: read_rows(found[-1][1]) for r, found in files.items()}
    if category.known_brands:
        find_brand = known_brand_finder(category.known_brands(), category.brands_anywhere)
    else:
        find_brand = brand_finder(learning_names(category) if category.learn_from else latest, category.not_brands)

    default_cat = clean.CATEGORY_DEFAULTS.get(category.name, "0")
    for retailer in selected:
        date, latest_path = files[retailer][-1]
        rows = build(retailer, files[retailer], find_brand, category.store_brand, default_cat=default_cat)
        path, cleaned = save(category, retailer, rows, latest[retailer])
        raw = copy_latest_raw(category, retailer, date, latest_path)
        log.info("%s: %d products from %d daily files (%s to %s) -> %s; %d with a brand, %d with a size, "
                 "%d with a barcode, %d excluded; latest daily file %s (%d names)", retailer, len(cleaned),
                 len(files[retailer]), files[retailer][0][0], date, path.name,
                 sum(1 for r in cleaned if r["brand"]), sum(1 for r in cleaned if r["size"]),
                 sum(1 for r in cleaned if r["barcode"]), sum(1 for r in cleaned if r["quality_status"] != "ok"),
                 raw.name, len(latest[retailer]))


def run(category, argv):
    """Command line: no store names = every store of the category."""
    chosen = argv or list(category.stores)
    unknown = [s for s in chosen if s not in category.stores]
    if unknown:
        raise SystemExit(f"Unknown store(s): {', '.join(unknown)}. Known: {', '.join(category.stores)}")
    main(category, chosen)


if __name__ == "__main__":
    run(COSMETICS, sys.argv[1:])
