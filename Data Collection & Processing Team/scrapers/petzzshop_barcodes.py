"""
Barcodes, product links and images for Petzzshop (petzzshop.com) from its product pages.

Petzzshop's daily file has only names, so there is no link to open. The steps:

1. --discover : read the site's sitemap (robots.txt, else /sitemap.xml) and save the page links to
                data/pet/clean/petzzshop_urls.json. Prints how many there are: look before step 2.
2. (default)  : open each saved link once, read the page title, the barcode and the main image, and keep
                them in data/pet/clean/petzzshop_pages.json (resumable, a link is never fetched twice).
3. --apply-only: match each page to a product of data/pet/clean/petzzshop_specs.csv by its name and copy the
                barcode, link and image into the spec file. A name that belongs to two products is skipped.

    python scrapers/petzzshop_barcodes.py --discover
    python scrapers/petzzshop_barcodes.py --limit 20       # a test
    python scrapers/petzzshop_barcodes.py                  # all links not fetched yet
    python scrapers/petzzshop_barcodes.py --apply-only     # no requests

One page a second; after 5 failed pages in a row the run stops and saves.
"""

import argparse
import html
import json
import logging
import re
import sys
from urllib.parse import urlparse

import common
import grocery
import pet
import pet_barcodes

STORE = "Petzzshop"
BASE = "https://www.petzzshop.com"
DELAY = 1.0
MAX_SITEMAP_DEPTH = 3

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
LOC_RE = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.IGNORECASE | re.DOTALL)
SKIP_PATH_RE = re.compile(r"^/(pages|blog|sepet|uye|hesap|login|kategori|marka)(/|$)|\.(jpg|jpeg|png|gif|webp|pdf)$", re.IGNORECASE)

log = logging.getLogger("petzzshop_barcodes")


def clean_text(text):
    return " ".join(html.unescape(TAG_RE.sub(" ", text or "")).split())


def fold(name):
    """A name for comparing: lower case, Turkish letters folded, only letters and digits."""
    table = str.maketrans("çğıöşüâîû", "cgiosuaiu")
    text = (name or "").replace("İ", "i").replace("I", "i").lower().translate(table)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def parse_product_page(text):
    """{'title', 'h1', 'barcode', 'image_url'} of a product page's HTML."""
    page = pet_barcodes.parse_page(text)
    title = TITLE_RE.search(text)
    h1 = H1_RE.search(text)
    page["title"] = clean_text(title.group(1)) if title else ""
    page["h1"] = clean_text(h1.group(1)).replace("\u200b", "") if h1 else ""
    return page


def parse_response(response):
    if response.status_code == 404:
        return {"barcode": "", "image_url": "", "title": "", "h1": "", "missing": True}
    return parse_product_page(response.text)


def sitemap_roots(session):
    """The sitemap addresses robots.txt names, else /sitemap.xml."""
    roots = []
    try:
        response = session.get(f"{BASE}/robots.txt", timeout=30)
        roots = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", response.text) if response.ok else []
    except Exception as e:  # network trouble: fall back to the usual address
        log.warning("robots.txt: %s", e)
    return roots or [f"{BASE}/sitemap.xml"]


def read_sitemap(session, url, depth=0):
    """Page links of a sitemap; sitemap indexes are followed (product sitemaps first when named so)."""
    try:
        response = session.get(url, timeout=60)
        response.raise_for_status()
    except Exception as e:
        log.warning("%s: %s", url, e)
        return []
    locs = LOC_RE.findall(response.text)
    nested = [loc for loc in locs if loc.lower().split("?")[0].endswith(".xml") or ".xml" in loc.lower()]
    if nested and depth < MAX_SITEMAP_DEPTH:
        product_maps = [loc for loc in nested if re.search(r"product|urun", loc, re.IGNORECASE)]
        urls = []
        for child in product_maps or nested:
            urls.extend(read_sitemap(session, child, depth + 1))
        return urls
    return locs


def product_like(url):
    parts = urlparse(url)
    path = parts.path
    return bool(path.strip("/")) and "/" not in path.strip("/") and not SKIP_PATH_RE.search(path) and not parts.query


