"""
Xiaomi Türkiye (mi.com/tr) product specs, read from the inflation study's daily CSVs
and optionally enriched with product links, images, and clean family names from Xiaomi's
public catalog search API (go.buy.mi.com/tr/search/product-list).

One row per variant (colour / memory). Join key: retailer_product_id ==
`Commodity ID` in the daily CSV (prefixed with <category_number><sub_category_number>-).
`Product ID` groups the variants of one product and is kept in `attributes`.

mi.com sells only Xiaomi, Redmi, POCO and Mijia products, so brand is always Xiaomi.

    python scrapers/xiaomi_specs.py              # build specs from daily CSVs + cached catalog
    python scrapers/xiaomi_specs.py --enrich     # also fetch go.buy.mi.com catalog for url/image/family

Output: data/tech/clean/xiaomi_specs.csv (cleaned by clean_tech.py on save)
"""

import argparse
import csv
import json
import logging
import re
import sys
import time
from pathlib import Path

import requests

import clean_tech
import common
import name_parser
import product_images

DAILY_RE = re.compile(r"^xiaomi_urunler_(\d{4}-\d{2}-\d{2})\.csv$")
# Phones: "<model> <colour> <RAM> GB + <storage> GB" -> the two words before the RAM
BEFORE_MEMORY_RE = re.compile(r"(\S+) (\S+) \d+ ?GB ?\+")
MODEL_WORDS = {"pro", "ultra", "max", "plus", "lite", "mini", "neo"}
CATALOG_API = "https://go.buy.mi.com/tr/search/product-list"
CATALOG_CACHE = common.CLEAN_DIR / "xiaomi_catalog.json"

# Every colour word mi.com uses, with the words that can stand before it ("Ay Işığı Mavisi").
COLOR_WORD = (r"(?:siyahı?|beyazı?|mavi(?:si)?|yeşili?|moru?|gri(?:si)?|gümüşü?|altın|pembe(?:si)?|turuncu(?:su)?"
              r"|kırmızı(?:sı)?|sarısı|beji|bordo|taba|burgonya|mocha|rose gold|ten rengi|black|white|silver|gray|orange)")
SHADE_WORD = (r"(?:gece|yarısı|obsidyen|kozmik|kum|[iİ]nci|buz|buzul|okyanus|deniz|sis|sisli|mint|nane|lavanta|galaksi|gök"
              r"|turkuaz|saten|bulut|likit|derin|lotus|meşe|canlı|palmiye|orman|koyu|açık|seramik|nebula|titanyum|grafit"
              r"|opal|keşif|ışıltılı|denim|kutup|ardıç|çelik|mat|gün|batımı|alacakaranlık|ay|ışığı|çam|kadife|gümüş|mavi"
              r"|ceramic|graphite|titan|glacier|radiant)")
COLOR_PHRASE_RE = re.compile(rf"(?<!\w)((?:{SHADE_WORD} )*{COLOR_WORD})(?!\w)", re.IGNORECASE)
NAME_TYPOS = {"Robot Vaccum": "Robot Vacuum", "Power Bank22.5W": "Power Bank 22.5W", "Mese Yeşili": "Meşe Yeşili"}

log = logging.getLogger("xiaomi_specs")


def product_name(name):
    """The name without mi.com's own typing mistakes."""
    name = " ".join(name.split())
    for wrong, right in NAME_TYPOS.items():
        name = name.replace(wrong, right)
    return name


def name_color(name):
    """The last colour in the name, shade included: 'Redmi 15C Ay Işığı Mavisi 8 GB + 256 GB' ->
    'Ay Işığı Mavisi', 'Redmi Note 14 8 GB + 256 GB Okyanus Mavisi' -> 'Okyanus Mavisi'."""
    found = COLOR_PHRASE_RE.findall(name.replace("(White and Color)", ""))
    return found[-1] if found else ""


def phone_color(name):
    """'POCO F9 Pro Kutup Yeşili 12 GB + 256 GB' -> 'Kutup Yeşili'. name_parser misses colour
    names like these; clean_tech.color_group confirms the last word is a colour. ('' when not found)"""
    m = BEFORE_MEMORY_RE.search(name)
    if not m or not clean_tech.color_group(m.group(2)):
        return ""
    first = m.group(1)
    if any(c.isdigit() for c in first) or first.lower() in MODEL_WORDS:
        return m.group(2)
    return f"{first} {m.group(2)}"


def daily_files(datas):
    folder = datas / "08_Communication" / "Xiaomi"
    files = sorted((m.group(1), path) for path in folder.glob("xiaomi_urunler_*.csv")
                   if (m := DAILY_RE.match(path.name)))
    return folder, files


