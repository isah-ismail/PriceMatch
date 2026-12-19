"""Collect product photos for all five daily-file categories without modifying barcodes.

    python scrapers/store_images.py --all
    python scrapers/store_images.py Flormar Decathlon --pages --limit 50
    python scrapers/store_images.py --all --offline
    python price_match/build_price_sample.py
"""
import argparse
import csv
import gzip
import html
import json
import logging
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlsplit

import requests

import clean
import common
import image_catalogs
import cosmetics_specs as specs
import product_images as photos
import store_barcodes as stores

log = logging.getLogger("store_images")
SITEMAPS = {k: v[0] for k, v in stores.STORES.items()}
SITEMAPS.update(json.loads(Path(__file__).with_name("image_sitemaps.json").read_text(encoding="utf-8")))
ALL = [r for c in stores.CATEGORIES for r in c.stores]
# These shared-host sitemaps are linked by the corresponding retailers.
EXTERNAL = {"MadameCoco": "https://s3.eu-central-1.amazonaws.com/4d0873/sitemaps/"}
# Match a product <loc> only inside its own <url>, even when image:loc comes first.
URL_BLOCK = re.compile(r"<url(?:\s[^>]*)?>(.*?)</url>", re.S | re.I)
LOC = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.S | re.I)
IMAGE = re.compile(r"<image:loc>\s*(.*?)\s*</image:loc>", re.S | re.I)
TITLE = re.compile(r"<image:title>\s*(.*?)\s*</image:title>", re.S | re.I)


def xml_text(value):
    return html.unescape(value.strip().removeprefix("<![CDATA[").removesuffix("]]>")).strip()


def unpack(data):
    if data.startswith(b"\x1f\x8b"):
        data = gzip.decompress(data)
    return data.decode("utf-8-sig", errors="replace")


def entries(text):
    for match in URL_BLOCK.finditer(text):
        block = match.group(1)
        link = LOC.search(block)
        if not link:
            continue
        url = xml_text(link.group(1))
        title = TITLE.search(block)
        image = photos.image_url([xml_text(v) for v in IMAGE.findall(block)], url)
        yield url, xml_text(title.group(1)) if title else "", image


def koctas_sitemap_entries(text, skus):
    """Yield SKU, product URL, title and best matching photo from Koçtaş sitemap XML.

    Only accept explicit retailer URLs. The gallery is unordered, so prefer the
    photo numbered 1, then the lowest available number for that same SKU.
    """
    for entry in URL_BLOCK.finditer(text):
        block = entry.group(1)
        loc = LOC.search(block)
        if not loc:
            continue
        url = xml_text(loc[1])
        match = re.fullmatch(r"https://www\.koctas\.com\.tr/[^/?#\s<>]+/p/([0-9]+)", url)
        if not match or match[1] not in skus:
            continue
        sku = match[1]
        title = TITLE.search(block)
        options = []
        for raw in IMAGE.findall(block):
            link = xml_text(raw)
            photo = re.fullmatch(
                r"https://koctas-img\.mncdn\.com/(?:[^/?#\s<>]+/)*productimages/"
                r"([0-9]+)/\1_([1-9][0-9]*)_MC/[0-9_]+\.(?:jpg|jpeg|png|webp)", link, re.I
            )
            if photo and photo[1] == sku:
                options.append((int(photo[2]), link))
        yield sku, url, xml_text(title[1]) if title else "", min(options)[1] if options else ""


def same_site(store, url):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return False
    domain = urlsplit(SITEMAPS[store]).hostname.removeprefix("www.")
    if store == "Vestel":
        domain = "vestel.com.tr"
    return (parts.scheme == "https" and not parts.username
            and host in {domain, "www." + domain, urlsplit(SITEMAPS[store]).hostname})