def discover(session):
    links = []
    for root in sitemap_roots(session):
        links.extend(read_sitemap(session, root))
    links = sorted({link for link in links if product_like(link)})
    path = cache_path("urls")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(links, ensure_ascii=False), encoding="utf-8")
    log.info("%d page links saved to %s", len(links), path)
    return links


def cache_path(kind):
    return pet.CLEAN_DIR / f"{STORE.lower()}_{kind}.json"


def load_json(kind, default):
    path = cache_path(kind)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_pages(pages):
    path = cache_path("pages")
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(pages, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def title_variants(page):
    page = dict(page, h1=page.get("h1", "").replace("\u200b", ""), title=page.get("title", "").replace("\u200b", ""))
    """Names a page may carry: its h1, its title, and the title without a ' | Site' / ' - Site' ending."""
    variants = [page.get("h1", ""), page.get("title", "")]
    title = page.get("title", "")
    for separator in (" | ", " - ", " – "):
        if separator in title:
            variants.append(title.rsplit(separator, 1)[0])
    return [fold(v) for v in variants if v]


def apply_pages(pages):
    """Copy barcode, link and image of each fetched page into the spec row it belongs to.

    A page is a product family and the spec names add a size ("... 35 Gr Small"), so a page is matched to the
    spec names that equal its heading or start with it. Only a page with exactly one such name is used: when a
    family has several sizes the page shows the barcode of one of them and we cannot tell which.
    """
    path = pet.specs_path(STORE)
    rows = common.load_specs(path)
    folded = [(pid, fold(row["name"])) for pid, row in rows.items()]
    candidates = {}
    for url, page in pages.items():
        if not page.get("barcode") or page.get("missing"):
            continue
        for variant in title_variants(page):
            ids = [pid for pid, key in folded if key == variant or key.startswith(variant + " ")]
            if ids:
                candidates[url] = ids
                break
    claimed = {}
    for url, ids in candidates.items():
        if len(ids) == 1:
            claimed.setdefault(ids[0], []).append(url)
    matched = skipped = 0
    for pid, urls in claimed.items():
        if len(urls) != 1:  # two pages for one product: do not guess
            skipped += 1
            continue
        page = pages[urls[0]]
        row = rows[pid]
        row["barcode"], row["url"] = page["barcode"], urls[0]
        row["image_url"] = page.get("image_url") or row.get("image_url", "")
        matched += 1
    several = sum(1 for ids in candidates.values() if len(ids) > 1)
    log.info("pages: %d with a barcode, %d with one product, %d with several sizes (skipped), %d without a product",
             sum(1 for p in pages.values() if p.get("barcode")), matched + skipped, several,
             sum(1 for p in pages.values() if p.get("barcode")) - len(candidates))
    cleaned = pet.write_specs(path, rows.values())
    return matched, sum(1 for r in cleaned if r["barcode"]), len(cleaned)


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--discover", action="store_true", help="only find the page links (step 1)")
    parser.add_argument("--limit", type=int, default=0, help="fetch at most this many pages (a test)")
    parser.add_argument("--apply-only", action="store_true", help="no requests: only match saved pages into the spec file")
    args = parser.parse_args()

    pages = load_json("pages", {})
    if not args.apply_only:
        session = common.make_session()
        if args.discover:
            discover(session)
            return
        links = load_json("urls", None)
        if links is None:
            log.error("no link list yet: run with --discover first")
            sys.exit(1)
        todo = [(url, url) for url in links if url not in pages]
        if args.limit:
            todo = todo[:args.limit]
        log.info("%d pages to fetch (%d already saved)", len(todo), len(pages))

        def save(fetched):
            pages.update(fetched)
            save_pages(pages)

        fetched = grocery.fetch_pages(session, todo, parse_response, DELAY, save, log)
        save(fetched)
        log.info("fetched %d pages, %d with a barcode", len(fetched), sum(1 for p in fetched.values() if p.get("barcode")))

    matched, with_barcode, total = apply_pages(pages)
    log.info("%d pages matched a product; %s: %d of %d products have a barcode", matched, STORE, with_barcode, total)


if __name__ == "__main__":
    main()
