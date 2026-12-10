"""
Barcodes for Selçuk Ecza's medicines, from the store's medicine list ("İlaç fiyat ve barkod arama").

The inflation study's scraper reads this list but keeps only the name and the price, so the daily
files have no barcode. Each list row has the barcode, the name, the price and the maker; this script
reads every page of the list (30 rows a page, one page a second) and saves the rows in
data/health/clean/selcukecza_pages.json, the format of store_barcodes.py. Then it writes the spec
file again, which puts a barcode on each name with exactly one barcode in the list
(cosmetics_specs.page_barcodes()). Rows the study's scraper leaves out are left out here too:
a barcode with letters (test rows) and makers named "... URETILMEYEN" (no longer made).

    python scrapers/selcukecza_barcodes.py              # read the list, then write the spec file
    python scrapers/selcukecza_barcodes.py --apply-only # no requests: only write the spec file
"""

import argparse
import logging
import re
import sys
import time

import clean
import common
import store_barcodes

STORE = "SelcukEcza"
LIST_URL = "https://selcukecza.com.tr/sayfa/ilac-fiyat-ve-barkod-arama/ilac-ve-barkod-arama?sayfa={page}"
PAGE_SIZE = 30
MAX_PAGES = 2000
MAX_FAILS = 5
DELAY = 1.0

ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
CELL_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.IGNORECASE | re.DOTALL)

log = logging.getLogger("selcukecza_barcodes")


def parse_list(page_html, url):
    """({key: {'name', 'h1', 'barcode'}}, rows on the page before filtering) of one list page.
    The key is the page link with the barcode after '#', so every row has its own key."""
    rows, raw = {}, 0
    for row in ROW_RE.findall(page_html):
        cells = [store_barcodes.text(c) for c in CELL_RE.findall(row)]
        if len(cells) < 4 or not cells[0]:
            continue
        raw += 1
        code, name, maker = cells[0], cells[1], cells[3]
        if not code.isdigit() or "URETILMEYEN" in maker.upper():
            continue
        rows[f"{url}#{code}"] = {"name": name, "h1": "", "barcode": clean.barcode(code)}
    return rows, raw


def fetch_list():
    session = common.make_session()
    pages, fails = {}, 0
    for number in range(1, MAX_PAGES + 1):
        url = LIST_URL.format(page=number)
        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()
        except Exception as e:
            fails += 1
            log.warning("page %d: %s", number, e)
            if fails >= MAX_FAILS:
                log.error("%d failed pages in a row: stopping, the list is not saved", MAX_FAILS)
                return None
            time.sleep(DELAY * 5)
            continue
        fails = 0
        rows, raw = parse_list(response.text, url)
        pages.update(rows)
        if number % 20 == 0:
            log.info("list page %d: %d rows so far", number, len(pages))
        if raw < PAGE_SIZE:
            break
        time.sleep(DELAY)
    log.info("%s: %d list pages, %d rows, %d with a barcode", STORE, number, len(pages),
             sum(1 for p in pages.values() if p["barcode"]))
    return pages


def main():
    sys.stdout.reconfigure(errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    parser.add_argument("--apply-only", action="store_true", help="no requests: only write the spec file")
    args = parser.parse_args()
    if not args.apply_only:
        pages = fetch_list()
        if pages is None:
            sys.exit(1)
        store_barcodes.save_json(STORE, "pages", pages)
    store_barcodes.apply([STORE])


if __name__ == "__main__":
    main()