def sitemap_docs(store, session, directory):
    """Read saved XML (Store.xml and Store_*.xml), or the retailer's image/product index."""
    if directory:
        for file in sorted(directory.glob(store + "*.xml")):
            if file.stem.split("_")[0] == store:
                yield unpack(file.read_bytes())
        return

    def read(url):
        response = session.get(url, timeout=45)
        response.raise_for_status()
        return unpack(response.content)

    root = read(SITEMAPS[store])
    if "<sitemapindex" not in root:
        yield root
        return
    links = [xml_text(u) for u in LOC.findall(root)]
    children = [u for u in links if same_site(store, u) or u.startswith(EXTERNAL.get(store, " "))]
    images = [u for u in children if "image" in u.lower() and "index" not in u.lower()]
    products = [u for u in children if re.search(r"product|urun|resim", u, re.I)]
    if store == "DR":
        products.append("https://www.dr.com.tr/sitemaps/stockoutproduct.xml")
    failures = 0
    for url in dict.fromkeys(images or products or children):
        time.sleep(stores.SLOWER.get(store, stores.DELAY))
        try:
            yield read(url)
            failures = 0
        except requests.RequestException as exc:
            log.warning("%s: %s", store, exc)
            failures += 1
            status = exc.response.status_code if exc.response is not None else None
            if status in (403, 429) or failures >= 5:
                break


def keys(store, name):
    result = specs.name_keys(store, name)
    if store == "Jysk":
        first, _, rest = specs.slug(name).partition("-")
        if first in rest.split("-"):
            result.add(rest)
    return result


def link_keys(store, url):
    path = unquote(urlsplit(url).path).rstrip("/").split("/")
    last = re.sub(r"\.html?$", "", path[-1])
    if store == "Kitapyurdu" and last.isdigit() and len(path) > 1:
        last = path[-2]
    if store == "Nalburtek":
        last = last.removeprefix("prd-")
    if store == "TasciYapi":
        last = re.sub(r"-[A-Za-z0-9+/]{2,}={1,2}$", "", last)
    if store in ("BeymenBeauty", "EnglishHome"):
        last = re.sub("^p[-_]", "", last)
    key = specs.slug(last)
    # Strip only known retailer suffixes. A trailing number can be a shade or pack size.
    suffix = {
        "Ikea": r"-\d{8}$", "Bauhaus": r"-\d{8}$", "BeymenBeauty": r"-\d{6,}$",
        "Chakra": r"-\d{13}$", "EnglishHome": r"-\d+$", "Afeks": r"-\d+$", "Rossmann": r"-p-[a-z]+\d+$",
        "Eveshop": r"-\d{12,}$", "Gratis": r"-p-\d+$", "Vestel": r"-p-\d+$", "Avansas": r"-p-\d+$",
        "Nalburadam": r"-\d{4,}$", "Yapimaks": r"-p\d+$",
    }.get(store)
    return {key, re.sub(suffix, "", key)} if suffix else {key}


def unique_lookup(pairs):
    lookup = {}
    for key, value in pairs:
        if key and lookup.setdefault(key, value) != value:
            lookup[key] = None
    return lookup


def historical_images(directory, prefix):
    """Use the newest photo for each name with a single product ID and link across older files."""
    identities, images = {}, {}
    for path in sorted(directory.glob(prefix + "_????-??-??.csv")):
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not {"Image URL", "Product URL", "Product ID"}.issubset(reader.fieldnames or ()):
                continue
            for item in reader:
                name = specs.daily_name(item.get("product_name"))
                url, pid = item.get("Product URL"), item.get("Product ID")
                if not name or not url or not pid:
                    continue
                if identities.setdefault(name, (url, pid)) != (url, pid):
                    identities[name] = None
                    images.pop(name, None)
                elif item.get("Image URL"):
                    images[name] = (url, item["Image URL"])
    return images


