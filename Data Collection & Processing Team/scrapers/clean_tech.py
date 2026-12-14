"""
Cleaning and standardization rules for the tech spec files (data/tech/clean/).

common.save_specs() runs clean_row() on every row each time a file is saved.
Running the rules twice gives the same result. The rules both kinds of file
share (barcode, listing_id, not-a-product) are in clean.py; `python
scrapers/clean.py` re-cleans every file.
"""

import re

import brands
import clean

# A manufacturer part number: capital letters, digits and . / - ("MG8Q4TU/A").
# Store codes such as "Kargo-Bedeli-2" or "PT-Jeton" fail it.
PART_NUMBER_RE = re.compile(r"[A-Z0-9][A-Z0-9./-]*")

# A removed code is kept in quality_reason, so re-cleaning finds it again.
REMOVED_RE = re.compile(r"model_code_removed \((.*)\)$")  # always the last reason; greedy: codes can contain ")"

# (standard colour, words that mean it). A word matches the start of a word in
# the colour name, so "mavi" finds "Gece Mavisi". The first match wins.
COLOR_GROUPS = [
    ("Mavi", ["mavi", "lacivert", "blue", "iceblue", "navy", "abis", "gokyuzu", "turkuaz",
              "indigo", "sapphire", "kot", "yaban mersini", "aqua"]),
    ("Yeşil", ["yesil", "green", "mint", "ada cayi", "adacayi", "haki", "khaki", "volt", "nane"]),
    ("Kırmızı", ["kirmizi", "red", "bordo", "sarap"]),
    ("Pembe", ["pembe", "pink", "rose", "rosa", "fusya", "guava", "greyfurt", "macenta", "magenta",
               "pudra", "gul rengi"]),
    ("Mor", ["mor", "purple", "violet", "lila", "lavanta", "eflatun", "murdum"]),
    ("Turuncu", ["turuncu", "orange", "mercan", "kiremit"]),
    ("Sarı", ["sari", "yellow", "hardal"]),
    ("Kahverengi", ["kahverengi", "brown", "taba", "camel", "bronz", "tik", "bakir", "ahsap", "ceviz"]),
    ("Bej", ["bej", "beige", "greige", "krem", "kum", "fildisi"]),
    ("Altın", ["altin", "gold", "sampanya"]),
    ("Gümüş", ["gumus", "silver", "inoks", "inox"]),
    ("Siyah", ["siyah", "simsiyah", "black", "gece yarisi", "midnight", "ebony"]),
    ("Beyaz", ["beyaz", "white", "yildiz isigi", "starlight"]),
    ("Gri", ["gri", "gray", "grey", "graphite", "antrasit", "grafit", "titanyum", "naturel", "fume"]),
    ("Şeffaf", ["seffaf", "transparent", "renksiz"]),
    ("Çok Renkli", ["gokkusagi", "renkli"]),
]

# Values stores put in the colour field that are not colours: clothing sizes and the
# console an accessory fits (D&R: "Playstation 5", "NS2"). Matched on the folded value.
NOT_A_COLOR_RE = re.compile(r"(x{0,3}s|m|x{0,3}l|\d?xl|playstation \d|ps\d|ns\d?|xbox.*|nintendo.*|switch.*)")

CELL_RE = re.compile(r"\bCell\b")                            # "Wi-Fi + Cell"
BTU_RE = re.compile(r"(\d[\d.,]*)\s*btu\S*", re.IGNORECASE)  # "24.000 Btu/Saat"
MAH_RE = re.compile(r"(\d[\d.,]*)\s*mah\b", re.IGNORECASE)   # "10.000mAh", "1200 mAh"
THOUSANDS_RE = re.compile(r"[.,](?=\d{3}(?!\d))")            # the dot of "10.000"
UNIT_SPACE_RE = re.compile(r"(\d)(kg|L)\b")                  # "530L" -> "530 L"
SIZE_PLACEHOLDER_RE = re.compile(r'\{size\}"?\s*', re.IGNORECASE)  # Samsung: '{size}" Crystal UHD ...'
TRAILING_GHZ_RE = re.compile(r"(?:[\s/,-]+\d+(?:[.,]\d+)?\s*ghz)+[\s/,-]*$", re.IGNORECASE)
BRAND_TYPOS = {"xiaomi": ("xaomi", "xiami"), "huawei": ("huavei",), "samsung": ("samsun",), "apple": ("aple",)}