def collect_catalog():
    """Fetch Xiaomi TR product catalog from go.buy.mi.com/tr/search/product-list.

    Returns {"by_commodity": {cid: ...}, "by_product": {pid: ...}}.
    """
    existing = {}
    if CATALOG_CACHE.exists():
        try:
            existing = json.loads(CATALOG_CACHE.read_text(encoding="utf-8"))
        except ValueError:
            existing = {}
    by_commodity = dict(existing.get("by_commodity") or {})
    by_product = dict(existing.get("by_product") or {})

    with common.make_session(headers={
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.mi.com",
        "Referer": "https://www.mi.com/tr/product-list/",
    }) as session:
        page = 0
        total = None
        seen = set()
        while page < 50:
            if page > 0:
                time.sleep(0.5)
            try:
                resp = session.get(
                    CATALOG_API,
                    params={"version": "v4", "page_size": 20, "type": 2,
                            "category_tag": "", "page_index": page, "from": "mobile"},
                    timeout=25,
                )
                resp.raise_for_status()
                payload = resp.json()
            except (requests.RequestException, ValueError) as exc:
                log.warning("Xiaomi catalog page %d failed: %s", page, exc)
                break
            provider = ((payload.get("data") or {}).get("data_provider") or {})
            if total is None:
                total = int(provider.get("product_total_count") or 0)
            plist = ((provider.get("data") or {}).get("product_list") or [])
            if not plist:
                break
            added_page = 0
            for entry in plist:
                prod = entry.get("product") or {}
                pid = str(prod.get("id") or "").strip()
                if pid and pid not in seen:
                    seen.add(pid)
                    added_page += 1
                pname = " ".join((prod.get("name") or "").split())
                plink = (prod.get("item_link") or "").strip()
                pimg = product_images.image_url(prod.get("image") or "", plink)
                if pid:
                    by_product[pid] = {"name": pname, "url": plink, "image_url": pimg}
                for comm in entry.get("commodity") or []:
                    cid = str(comm.get("id") or "").strip()
                    clink = (comm.get("item_link") or plink or "").strip()
                    cimg = product_images.image_url([comm.get("image"), prod.get("image")], clink)
                    if cid:
                        by_commodity[cid] = {
                            "product_id": pid,
                            "product_name": pname,
                            "url": clink,
                            "image_url": cimg,
                        }
            if added_page == 0 or (total and len(seen) >= total):
                break
            page += 1

    result = {"by_commodity": by_commodity, "by_product": by_product}
    CATALOG_CACHE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CATALOG_CACHE.with_suffix(".json.part")
    tmp.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(CATALOG_CACHE)
    log.info("Xiaomi catalog: %d products, %d commodity variants cached", len(by_product), len(by_commodity))
    return result


def to_spec(row, date, catalog=None):
    name = product_name(row["product_name"])
    cat_num = (row.get("category_number") or "8").strip()
    item = (row.get("sub_category_number") or "0").strip()
    specs = name_parser.parse_name(name, device=item != common.TUIK08_ACCESSORIES)
    specs["color"] = name_color(name) or phone_color(name) or specs["color"]

    # Xiaomi writes the colour before the memory ("REDMI 17 5G Siyah 4 GB +128 GB"),
    # so the family runs into the colour; cut it there.
    if specs["color"] and specs["color"] in specs["family"]:
        specs["family"] = specs["family"][:specs["family"].index(specs["color"])].strip()

    cid = (row.get("Commodity ID") or "").strip()
    pid = (row.get("Product ID") or "").strip()
    is_bundle = name.lower().startswith("(paket)")

    url = ""
    image_url = ""
    if catalog:
        cmeta = (catalog.get("by_commodity") or {}).get(cid)
        pmeta = (catalog.get("by_product") or {}).get(pid)
        meta = cmeta or pmeta or {}
        url = meta.get("url") or (pmeta or {}).get("url") or ""
        image_url = meta.get("image_url") or (pmeta or {}).get("image_url") or ""
        prod_name = (cmeta or {}).get("product_name") or (pmeta or {}).get("name") or ""
        if prod_name and not is_bundle:
            # Prefer Xiaomi's canonical product title as family when parsed family is blank or noisy
            if not specs["family"] or "kılıfı ile" in specs["family"].lower():
                specs["family"] = prod_name

    return {
        **specs,
        "model_code": "",
        "brand": "Xiaomi",
        "retailer": "Xiaomi",
        "retailer_product_id": cid,
        "category_number": cat_num,
        "sub_category_number": item,
        "name": name,
        "category": common.TUIK08_CATEGORIES.get(item, "Diğer"),
        "capacity": "",
        "processor": "",
        "connectivity": "",
        "condition": "new",
        "is_bundle": is_bundle,  # "(Paket) Xiaomi 17T ve REDMI Pad 2 ..."
        "url": url,
        "image_url": image_url,
        "attributes": {"source": "name", "tuik_item": item, "product_id": pid},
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
                        help="fetch Xiaomi catalog API for url, image_url, and clean product family")
    args = parser.parse_args()

    catalog = {}
    if args.enrich:
        catalog = collect_catalog()
    elif CATALOG_CACHE.exists():
        catalog = json.loads(CATALOG_CACHE.read_text(encoding="utf-8"))

    folder, files = daily_files(args.datas)
    products = {}  # Commodity ID -> spec row, with the first and last file date
    used = []
    for date, path in files:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if "Commodity ID" not in (reader.fieldnames or []):
                continue  # before 2026-11-02: no ids
            used.append(date)
            for row in reader:
                if not row.get("Commodity ID") or not row.get("product_name"):
                    continue
                spec = to_spec(row, date, catalog)
                old = products.get(row["Commodity ID"])
                if old:
                    spec["first_seen"] = old["first_seen"]
                products[row["Commodity ID"]] = spec

    if not used:
        log.error("no xiaomi_urunler_YYYY-MM-DD.csv with Commodity ID in %s; set --datas or INFLATION_DATAS", folder)
        sys.exit(1)
    log.info("%d daily files (%s .. %s), %d products", len(used), used[0], used[-1], len(products))

    path, added, updated, kept = common.merge_and_save("Xiaomi", list(products.values()))
    log.info("%s: %d new, %d updated, %d not in the daily files (kept)", path, added, updated, kept)


if __name__ == "__main__":
    main()
