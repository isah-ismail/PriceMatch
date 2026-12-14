"""
Cleaning rules shared by the tech and grocery spec files, and the re-clean command.

The rules for each kind of file live in their own module:
    clean_tech.py     tech files (data/tech/clean/): colours, model codes, capacity
    clean_grocery.py  grocery files (data/grocery/clean/): pack sizes, brands
This module holds what both use: the barcode check, listing_id and the
"not a product" patterns.

Every save runs the rules on every row (common.save_specs, grocery.merge_and_save),
and running them twice gives the same result.

Re-clean every spec file, tech and grocery, without scraping (no network):
    python scrapers/clean.py
"""

import html
import re
from collections import Counter

import brands

# Things a store sells that are not products. Matched on the folded name.
NOT_A_PRODUCT = [
    (re.compile(r"\bkargo bedeli\b"), "not_a_product: shipping fee"),
    (re.compile(r"\bodeme jetonu\b"), "not_a_product: payment token"),
    (re.compile(r"\b(garanti|hizmet) paketi\b"), "not_a_product: warranty or service package"),
    # Page text and campaign banners Avon's list picks up: "FİYAT", "Paylaş:", "%30'A VARAN İNDİRİM".
    (re.compile(r"^(fiyat|paylas:?|tum firsatlar|aktif kampanyalar|avon'un favorileri)$"
                r"|\bvaran indirim\b|%\d+ indirim$|\balisverise indirim\b|\bucretsiz kargo\b"),
     "not_a_product: page text or campaign banner"),
    # Madame Coco's gift cards: "HEDİYE KARTI - Ev 1.000 TL (E-posta ile Anında Teslimat)".
    (re.compile(r"^hediye karti\b"), "not_a_product: gift card"),
    # Product-card text some D&R files took for a name: "1 kişi favoriledi! Karl Marx Ast 699,00 TL",
    # "Elchin Safarli Ast Kargo Bedava Sepette 1.616,00 TL 1.516,00 TL".
    (re.compile(r"\bkisi favoriledi!|\bkargo bedava sepette\b"), "not_a_product: page text or campaign banner"),
    # A name cut into unreadable bytes: Hausmart's "Akfix FA013 Köpük 805 300mlLS\x02�\x08���" (2026-10-26).
    (re.compile(r"[�\x00-\x08\x0b\x0c\x0e-\x1f]"), "not_a_product: unreadable name"),
]

# EAN-8, UPC-A, EAN-13, GTIN-14. Used by tech and grocery files alike.
BARCODE_RE = re.compile(r"^(\d{8}|\d{12,14})$")


# HTML line-break and formatting tags some stores leave in names: Samsung's '990 EVO Plus ... SSD <br>'.
HTML_TAG_RE = re.compile(r"<\s*/?\s*(?:br|p|b|i|strong|span|div)\b[^>]*>", re.IGNORECASE)


def text(value):
    """HTML codes decoded, HTML tags removed and whitespace collapsed: 'G&#252;m&#252;ş <br> ' -> 'Gümüş'."""
    return " ".join(HTML_TAG_RE.sub(" ", html.unescape(value or "")).split())


CATEGORY_DEFAULTS = {
    "tech": "8",
    "cosmetics": "13",
    "health": "6",
    "hobby": "9",
    "pet": "9",
    "grocery": "1",
    "construction": "0",
    "homegoods": "0",
}
_PREFIXED_ID_RE = re.compile(r"^(\d+)-(.+)$")


def _strip_digits(value):
    s = (value or "").strip()
    if not s or not s.isdigit():
        return ""
    return s.lstrip("0") or "0"


def category_prefix(category_number="", sub_category_number="", default_cat="0"):
    """Build '<cat><subcat>' with leading zeros stripped: ('08', '081301') -> '881301'."""
    sub_raw = (sub_category_number or "").strip()
    sub = _strip_digits(sub_raw) or "0"
    cat = _strip_digits(category_number)
    if not cat:
        if sub_raw.isdigit() and sub != "0" and len(sub_raw) in (4, 7):
            cat = _strip_digits(sub_raw[:2]) or "0"
        elif sub != "0" and len(sub) >= 5:
            cat = sub[:2] if sub[:2] in ("10", "11", "12", "13") else sub[0]
        else:
            cat = _strip_digits(default_cat) or "0"
    return f"{cat}{sub}"