# Free-text fields that can hold HTML codes ("G&#252;m&#252;ş").
TEXT_FIELDS = ["name", "brand", "color", "family", "category", "processor", "connectivity", "capacity"]


def color_group(color):
    """'Gece Mavisi' -> 'Mavi'; '' when no group matches."""
    words = " " + brands.fold(color)
    for group, keywords in COLOR_GROUPS:
        if any(" " + keyword in words for keyword in keywords):
            return group
    return ""


def standard_capacity(text):
    """'24.000 Btu/Saat' / '24,000 BTU/hr' -> '24000 BTU'; '10.000mAh' -> '10000 mAh';
    '530L' -> '530 L'."""
    text = BTU_RE.sub(lambda m: re.sub(r"[.,]", "", m.group(1)) + " BTU", text)
    text = MAH_RE.sub(lambda m: THOUSANDS_RE.sub("", m.group(1)) + " mAh", text)
    return UNIT_SPACE_RE.sub(r"\1 \2", text)


def standard_color(color):
    """The colour as given, or '' when it is not a colour ('XL', 'Playstation 5')."""
    return "" if NOT_A_COLOR_RE.fullmatch(brands.fold(color)) else color


def standard_family(family, brand, screen_size):
    """Samsung's unfilled '{size}"' takes the screen size ('{size}" QLED' -> '65" QLED', or
    'QLED' without one); strip leading brand prefix/typos ('XIAOMI Pad 7' -> 'Pad 7',
    'Xaomi Redmi Pad 2 Pro' -> 'Redmi Pad 2 Pro') and trailing clock-speed noise ('Redmi Pad 2 2Ghz'
    -> 'Redmi Pad 2'); a family that only repeats the brand (Vatan: 'ASUS') is ''."""
    family = SIZE_PLACEHOLDER_RE.sub(f'{screen_size}" ' if screen_size else "", family).strip()
    if brand and family:
        folded_brand = brands.fold(brand)
        prefixes = [folded_brand, *BRAND_TYPOS.get(folded_brand, ())]
        folded_fam = brands.fold(family)
        for prefix in prefixes:
            if prefix and folded_fam.startswith(prefix) and len(folded_fam) > len(prefix):
                sep = folded_fam[len(prefix)]
                if sep in " -/:":
                    # Strip leading word(s) matching the brand prefix (preserving original case of remainder)
                    n_words = len(prefix.split())
                    words = family.split(None, n_words)
                    if len(words) > n_words:
                        rest = words[-1].lstrip(" -/:").strip()
                        if rest:
                            family = rest
                            break
    family = TRAILING_GHZ_RE.sub("", family).strip(" /,-")
    return "" if family and brands.key(family) == brands.key(brand) else family


def clean_row(row):
    # Cleaning
    for field in TEXT_FIELDS:
        row[field] = clean.text(row[field])
    row["listing_id"] = clean.listing_id(row["retailer"], row["retailer_product_id"])
    row["brand"] = brands.canonical(row["brand"])
    # A store's own code in place of a barcode is dropped here; the raw value stays in attributes.
    row["barcode"] = clean.barcode(row.get("barcode"))

    # Standardization
    row["color"] = standard_color(row["color"])
    row["color_group"] = color_group(row["color"])
    row["family"] = standard_family(row["family"], row["brand"], row["screen_size_in"])
    row["connectivity"] = CELL_RE.sub("Cellular", row["connectivity"])
    row["capacity"] = standard_capacity(row["capacity"])

    # Model code: keep only real part numbers
    reasons = []
    removed = REMOVED_RE.search(row["quality_reason"])
    code = row["model_code"] or (removed.group(1) if removed else "")
    if code and not PART_NUMBER_RE.fullmatch(code):
        reasons.append(f"model_code_removed ({code})")
        code = ""
    row["model_code"] = code

    # Not a product
    excluded = clean.not_a_product(row["name"])
    row["quality_status"] = "exclude" if excluded else "ok"
    row["quality_reason"] = "; ".join(excluded + reasons)
    return row
