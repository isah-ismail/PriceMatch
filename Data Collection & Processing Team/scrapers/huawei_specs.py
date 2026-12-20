"""
Huawei Türkiye (consumer.huawei.com/tr) product specs.

Built on the inflation study's Huawei scraper (Codes/08_Communication/Huawei/huawei_scraper.py):
the same catalogue API and listing pages. That scraper keeps a product's name, category
and link and drops the rest of the catalogue entry (colours, selling points, spec page
link). This one keeps all of it and also reads each product's public spec page once.

Sources, all kept raw in `attributes` so nothing is thrown away and the columns can be
rebuilt from the file without new requests:

1. The inflation study's daily files (no requests): every huawei_YYYY-MM-DD.csv from
   2026-09-28 on (not huawei_repair_): which products are sold (the daily file only has
   priced ones), the TÜİK item, the store's category, the link, first_seen / last_seen.
   No price request is needed here.
2. The catalogue API (1 request): for each product id its colours, selling points and
   the links to its page and its spec page.
3. The listing pages (6 requests): the names the site shows (marketingName).
4. Each product's spec page (one request per product, only for products not read
   before; its product page when it has no spec page). schema.org Product -> image and
   description; the spec table, kept whole as {section: {label: value}} ->
   model_code (the device model, "SCA-LX9"), screen_size_in, processor, RAM + storage,
   connectivity.

Huawei's price is per product, not per variant: the "Başlangıç" (from) price, the
lowest across colours and memory sizes. So when a product comes in several colours or
memory sizes, color / storage_gb / ram_gb stay empty (the price belongs to none of them
in particular) and every option is kept in attributes ("colors", "memory_options").

Join key: retailer_product_id == `Product ID` in the daily CSV.

    python scrapers/huawei_specs.py              # ~90 requests the first time, ~10 after
    python scrapers/huawei_specs.py --offline    # no requests: rebuild the columns from the file
    python scrapers/huawei_specs.py --refresh    # read every spec page again

Output: data/tech/clean/huawei_specs.csv (cleaned by clean_tech.py on save)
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

import requests
from bs4 import BeautifulSoup

import common
import name_parser

BASE = "https://consumer.huawei.com"
CATALOG_API = f"{BASE}/.rest/service/ecommerce/v1/products/tr"
LISTING_PAGES = {  # the study's
    "Telefon": f"{BASE}/tr/phones/",
    "PC": f"{BASE}/tr/laptops/",
    "Tablet": f"{BASE}/tr/tablets/",
    "Akıllı Saat": f"{BASE}/tr/wearables/",
    "Ses": f"{BASE}/tr/audio/",
    "Router": f"{BASE}/tr/routers/",
}
PAGE_DELAY = 1.0

DAILY_RE = re.compile(r"^huawei_(\d{4}-\d{2}-\d{2})\.csv$")  # not huawei_repair_
DOUBLE_BRAND_RE = re.compile(r"^HUAWEI\s+huawei\s+", re.IGNORECASE)  # "HUAWEI huawei watch gt4 kayis"
# The name may hold an escaped quote: "HUAWEI MatePad 11.5\\"S" (the inch sign)
PRODUCT_RE = re.compile(r'"marketingName":"((?:[^"\\]|\\.)+)"[^{}]*?"ecProductId":"(\d+)"')
LD_JSON_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
# "12 GB RAM + 512 GB ROM", "16 GB + 1 TB"
MEMORY_RE = re.compile(r"(\d+)\s*GB(?:\s*RAM)?\s*\+\s*(\d+)\s*(GB|TB)", re.IGNORECASE)
RAM_ROM_RE = re.compile(r"RAM\s*:?\s*(.+?)\s*ROM\s*:?\s*(.+)", re.IGNORECASE)  # "RAM: 12 GB ROM: 256 GB / 512 GB"
SIZE_RE = re.compile(r"(\d+)\s*(GB|TB)\b", re.IGNORECASE)
MODEL_LABEL_RE = re.compile(r"model", re.IGNORECASE)          # "Tek SIM modeli", "Çift SIM'li Model"
MODEL_CODE_RE = re.compile(r"\b[A-Z]{2,5}-[A-Z]{1,3}\d{1,3}\b")  # "SCA-LX9", "HBN-LX9", "LMU-LX9"

# Products that are no longer listed only have a name made from their link ("HUAWEI nova13 pro",
# "HUAWEI matepad pro 13 2"). These are the words written the way Huawei writes them.
LINK_WORDS = {
    "nova": "nova", "matepad": "MatePad", "mateview": "MateView", "freebuds": "FreeBuds", "watch": "WATCH",
    "gt": "GT", "se": "SE", "fit": "FIT", "wifi": "WiFi", "pu": "PU", "sc": "SC", "mp": "MP", "ws318n": "WS318n",
    "ax3s": "AX3S", "cd23": "CD23", "cd54": "CD54", "d2": "D2", "easyfit": "EasyFit", "superpower": "SuperPower",
    "papermatte": "PaperMatte", "kilif": "Kılıf", "kayis": "Kayış", "sarj": "Şarj", "akilli": "Akıllı",
    "with": "with", "compatible": "Compatible", "100w": "100W", "66w": "66W", "46mm": "46mm", "1m": "1m",
    "3rd": "3rd", "2nd": "2nd", "s": "S",
}
COLOR_TYPOS = {"Balck": "Black"}

log = logging.getLogger("huawei_specs")


def product_name(name, page_name=""):
    """The name as Huawei writes it. 'HUAWEI MatePad 11.5\\' (cut at the inch sign by an older run)
    takes the page's name; a name made from the link is spelled out: 'HUAWEI nova13 pro' ->
    'HUAWEI nova 13 Pro', 'HUAWEI matepad pro 13 2' -> 'HUAWEI MatePad Pro 13.2'."""
    name = DOUBLE_BRAND_RE.sub("HUAWEI ", norm(name or page_name))
    if name.endswith("\\"):
        name = norm(page_name) or name.rstrip("\\") + '"'
    name = re.sub(r'\\(?=")', "", name)
    words = re.sub(r"^HUAWEI\s+", "", name)
    if words != words.lower():
        return name                                                  # already a real name
    words = re.sub(r"\b(11 5|12 2|13 2)\b", lambda m: m[0].replace(" ", "."), words)      # screen sizes
    words = re.sub(r"\bm ?pen(cil)?\b", lambda m: "M-Pencil" if m[1] else "M-Pen", words)
    words = re.sub(r"\b(nova|band|gt|fit|pura)(\d+)\b", r"\1 \2", words)
    return "HUAWEI " + " ".join(LINK_WORDS.get(w, w if "-" in w else w[:1].upper() + w[1:]) for w in words.split())


# ── 1. the inflation study's daily files ────────────────────────────────────

def daily_history(datas):
    """Product ID -> {first_seen, last_seen, row (latest)}, from every daily file that has ids."""
    folder = datas / "08_Communication" / "Huawei"
    files = sorted((m.group(1), path) for path in folder.glob("huawei_*.csv") if (m := DAILY_RE.match(path.name)))
    history, used = {}, []
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if "Product ID" not in (reader.fieldnames or []):
                continue  # before 2026-09-28: no ids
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
        log.warning("no huawei_YYYY-MM-DD.csv with Product ID in %s; set --datas or INFLATION_DATAS", folder)
    return history


# ── 2, 3. catalogue and listing pages ───────────────────────────────────────

def page_link(path):
    """'/content/huawei-cbg-site/tr/phones/x/specs.html' -> 'https://consumer.huawei.com/tr/phones/x/specs/'."""
    return BASE + path.replace("/content/huawei-cbg-site", "").replace(".html", "/") if path else ""


def listed_names(session):
    """Product id -> (name, category) for everything the listing pages show."""
    names = {}
    for category, url in LISTING_PAGES.items():
        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()
        except requests.RequestException as e:
            log.warning("[%s] listing page skipped: %s", category, e)
            continue
        for name, pid in PRODUCT_RE.findall(html.unescape(response.text)):
            names.setdefault(pid, (name.replace('\\"', '"').strip(), category))
        time.sleep(PAGE_DELAY)
    return names


# ── 4. spec pages ───────────────────────────────────────────────────────────

def norm(text):
    return " ".join((text or "").split())


def ld_product(text):
    for block in LD_JSON_RE.findall(text):
        try:
            data = json.loads(block, strict=False)
        except json.JSONDecodeError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") == "Product":
                return item
    return {}


def spec_table(soup):
    """{section: {label: value}} from the spec page's accordion. An entry without its own
    label takes the section's name ("İşlemci": {"İşlemci": "Kirin 9030S, Sekiz Çekirdek"}).
    Footnotes ("*...") are left out; a label listed twice gets its values joined with ' / '."""
    table = {}
    for item in soup.select("li.large-accordion__item"):
        title = item.select_one(".large-accordion__title")
        section = norm(title.get_text(" ", strip=True)) if title else ""
        entries = table.setdefault(section, {})
        for inner in item.select(".large-accordion__inner"):
            label = inner.select_one(".large-accordion-subtitle")
            key = norm(label.get_text(" ", strip=True)) if label else section
            values = [norm(p.get_text(" ", strip=True)) for p in inner.find_all("p")
                      if "large-accordion-subtext" not in (p.get("class") or [])]
            value = " / ".join(v for v in values if v and not v.startswith("*"))
            if value:
                entries[key] = f"{entries[key]} / {value}" if key in entries and value not in entries[key] else value
        if not entries:
            table.pop(section)
    return table


def parse_page(text, url, date):
    soup = BeautifulSoup(text, "lxml")
    ld = ld_product(text)
    return {
        "fetched": date,
        "url": url,
        "name": norm(html.unescape(ld.get("name") or "")),
        "description": norm(html.unescape(ld.get("description") or "")),
        "image": ld.get("image") if isinstance(ld.get("image"), str) else ((ld.get("image") or [""])[0]),
        "specs": spec_table(soup),
    }


def fetch_pages(session, todo, pages, date):
    for i, (pid, url) in enumerate(todo, 1):
        try:
            response = session.get(url, timeout=30)
            # an accessory's page often redirects to the accessories landing page
            if response.status_code == 404 or response.url.rstrip("/") != url.rstrip("/"):
                pages[pid] = {"fetched": date, "url": url, "missing": True}
            else:
                response.raise_for_status()
                pages[pid] = parse_page(response.text, url, date)
        except requests.RequestException as e:
            log.warning("%s: %s", url, e)
        if i % 20 == 0:
            log.info("spec pages: %d/%d", i, len(todo))
        time.sleep(PAGE_DELAY)


# ── one spec row ────────────────────────────────────────────────────────────

def flat(specs):
    """[(section, label, value)] in page order; labels without a trailing ':' ('RAM:' -> 'RAM')."""
    return [(section, label.rstrip(": "), value) for section, entries in specs.items() for label, value in entries.items()]


def find(specs, sections=(), labels=(), within=()):
    """The first value whose section or label is one of the given names; with within, only a
    label inside one of those sections ('Ekran' > 'Boyut', not the watch case's 'Boyut')."""
    for section, label, value in flat(specs):
        if within:
            if section in within and label in labels:
                return value
        elif section in sections or label in labels:
            return value
    return ""


def sizes(text):
    """'128 GB / 256 GB*' -> [128, 256]; '1 TB' -> [1024]. MB values (routers) are not memory sizes here."""
    return [int(n) * (1024 if unit.upper() == "TB" else 1) for n, unit in SIZE_RE.findall(text)]


def unique(values):
    return list(dict.fromkeys(values))


def memory(specs):
    """(pairs, rams, storages) as the spec page writes them:
    'RAM + ROM': '12 GB RAM + 256 GB ROM/12 GB RAM + 512 GB ROM' -> pairs [(12, 256), (12, 512)]
    'RAM': '8 GB / 12 GB', 'ROM': '256 GB'                    -> rams [8, 12], storages [256]
    'Hafıza': 'RAM: 12 GB ROM: 256 GB / 512 GB*'              -> rams [12], storages [256, 512]
    'Bellek': '16 GB LPDDR4X', 'Depolama': '512 GB NVMe SSD'  -> rams [16], storages [512]"""
    pairs, rams, storages = [], [], []
    for section, label, value in flat(specs):
        key = f"{section} {label}".lower()
        if any(word in key for word in ("sıcaklı", "nem", "harici", "taşıma")):
            continue  # storage temperature / humidity, external memory card support
        found = [(int(r), int(s) * (1024 if u.upper() == "TB" else 1)) for r, s, u in MEMORY_RE.findall(value)]
        if found:
            pairs += found
        elif (split := RAM_ROM_RE.search(value)):
            rams += sizes(split.group(1))
            storages += sizes(split.group(2))
        elif "ram" in key or "bellek" in key:
            rams += sizes(value)
        elif "rom" in key or "depolama" in key:
            storages += sizes(value)
    rams += [r for r, _ in pairs]
    storages += [s for _, s in pairs]
    return unique(pairs), unique(rams), unique(storages)


def model_numbers(specs):
    """Device model numbers, which spec pages give for phones only:
    'Tek SIM modeli': 'SCA-LX9 (Tek SIM modeli)', 'Şebeke': 'HBN-LX9 (Çift SIM modeli)'."""
    codes = []
    for section, label, value in flat(specs):
        if MODEL_LABEL_RE.search(label) or MODEL_LABEL_RE.search(value[:60]):
            for code in MODEL_CODE_RE.findall(value):
                if code not in codes:
                    codes.append(code)
    return codes


def connectivity(specs, category):
    sections = set(specs)
    if category not in ("Telefon", "Tablet", "Akıllı Saat"):
        return ""
    if "Şebeke" in sections or any("SIM" in label for _, label, _ in flat(specs)):
        return "Wi-Fi + Cellular"
    if find(specs, labels=("WLAN", "Wi-Fi")):
        return "Wi-Fi"
    return ""


def to_spec(pid, entry, listed, page, daily, today):
    """One spec row. entry: the catalogue entry; listed: (name, category) from a listing
    page; page: the spec page; daily: the latest daily-file row and dates."""
    entry, page = entry or {}, page or {}
    row = (daily or {}).get("row") or {}
    specs = page.get("specs") or {}

    if listed:
        name, category = listed
    else:
        name, category = row.get("product_name", ""), row.get("Category", "")
    name = product_name(name, page.get("name") or "")
    item = row.get("sub_category_number") or ""
    device = item != common.TUIK08_ACCESSORIES
    parsed = name_parser.parse_name(name, device=device)
    family = parsed["family"]
    if device and family.upper() in ("", "HUAWEI"):
        family = re.sub(r"^HUAWEI\s+", "", name, flags=re.IGNORECASE)  # the name is the product line

    colors = unique(COLOR_TYPOS.get(norm(c.get("colorName")), norm(c.get("colorName"))) for c in entry.get("colors") or [] if c.get("colorName"))
    pairs, rams, storages = memory(specs) if device and category != "Router" else ([], [], [])
    models = model_numbers(specs)
    screen = common.screen_size_in(find(specs, labels=("Ekran Boyutu", "Boyut", "Ekran", "Ekran boyutu"),
                                        within=("Ekran",))) if device else None
    processor = find(specs, sections=("İşlemci", "Çipset"), labels=("İşlemci", "Çipset", "CPU")).split(",")[0].strip()
    seen = [d for d in ((daily or {}).get("first_seen"), (daily or {}).get("last_seen")) if d]

    return {
        "retailer": "Huawei",
        "retailer_product_id": pid,
        "model_code": models[0] if models else "",
        "name": name,
        "brand": "Huawei",
        "category": category or common.TUIK08_CATEGORIES.get(item, "Diğer"),
        "family": family if device else "",
        "color": colors[0] if len(colors) == 1 else parsed["color"],
        # one value only: with several, the "from" price belongs to none of them in particular
        "storage_gb": storages[0] if len(storages) == 1 else parsed["storage_gb"],
        "ram_gb": rams[0] if len(rams) == 1 else parsed["ram_gb"],
        "screen_size_in": screen or parsed["screen_size_in"],
        "capacity": "",
        "processor": processor,
        "connectivity": connectivity(specs, category),
        "condition": "new",
        "is_bundle": False,
        "url": row.get("Product URL") or page_link(entry.get("pdpLink")),
        "image_url": page.get("image", ""),
        "description": page.get("description", ""),
        "attributes": {
            "tuik_item": item,
            "listed_on_site": bool(listed) if listed is not None else row.get("listed_on_site") == "True",
            "source": "spec_page" if specs else ("page" if page.get("name") else "daily_file"),
            "colors": colors,
            "memory_options": {"pairs": [{"ram_gb": r, "storage_gb": s} for r, s in pairs],
                               "ram_gb": rams, "storage_gb": storages},
            "model_numbers": models,
            "catalog": entry,
            "page": page,
        },
        "first_seen": min(seen) if seen else today,
        "last_seen": max(seen) if seen else today,
    }


def saved_state(path):
    """What earlier runs kept: Product ID -> (catalogue entry, page, listed (name, category))."""
    entries, pages, listed = {}, {}, {}
    for pid, row in common.load_specs(path).items():
        try:
            attrs = json.loads(row.get("attributes") or "{}")
        except json.JSONDecodeError:
            continue
        if attrs.get("catalog"):
            entries[pid] = attrs["catalog"]
        if (attrs.get("page") or {}).get("fetched"):
            pages[pid] = attrs["page"]
        if attrs.get("listed_on_site"):
            listed[pid] = (row["name"], row["category"])
    return entries, pages, listed


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--datas", type=Path, default=common.INFLATION_DATAS,
                        help="the inflation study's Datas folder (default: %(default)s)")
    parser.add_argument("--offline", action="store_true", help="no requests: rebuild the columns from the saved file")
    parser.add_argument("--refresh", action="store_true", help="read every spec page again")
    args = parser.parse_args()

    today = common.today()
    path = common.specs_path("Huawei")
    catalog, pages, listed = saved_state(path)
    history = daily_history(args.datas)

    if not args.offline:
        session = common.make_session({"Referer": f"{BASE}/tr/"})
        try:
            response = session.get(CATALOG_API, timeout=30)
            response.raise_for_status()
            catalog.update(response.json())
        except (requests.RequestException, ValueError) as e:
            log.error("catalogue fetch failed: %s; specs not written", e)
            sys.exit(1)
        listed = listed_names(session)
        log.info("catalogue: %d products, listing pages: %d", len(catalog), len(listed))

        # Products the daily files have priced, now or before: only those can join a price.
        todo = []
        for pid in sorted(history):
            entry = catalog.get(pid) or {}
            url = page_link(entry.get("specLink")) or page_link(entry.get("pdpLink"))
            if url and (args.refresh or pid not in pages):
                todo.append((pid, url))
        log.info("spec pages to read: %d (%d already read)", len(todo), len(pages))
        fetch_pages(session, todo, pages, today)

    ids = set(history) | set(pages)
    rows = [to_spec(pid, catalog.get(pid), listed.get(pid), pages.get(pid), history.get(pid), today) for pid in ids]
    out, added, updated, kept = common.merge_and_save("Huawei", rows)
    rows = list(common.load_specs(out).values())
    filled = {c: sum(1 for r in rows if r[c]) for c in
              ("model_code", "color", "storage_gb", "ram_gb", "screen_size_in", "processor",
               "connectivity", "description", "image_url")}
    log.info("%s: %d new, %d updated, %d kept", out, added, updated, kept)
    log.info("filled: %s", ", ".join(f"{c} {n}" for c, n in filled.items()))


if __name__ == "__main__":
    main()