def prefixed_product_id(base_id, category_number="", sub_category_number="", default_cat="0"):
    """Prefix a store's unique base id with '<cat><subcat>-': ('1865279', '8', '0812002') -> '8812002-1865279'."""
    prefix = category_prefix(category_number, sub_category_number, default_cat=default_cat)
    return f"{prefix}-{base_id}"


def base_product_id(retailer_product_id):
    """Recover the base id from a prefixed retailer_product_id ('8812002-1865279' -> '1865279')."""
    pid = str(retailer_product_id or "")
    match = _PREFIXED_ID_RE.match(pid)
    return match.group(2) if match else pid


def listing_id(retailer, retailer_product_id):
    """'Pozitif', '8813101-17870' -> 'POZITIF-8813101-17870'."""
    return f"{brands.fold(retailer).upper().replace(' ', '')}-{retailer_product_id}"


def valid_check_digit(code):
    """GS1 check digit (EAN-8, UPC-A, EAN-13, GTIN-14): from the right, digits are weighted 3, 1, 3, ..."""
    digits = [int(c) for c in code]
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digits[:-1])))
    return (10 - total % 10) % 10 == digits[-1]


def in_store_number(code):
    """True for GS1's restricted-circulation ranges, which a store assigns itself (weighed
    produce "2910259000004", D&R's "2789788650987"): EAN-13 starting 2, 02 or 04, UPC-A
    starting 2 or 4, EAN-8 starting 0 or 2. The same number means another product elsewhere."""
    if len(code) == 14:
        code = code[1:]
    if len(code) == 13:
        return code[0] == "2" or code[:2] in ("02", "04")
    if len(code) == 12:
        return code[0] in "24"
    return len(code) == 8 and code[0] in "02"


def barcode(code):
    """code when it is a manufacturer barcode (8, 12, 13 or 14 digits with a valid check digit,
    outside the in-store ranges), else ''. Stores' own codes ("91562", produce PLUs like
    "1036223", weighed-goods labels like "2910259000004") do not match other stores.
    A 0-padded 13-digit UPC-A (e.g. MediaMarkt's "0195950627404") is normalized to its
    12-digit canonical form ("195950627404") so all stores match identically."""
    code = (code or "").strip()
    if not (BARCODE_RE.match(code) and valid_check_digit(code) and not in_store_number(code)):
        return ""
    if len(code) == 13 and code[0] == "0":
        return code[1:]
    return code


def not_a_product(name):
    """The NOT_A_PRODUCT reasons that match a name ([] for a product)."""
    folded = brands.fold(name)
    return [reason for pattern, reason in NOT_A_PRODUCT if pattern.search(folded)]


def main():
    # Imported here, not at the top: common and grocery import this module.
    import common
    import grocery

    for path in sorted(common.CLEAN_DIR.glob("*_specs.csv")):
        common.save_specs(path, common.load_specs(path).values())
        rows = list(common.load_specs(path).values())

        reasons = Counter(r for row in rows for r in row["quality_reason"].split("; ") if r)
        removed = sum(n for r, n in reasons.items() if r.startswith("model_code_removed"))
        excluded = {r: n for r, n in reasons.items() if r.startswith("not_a_product")}
        colors = [row for row in rows if row["color"]]
        grouped = sum(1 for row in colors if row["color_group"])

        print(f"tech/{path.name}: {len(rows)} rows, {sum(excluded.values())} excluded, "
              f"{removed} model codes removed, {grouped} of {len(colors)} colours grouped")
        for reason, n in sorted(excluded.items()):
            print(f"    {n:5d}  {reason}")

    for path in sorted(grocery.CLEAN_DIR.glob("*_specs.csv")):
        rows = grocery.reclean(path)
        excluded = sum(1 for row in rows if row["quality_status"] == "exclude")
        sized = sum(1 for row in rows if row["size"])
        branded = sum(1 for row in rows if row["brand"])
        print(f"grocery/{path.name}: {len(rows)} rows, {excluded} excluded, "
              f"{sized} with a size, {branded} with a brand")


if __name__ == "__main__":
    main()
