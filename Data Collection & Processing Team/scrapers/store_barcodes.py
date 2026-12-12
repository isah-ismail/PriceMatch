"""
Barcodes and product links from the stores' own product pages, for the stores whose spec files are
made from the inflation study's daily files (cosmetics_specs.py and the categories built on it:
construction, homegoods, hobby, health).

Those daily files have no barcode and no link. The product pages of the stores below have the
barcode (schema.org "gtin13", Shopify's "barcode", a "Barkod" line, a book's ISBN), and each store's
sitemap lists its product pages. The steps, for one store or all:

1. --discover : read the store's product sitemap and keep the product links in
                data/<category>/clean/<store>_urls.json. Where the sitemap is large (STORES: all=False),
                only links whose last part, as a slug, is one of the spec file's names are kept
                ("/urun/zwilling-pro-corba-kepcesi-32-cm" for "Zwilling Pro Çorba Kepçesi 32 Cm").
2. (default)  : open each saved link once and keep the page's name and barcode in
                data/<category>/clean/<store>_pages.json (resumable: a link is never fetched twice).
                A page with two or more different barcodes (a product with sizes or colours to pick)
                gets none: the page cannot tell which one the name is.
3. The store's spec file is written again (cosmetics_specs, no requests): a product gets the barcode
   and link of the page with its name (cosmetics_specs.page_barcodes()).

    python scrapers/store_barcodes.py Dermoeczanem --discover
    python scrapers/store_barcodes.py Dermoeczanem --limit 20      # a test
    python scrapers/store_barcodes.py Dermoeczanem                 # every link not fetched yet
    python scrapers/store_barcodes.py --all                        # every store, side by side
    python scrapers/store_barcodes.py Dermoeczanem --apply-only    # no requests: only step 3

One page a second per store (the stores run side by side, one thread each); after 5 failed pages in
a row a store stops and saves. Then run price_match/build_price_sample.py for the price files.
"""

import argparse
import gzip
import html
import json
import logging
import re
import sys
import threading

import clean
import common
import construction_specs
import cosmetics_specs
import grocery
import health_specs
import hobby_specs
import homegoods_specs

DELAY = 1.0
# Stores that stopped answering at one page a second (Eveshop on 2026-12-09, after about 500 pages).
SLOWER = {"Eveshop": 2.0}
MAX_SITEMAP_DEPTH = 3  # LCW: index -> product index -> product sitemaps

# store: (product sitemap, only its sub-sitemaps whose address has this, all: keep every link)
STORES = {
    "Dermoeczanem": ("https://www.dermoeczanem.com/xml/sitemap/product.xml", None, False),
    "Dermomarket": ("https://www.dermomarket.com/xml/sitemap/product.xml", None, False),
    "Eveshop": ("https://www.eveshop.com.tr/sitemap.xml", "sitemap_products", False),
    "GoldenRose": ("https://shop.goldenrose.com.tr/xml/sitemap/product.xml", None, True),
    "Kozmela": ("https://www.kozmela.com/xml/sitemap/product.xml", None, True),
    "LOccitane": ("https://www.loccitane.com.tr/sitemap.xml", "sitemap_products", True),
    "Ereyon": ("https://www.ereyon.com.tr/sitemap.xml", "sitemap/products/", True),
    "Hausmart": ("https://www.hausmart.com.tr/sitemap.xml", "sitemap/products/", True),
    "Yapimaks": ("https://yapimaks.com/sitemap/sitemap.xml", "products", False),
    "Karaca": ("https://www.karaca.com/sitemap.xml", "category-product", False),
    "MediaMarkt": ("https://www.mediamarkt.com.tr/sitemaps/sitemap-index.xml", "productdetailspages", False),
    "ZuhalMuzik": ("https://www.zuhalmuzik.com/sitemap.xml", None, False),
    "Kitapyurdu": ("https://www.kitapyurdu.com/sitemap-all.xml", "sitemap-product-", False),
    "LensMarket": ("https://www.lensmarket.com/product_sitemap.xml", None, True),
    "LensOptik": ("https://www.lensoptik.com.tr/xml/sitemap/product.xml", None, True),
    "LensOptikal": ("https://lensoptikal.com/sitemap.xml", None, True),
    "Lensci": ("https://www.lensci.com/sitemap.xml", None, True),
    "Baymedikal": ("https://www.baymedikal.com/sitemap.xml", "sitemap/products/", True),
    "GozumOptik": ("https://www.gozumoptiklens.com/sitemap.xml", None, False),
    "Gratis": ("https://www.gratis.com/sitemap.xml", "Product-tr", False),
    "Pazarium": ("https://www.pazarium.com.tr/sitemap.xml", "sitemap/product", False),
    "Nalburcuk": ("https://www.nalburcuk.com/sitemap.xml", "sitemap_product", False),
    "Nalburadam": ("https://www.nalburadam.com/sitemap.xml", "sitemap_product", False),
    "SanatYapi": ("https://www.sanatyapionline.com/sitemap.xml", "sitemap_product", False),
    "Yapiyoz": ("https://www.yapiyoz.net/sitemap.xml", "sitemap_product", False),
    "LoyaMakina": ("https://www.loyamakina.com/sitemap.xml", "sitemap/product", False),
    "Afeks": ("https://www.afeksyapimarket.com/sitemap.xml", "sitemap/products/", True),
    "FiltasYapi": ("https://www.filtasyapi.com/sitemap.xml", "sitemap_product", True),
    "Avon": ("https://kozmetik.avon.com.tr/sitemap.xml", None, False),
    "EnglishHome": ("https://www.englishhome.com/sitemap.xml", "sitemap/products/", True),
    "Jysk": ("https://jysk.com.tr/sitemap.xml", None, True),
    "Chakra": ("https://www.chakra.com.tr/sitemap.xml", "sitemap-products", True),
    "Bellona": ("https://www.bellona.com.tr/sitemap.xml", "sitemap_product", True),
    "Istikbal": ("https://www.istikbal.com.tr/sitemap.xml", "sitemap_product", True),
    "Tchibo": ("https://www.tchibo.com.tr/sitemap.xml", "/products/", False),
    "OnlineKombi": ("https://onlinekombi.com/sitemap.xml", None, False),
    "ToyzzShop": ("https://www.toyzzshop.com/sitemaps/products.xml", None, True),
    "Medikalcim": ("https://www.medikalcim.com/sitemap.xml", "sitemap_product", False),
    "Poylin": ("https://www.poylin.com.tr/sitemap.xml", "sitemap/products/", True),
}
CATEGORIES = [cosmetics_specs.COSMETICS, construction_specs.CONSTRUCTION, homegoods_specs.HOMEGOODS,
              hobby_specs.HOBBY, health_specs.HEALTH]