def resolve(store, rows, pages, documents, daily, catalog=None, history=None, urls=None):
    """Build {name: (product URL, image, source)} with no dependence on barcode values."""
    names = {row["name"]: row for row in rows}
    excluded = {n for n, item in daily.items() if n not in names or item["ambiguous"]
                or (item["id"] and item["id"] != clean.base_product_id(names[n]["retailer_product_id"]))}
    by_key = unique_lookup((k, n) for n in names for k in keys(store, n))
    links = {n: r["url"] for n, r in names.items() if r["url"] and "#" not in r["url"]}
    for name, item in daily.items():
        if name in names and not item["ambiguous"] and item.get("url") and "#" not in item["url"]:
            links.setdefault(name, item["url"])
    cached = unique_lookup((n, u) for n, u, page in specs.matched_pages(store, names, pages) if "#" not in u)
    for name, url in cached.items():
        if url:
            links.setdefault(name, url)
    if store == "LoyaMakina":
        # Product sitemaps omit www. The page cache keeps it.
        links = {n: u.replace("://www.loyamakina.com/", "://loyamakina.com/") for n, u in links.items()}
    by_url = unique_lookup((url, name) for name, url in links.items())
    matches = defaultdict(dict)
    for name, url in links.items():
        if by_url[url] == name:
            image = photos.image_url(pages.get(url, {}).get("image_url") or pages.get(url, {}).get("image"), url)
            matches[name][url] = (image, "page" if image else "")
    dr_ids = {clean.base_product_id(r["retailer_product_id"]): n for n, r in names.items()
              if store == "DR" and clean.base_product_id(r["retailer_product_id"]).isdigit()
              and (n not in daily or (not daily[n]["ambiguous"]
                   and daily[n]["id"] == clean.base_product_id(r["retailer_product_id"])))}
    for document in documents:
        for url, title, image in entries(document):
            if not same_site(store, url):
                continue
            if store == "DR":
                match = re.search(r"/urunno=(\d+)/?$", urlsplit(url).path)
                name = dr_ids.get(match[1]) if match else None
            elif url in by_url:
                name = by_url[url]
            else:
                hits = {by_key.get(k) for k in link_keys(store, url) | {specs.slug(title)}} - {None}
                name = hits.pop() if len(hits) == 1 else None
                if name in links:
                    continue
            if name and (image or url not in matches[name]):
                matches[name][url] = (image, "sitemap" if image else "")
    result = {}
    for name, choices in matches.items():
        if len(choices) == 1:
            url, (image, source) = next(iter(choices.items()))
            result[name] = (url, image, source)
    if urls:
        url_matches = defaultdict(set)
        url_list = urls.values() if isinstance(urls, dict) else urls
        for url in url_list:
            if not isinstance(url, str) or "#" in url or not same_site(store, url):
                continue
            if store == "DR":
                match = re.search(r"/urunno=(\d+)/?$", urlsplit(url).path)
                name = dr_ids.get(match[1]) if match else None
            elif url in by_url:
                name = by_url[url]
            else:
                hits = {by_key.get(k) for k in link_keys(store, url)} - {None}
                name = hits.pop() if len(hits) == 1 else None
                if name in links:
                    continue
            if name and name not in excluded:
                url_matches[name].add(url)
        for name, choices in url_matches.items():
            if len(choices) == 1 and name not in result:
                result[name] = (next(iter(choices)), "", "urls")
    for name, item in daily.items():
        if name in excluded:
            result.pop(name, None)
            continue
        if item["image_url"]:
            result[name] = (item["url"], item["image_url"], "daily")
    if catalog:
        named = unique_lookup((specs.daily_name(name), url) for url, (name, _) in catalog.items())
        for name, url in named.items():
            if not url or "#" in url or name not in names or name in excluded or not same_site(store, url):
                continue
            if name in links and url != links[name]:
                continue
            image = photos.image_url(catalog[url][1], url)
            if name not in result:
                result[name] = (url, image, "catalog" if image else "")
            else:
                cur_url, cur_img, cur_src = result[name]
                if not cur_url and cur_img:
                    result[name] = (url, cur_img, cur_src)
                elif image and not cur_img:
                    result[name] = (url, image, "catalog")
    for name, (url, value) in (history or {}).items():
        if name not in names or name in excluded or not same_site(store, url):
            continue
        if name in links and links[name] != url:
            continue
        if name in matches and (len(matches[name]) > 1 or url not in matches[name]):
            continue
        image = photos.image_url(value, url)
        if image and (name not in result or not result[name][1]):
            result[name] = (url, image, "history")
    return result


