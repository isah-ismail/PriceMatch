"""
Gürmar (gurmar.com.tr) grocery product specs.

Gürmar runs the same shop software as Hakmar Express, so this reuses hakmar_specs.py:
robots.txt disallows /api/ (and the search pages), so it reads the public sitemap and
the product pages, which robots.txt allows:

1. sitemap.xml lists every product link, built from the name and the id
   (/namet-dilimli-hindi-jambon-130-gr-14807-p; ~13,800 products).
2. Each name in the latest daily file is written in that link form
   (hakmar_specs.slug()), which finds its product. A name whose link form belongs to
   two ids is skipped, since a price could belong to either.
3. Each product page's schema.org Product data gives the barcode (gtin13), brand
   (in capitals: "NAMET"; the cleaning writes it as the name does; loose produce is
   listed under "Gürmar" and gets none), image and the
   store's id (sku); its breadcrumb gives the category. The page's Next.js payload adds
   the store's product record (unit, its own barcode field, ...), the info card and the
   feature table. All of it is kept in `attributes`, without prices and stock.

Pages are read only for products not yet in the spec file (~3,300 on the first run, ~1
hour at one a second; afterwards only new products). Progress is saved every 100 pages.

The study's Gürmar daily file (Datas/01_Food/Gurmar/gurmar_prices_YYYY-MM-DD.csv) has
only a header on 2026-12-02 and 12-03, so the newest file with rows is used
(grocery.latest_daily): 2026-11-30.

    python scrapers/gurmar_specs.py              # fetch new products and save
    python scrapers/gurmar_specs.py --limit 20   # fetch at most 20 pages (a test)
    python scrapers/gurmar_specs.py --refresh    # fetch the pages of known products again too
    python scrapers/gurmar_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/gurmar_specs.csv
"""

import argparse
import logging
import sys

import requests

import brands
import common
import grocery
import hakmar_specs

RETAILER = "Gurmar"
SITE_URL = "https://www.gurmar.com.tr"
SITEMAP = "https://gurmar.com.tr/sitemap.xml"
PAGE_DELAY = 1.0
# Loose fruit and vegetables are listed under the store's own name; they have no maker.
PRODUCE_BRAND = "gurmar"  # brands.fold(): the page writes "GÜRMAR"
PRODUCE_SECTION = "Meyve ve Sebze"

log = logging.getLogger("gurmar_specs")


def parse_page(response):
    if response.status_code == 404:
        return {"missing": True}
    product, crumbs = hakmar_specs.structured_data(response.text)
    if not product:
        return {"missing": True}
    return {"product": product, "crumbs": crumbs, "details": hakmar_specs.page_details(response.text),
            "fetched": common.today()}


def to_spec(name, pid, url, page):
    row = hakmar_specs.to_spec(name, pid, url, page["product"], page["crumbs"], page["details"], page["fetched"],
                               retailer=RETAILER)
    if brands.fold(row["brand"]) == PRODUCE_BRAND and row["category"].startswith(PRODUCE_SECTION):
        row["brand"] = ""  # loose produce carries the store's name, not a maker's
    return row


def report(daily):
    if not daily:
        log.error("no gurmar_prices_YYYY-MM-DD.csv with rows under %s (set INFLATION_DATAS)",
                  grocery.FOOD_DATAS / "Gurmar")
        return
    names = list(grocery.read_daily(daily[1]))
    linked, ambiguous, missing = grocery.name_join_report(RETAILER, names)
    log.info("%s: %d names, %d link to one id (%.1f%%), %d ambiguous, %d not in specs",
             daily[1].name, len(names), linked, 100 * linked / max(len(names), 1), ambiguous, len(missing))


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only report how the latest daily file links (no requests)")
    parser.add_argument("--limit", type=int, default=0, help="fetch at most this many product pages (0 = all)")
    parser.add_argument("--refresh", action="store_true", help="fetch the pages of products already in the file too")
    args = parser.parse_args()
    daily = grocery.latest_daily("Gurmar", "gurmar_prices")
    if args.check or not daily:
        report(daily)
        return
    tuik_codes = grocery.read_daily(daily[1])

    session = common.make_session({"Accept": "text/html,application/xhtml+xml"})
    try:
        links = hakmar_specs.product_links(session, SITEMAP, hakmar_specs.product_url_re(SITE_URL))
    except requests.RequestException as e:
        log.error("sitemap fetch failed: %s; specs not written", e)
        sys.exit(1)
    log.info("sitemap: %d products; %s: %d names", sum(len(v) for v in links.values()), daily[1].name, len(tuik_codes))

    known = set() if args.refresh else set(common.load_specs(grocery.specs_path(RETAILER)))
    todo, names, ambiguous, unknown = [], {}, 0, 0
    for name in tuik_codes:
        found = links.get(hakmar_specs.slug(name), set())
        if len(found) > 1:
            ambiguous += 1
        elif not found:
            unknown += 1
        else:
            product_id, url = next(iter(found))
            names[product_id] = (name, url)
            if product_id not in known:
                todo.append((product_id, url))
    log.info("%d names already in specs, %d to fetch, %d listed under two ids (skipped), %d not in the sitemap",
             len(names) - len(todo), len(todo), ambiguous, unknown)
    if args.limit:
        todo = todo[:args.limit]

    def save(pages):
        rows = [to_spec(names[pid][0], pid, names[pid][1], p) for pid, p in pages.items() if not p.get("missing")]
        return grocery.merge_and_save(RETAILER, rows, tuik_codes)

    fetched = grocery.fetch_pages(session, todo, parse_page, PAGE_DELAY, save, log)
    path, *_ = save(fetched)
    log.info("%s: %d pages read this run (%d without a product)", path, len(fetched),
             sum(1 for p in fetched.values() if p.get("missing")))
    report(daily)


if __name__ == "__main__":
    main()