LOC_RE = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.IGNORECASE | re.DOTALL)
BARCODE_RES = [
    re.compile(r'"gtin\d*"\s*:\s*"?(\d{8,14})', re.IGNORECASE),                   # schema.org data
    re.compile(r'"barcode"\s*:\s*"(\d{8,14})"', re.IGNORECASE),                    # Shopify (Eveshop, L'Occitane)
    re.compile(r"Barkod(?:[\s:]|<[^>]*>|&nbsp;)*(\d{8,14})", re.IGNORECASE),        # the page's spec list
    re.compile(r'"ean\d*"\s*:\s*"?(\d{8,14})', re.IGNORECASE),                     # MediaMarkt
    re.compile(r'"isbn"\s*:\s*"?(\d{13})', re.IGNORECASE),                         # Kitapyurdu's books
    re.compile(r"""itemprop=["']gtin\d*["']\s+content=["'](\d{8,14})""", re.IGNORECASE),  # microdata (Nalburcuk)
    re.compile(r'eanUpc\\?"[^{}]{0,200}?\\?"value\\?"\s*:\s*\\?"(\d{8,14})'),     # Gratis' product record
]
LD_JSON_RE = re.compile(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', re.IGNORECASE | re.DOTALL)
H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
IMAGE_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")

log = logging.getLogger("store_barcodes")


def category_of(store):
    return next(c for c in CATEGORIES if store in c.stores)


def cache_path(store, kind):
    return category_of(store).clean_dir / f"{store.lower()}_{kind}.json"


def load_json(store, kind, default):
    path = cache_path(store, kind)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(store, kind, data):
    path = cache_path(store, kind)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def text(value):
    return " ".join(html.unescape(TAG_RE.sub(" ", value or "")).split())


def ld_product_name(page):
    """The name of the page's schema.org Product, or ''."""
    for block in LD_JSON_RE.findall(page):
        try:
            data = json.loads(block, strict=False)
        except ValueError:
            continue
        stack = [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                kind = item.get("@type")
                if (kind == "Product" or (isinstance(kind, list) and "Product" in kind)) and item.get("name"):
                    return text(str(item["name"]))
                stack.extend(v for v in item.values() if isinstance(v, (list, dict)))
    return ""


def parse_page(page):
    """{'name', 'h1', 'barcode', 'image'} of a product page; barcode is '' when the page has none or
    two different ones (several sizes or colours)."""
    codes = {clean.barcode(code) for pattern in BARCODE_RES for code in pattern.findall(page)} - {""}
    h1 = H1_RE.search(page)
    image = IMAGE_RE.search(page)
    return {"name": ld_product_name(page), "h1": text(h1.group(1)) if h1 else "",
            "barcode": next(iter(codes)) if len(codes) == 1 else "", "barcodes_on_page": len(codes),
            "image": html.unescape(image.group(1)) if image else ""}


def parse_response(response):
    if response.status_code == 404:
        return {"name": "", "h1": "", "barcode": "", "image": "", "missing": True}  # the product left the site
    return parse_page(response.text)


def is_sitemap(loc):
    """A sitemap's address, not a product page's ('.xml', or LCW's '.../xml?regionId=1')."""
    loc = loc.lower()
    return ".xml" in loc or "/xml?" in loc


def read_sitemap(session, url, sub_filter, depth=0):
    """Page links of a sitemap; a sitemap index is followed (only sub-sitemaps with sub_filter)."""
    try:
        response = session.get(url, timeout=60)
        response.raise_for_status()
    except Exception as e:
        log.warning("%s: %s", url, e)
        return []
    body = response.text
    if url.lower().endswith(".gz"):  # compressed sitemap (Madame Coco, Chakra)
        try:
            body = gzip.decompress(response.content).decode("utf-8", "replace")
        except OSError:
            pass  # the server already sent it uncompressed
    locs = [html.unescape(loc) for loc in LOC_RE.findall(body)]
    nested = [loc for loc in locs if is_sitemap(loc)]
    if nested and depth < MAX_SITEMAP_DEPTH:
        links = []
        for child in nested:
            if sub_filter is None or sub_filter in child:
                links.extend(read_sitemap(session, child, None, depth + 1))
        return links
    return [loc for loc in locs if not is_sitemap(loc)]


def spec_names(store):
    path = category_of(store).clean_dir / f"{store.lower()}_specs.csv"
    return [row["name"] for row in common.load_specs(path).values()] if path.exists() else []


def discover(session, store):
    sitemap, sub_filter, keep_all = STORES[store]
    links = sorted(set(read_sitemap(session, sitemap, sub_filter)))
    found = len(links)
    if not keep_all:
        keys = {k for name in spec_names(store) for k in cosmetics_specs.name_keys(store, name)}
        links = [link for link in links if cosmetics_specs.url_slugs(link) & keys]
    save_json(store, "urls", links)
    log.info("%s: %d links in the sitemap, %d kept", store, found, len(links))
    return links


def fetch(store, discover_first=False, limit=0):
    session = common.make_session()
    links = discover(session, store) if discover_first else load_json(store, "urls", None)
    if links is None:
        links = discover(session, store)
    pages = load_json(store, "pages", {})
    todo = [(url, url) for url in links if url not in pages]
    if limit:
        todo = todo[:limit]
    log.info("%s: %d pages to fetch (%d already saved)", store, len(todo), len(pages))

    def save(fetched):
        pages.update(fetched)
        save_json(store, "pages", pages)

    fetched = grocery.fetch_pages(session, todo, parse_response, SLOWER.get(store, DELAY), save, log)
    save(fetched)
    log.info("%s: fetched %d pages, %d with a barcode", store, len(fetched),
             sum(1 for p in fetched.values() if p.get("barcode")))


def apply(stores):
    """Write the stores' spec files again (no requests), which copies the saved barcodes in."""
    for category in CATEGORIES:
        chosen = [s for s in stores if s in category.stores]
        if chosen:
            cosmetics_specs.main(category, chosen)


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("stores", nargs="*", help=f"one or more of: {', '.join(STORES)}")
    parser.add_argument("--all", action="store_true", help="every store")
    parser.add_argument("--discover", action="store_true", help="read the sitemap again before fetching")
    parser.add_argument("--discover-only", action="store_true", help="only step 1")
    parser.add_argument("--limit", type=int, default=0, help="fetch at most this many pages per store (a test)")
    parser.add_argument("--apply-only", action="store_true", help="no requests: only write the spec files")
    args = parser.parse_args()
    stores = list(STORES) if args.all else args.stores
    unknown = [s for s in stores if s not in STORES]
    if unknown or not stores:
        parser.error(f"choose stores from: {', '.join(STORES)}")

    if not args.apply_only:
        if args.discover_only:
            session = common.make_session()
            for store in stores:
                discover(session, store)
            return
        threads = [threading.Thread(target=fetch, args=(s, args.discover, args.limit), name=s) for s in stores]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    apply(stores)


if __name__ == "__main__":
    main()