def write_rows(path, rows):
    tmp = path.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def collect(store, args):
    category = stores.category_of(store)
    path = category.clean_dir / f"{store.lower()}_specs.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    # Read the same day as the price builder. Keep every ID as text.
    cfg = category.stores[store]
    prefix = cfg[2] if len(cfg) > 2 else cfg[1]
    raw = sorted(category.raw_dir.glob(prefix + "_????-??-??.csv"))
    daily = specs.read_rows(raw[-1]) if raw else {}
    pages = stores.load_json(store, "pages", {})
    urls = stores.load_json(store, "urls", [])
    with common.make_session(retries=0) as session:
        def documents():
            if args.offline and not args.sitemap_dir:
                return
            try:
                yield from sitemap_docs(store, session, args.sitemap_dir)
            except (requests.RequestException, OSError) as exc:
                log.warning("%s sitemap: %s", store, exc)

        catalog = {}
        if store in image_catalogs.STORES:
            file = args.sitemap_dir / (store + ".catalog.json") if args.sitemap_dir else None
            if file and file.exists():
                catalog = json.loads(file.read_text(encoding="utf-8"))
            elif args.catalogs and not args.offline:
                catalog = image_catalogs.collect(store)
        history = historical_images(args.history_dir, prefix) if args.history_dir else {}
        result = resolve(store, rows, pages, documents(), daily, catalog, history, urls=urls)
        sources = Counter()
        url_sources = Counter()
        todo = []
        checked = stores.load_json(store, "image_misses", {}) if args.pages else {}
        for row in rows:
            name = row["name"]
            if name not in result or row["quality_status"] != "ok":
                continue
            url, image, source = result[name]
            if not row.get("url") and url and "#" not in url and same_site(store, url):
                row["url"] = url
                url_sources[source or "sitemap"] += 1
            if not row.get("image_url"):
                if image:
                    row["image_url"] = image
                    sources[source] += 1
                elif name in daily and same_site(store, url) and checked.get(url) != common.today():
                    todo.append((row, url))
        log.info("%s: %s new images, %s new urls, %d product pages available",
                 store, dict(sources), dict(url_sources), len(todo))
        if args.dry_run:
            return
        if sources or url_sources:
            write_rows(path, rows)
        if args.pages:
            fetch_images(session, store, todo[:args.limit or None], path, rows, checked)


def fetch_images(session, store, todo, path, rows, checked):
    """Use old page links even if barcode-only parsing previously cached the response."""
    added = failures = 0
    today = common.today()
    misses = {u: date for u, date in checked.items() if date == today}
    try:
        for row, url in todo:
            time.sleep(stores.SLOWER.get(store, stores.DELAY))
            try:
                response = session.get(url, timeout=25)
                response.raise_for_status()
                failures = 0
            except requests.RequestException as exc:
                if exc.response is not None and exc.response.status_code in (404, 410):
                    misses[url] = today
                    continue
                failures += 1
                log.warning("%s: %s", store, exc)
                if failures >= 5 or isinstance(exc, requests.exceptions.RetryError) or (
                        exc.response is not None and exc.response.status_code in (403, 429)):
                    break
                continue
            misses[url] = today
            if not same_site(store, response.url) or urlsplit(response.url).path.rstrip("/") != urlsplit(url).path.rstrip("/"):
                continue
            image = photos.page_image(response.text, response.url)
            if image:
                misses.pop(url)
                row["image_url"] = image
                added += 1
                if added % 100 == 0:
                    write_rows(path, rows)
    finally:
        if misses != checked:
            stores.save_json(store, "image_misses", misses)
        if added:
            write_rows(path, rows)
        log.info("%s: %d new product-page images", store, added)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stores", nargs="*")
    parser.add_argument("--all", action="store_true", help="all 59 daily-file stores")
    parser.add_argument("--sitemap-dir", type=Path, help="read Store.xml and Store_*.xml from disk")
    parser.add_argument("--history-dir", type=Path, help="read older daily CSVs with Product ID, Product URL and Image URL")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="no network")
    mode.add_argument("--pages", action="store_true", help="also fetch matched pages still missing images")
    parser.add_argument("--catalogs", action="store_true", help="also read feeds for " + ", ".join(image_catalogs.STORES))
    parser.add_argument("--limit", type=int, default=0, help="maximum page requests per store (0 for all)")
    parser.add_argument("--dry-run", action="store_true", help="report matches without writing or fetching detail pages")
    args = parser.parse_args()
    selected = ALL if args.all else list(dict.fromkeys(args.stores))
    if not selected or set(selected) - set(ALL) or args.limit < 0:
        parser.error("use a nonnegative limit and choose --all or stores from: " + ", ".join(ALL))
    with ThreadPoolExecutor(max_workers=16 if args.pages else 5) as pool:
        list(pool.map(lambda s: collect(s, args), selected))


if __name__ == "__main__":
    main()
