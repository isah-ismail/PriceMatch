"""
Cleaning and standardization rules for the grocery spec files (data/grocery/clean/).

grocery.merge_and_save() runs clean_row() on every row each time a file is saved.
Running the rules twice gives the same result. The rules both kinds of file
share (barcode, listing_id, not-a-product) are in clean.py; `python
scrapers/clean.py` re-cleans every file.

Pack size. Stores write sizes as they like ("1000 Gr", "1 kg", "1000gr", "0,5 Lt",
"6X200 ml", "12'li"). The size is read from the name and written one way:
    size        "500 g", "1.5 kg", "250 ml", "1.5 L", "6 x 200 ml", "12 adet"
    pack_count  how many pieces the name says the pack holds (6 for "6x200 ml",
                4 for "800 Gr 4'lü"); '' when it does not say
    amount      the pack's total in base_unit: "6x200 ml" -> 1200; "800 Gr 4'lü" -> 800
    base_unit   g, ml, adet or yaprak
amount and base_unit let prices be compared per kg or per litre across stores.
When a name gives several sizes the first is used: "Tat 1210 G (Ketçap 650 G-Mayonez
560 G)" -> 1210 g. For a set ("Ketçap 600 Gr + Mayonez 540 Gr") that is the first item.
A weight next to a piece count ("Pötibör 800 Gr 4'lü") is taken as the pack's total,
as most packs print it. Some names give one piece's weight instead ("Nescafe Gold 2 Gr
14 Lü"); amount is then one piece, and pack_count says how many there are, so check
small amounts with a pack_count before comparing prices per kg.

Brand. One spelling per brand (brands.canonical, brand_spelling.json). A brand written in
capitals (A101 writes them all so: "ÜLKER", "SOFFİO") takes the name's spelling when the
name has it, else title case ("ÜLKER" -> "Ülker", "KIWI" -> "Kiwi"), so it matches the other
stores. `python scrapers/brands.py` lists brands still written two ways across stores. HappyCenter gives some products a supplier code in capitals instead of the brand
(Falım gum under "DANDY", Pastavilla under "KARTAL"); at HappyCenter a capitalised brand
none of whose words appear in the name is left empty. Abbreviations such as "KOMILI YAG"
pass (Komili is in the name) and brand_spelling.json turns them into the brand. Mopaş's brand
field writes a dotless ı for i ("Molfıx", "Tchıbo", "Duru Baklıyat"); at Mopaş such a brand
takes the name's spelling ("Molfix"). Elsewhere ı is kept: Sarıyer's "Falım" is right.
"""

import json
import re

import brands
import clean

NUMBER = r"\d+(?:[.,]\d+)?"
# Unit -> (factor to the base unit, base unit). A lone "L" counts only in capitals:
# a lower-case "3l" in "Vivident 3l" is a piece count.
UNITS = {
    "kg": (1000, "g"), "kilo": (1000, "g"), "gr": (1, "g"), "gram": (1, "g"), "g": (1, "g"),
    "mg": (0.001, "g"), "lt": (1000, "ml"), "litre": (1000, "ml"), "l": (1000, "ml"),
    "ml": (1, "ml"), "cl": (10, "ml"), "cc": (1, "ml"),
}
UNIT = r"(kg|kilo|gram|gr|mg|g|litre|lt|ml|cl|cc|(?-i:L))"
END = r"(?![^\W\d_])"        # not followed by a letter: "5 granül" is not 5 g
# A whole number: not the "5" of "1.5" ("Kav.120 gr" is 120 g), nor the end of a range
# ("Yumurta (63-72G) 15Li": one egg's weight, not the pack's; "Levrek 300/400 Kg": one fish's
# weight class).
START = r"(?<!\d)(?<!\d[.,])(?<!\d-)(?<!\d/)"
MULTI_RE = re.compile(START + r"(\d+)\s*[x×*]\s*(" + NUMBER + r")\s*" + UNIT + END, re.IGNORECASE)
# The count after the size: "Dardanel 75 Gr X 4 lü"
MULTI_AFTER_RE = re.compile(START + "(" + NUMBER + r")\s*" + UNIT + r"\s*[x×*]\s*(\d+)(?!\d)", re.IGNORECASE)
MEASURE_RE = re.compile(START + "(" + NUMBER + r")\s*" + UNIT + END, re.IGNORECASE)
PIECES_RE = re.compile(START + r"(\d+)\s*['’]?\s*(?:li|lı|lu|lü)" + END, re.IGNORECASE)
COUNT_RE = re.compile(START + r"(\d+)\s*(adet|yaprak)" + END, re.IGNORECASE)

# Stores' words for "no brand": "MARKASIZ"; Migros's "Reyondan" ("from the aisle") and
# Sarıyer's "Manav" (greengrocer) and Çağrı's "Çağrı Manav" on unbranded produce.
NO_BRAND = {"markasiz", "reyondan", "manav", "cagri manav"}
BRAND_REMOVED_RE = re.compile(r"brand_removed \((.*)\)$")  # always the last reason


def number(text):
    return float(text.replace(",", "."))


def show(value):
    """1.5 -> '1.5', 200.0 -> '200'."""
    return f"{value:.3f}".rstrip("0").rstrip(".")


def show_size(amount, base):
    """(1500, 'g') -> '1.5 kg'; (250, 'ml') -> '250 ml'; (1000, 'ml') -> '1 L'."""
    if base == "g":
        return f"{show(amount / 1000)} kg" if amount >= 1000 else f"{show(amount)} g"
    if base == "ml":
        return f"{show(amount / 1000)} L" if amount >= 1000 else f"{show(amount)} ml"
    return f"{show(amount)} {base}"


def unit_key(unit):
    """A unit as UNITS writes it: 'LİTRE' -> 'litre' (a plain lower() gives 'li̇tre', with a dot)."""
    return unit.replace("İ", "i").replace("I", "i").lower()


def pack_size(name):
    """The pack size a name gives: {"size", "pack_count", "amount", "base_unit"}.

    'Pınar Süt 1 Lt' -> 1 L / '' / 1000 / ml;  'Sütaş Ayran 6X200 ml' -> 6 x 200 ml / 6 / 1200 / ml;
    'Ülker Pötibör 800 Gr 4'lü' -> 800 g / 4 / 800 / g;  'Peçete 100'lü' -> 100 adet / 100 / 100 / adet.
    All empty when the name gives no size."""
    name = name or ""
    multi, measure = MULTI_RE.search(name), MEASURE_RE.search(name)
    after = MULTI_AFTER_RE.search(name)
    pieces = PIECES_RE.search(name)
    if after and measure and after.start() == measure.start():
        count, each_text, unit = int(after.group(3)), after.group(1), after.group(2)
    elif multi and (not measure or multi.start() <= measure.start()):
        count, each_text, unit = int(multi.group(1)), multi.group(2), multi.group(3)
    else:
        count = None
    if count:
        factor, base = UNITS[unit_key(unit)]
        each = number(each_text) * factor
        return {"size": f"{count} x {show_size(each, base)}", "pack_count": str(count),
                "amount": show(each * count), "base_unit": base}
    if measure:
        factor, base = UNITS[unit_key(measure.group(2))]
        amount = number(measure.group(1)) * factor
        return {"size": show_size(amount, base), "pack_count": pieces.group(1) if pieces else "",
                "amount": show(amount), "base_unit": base}
    count = COUNT_RE.search(name)
    if count or pieces:
        n, base = (count.group(1), count.group(2).lower()) if count else (pieces.group(1), "adet")
        return {"size": f"{int(n)} {base}", "pack_count": str(int(n)), "amount": str(int(n)), "base_unit": base}
    return {"size": "", "pack_count": "", "amount": "", "base_unit": ""}


def brand_as_named(brand, name, anywhere=False):
    """A brand written the way the product name writes it: ('CAYKUR', 'Çaykur Filiz Çay
    1000 gr') -> 'Çaykur'; ('ULKER', 'Ülker Halley') -> 'Ülker'. With anywhere, the brand may
    stand later in the name ('Tadelle' in 'Sütlü Tadelle 30 G'). The brand as given when the
    name does not have it."""
    key = brands.key(brand or "")
    words = (name or "").split()
    for start in range(len(words) if anywhere else 1):
        for n in range(1, min(len(words) - start, 4) + 1):
            if key and brands.key(" ".join(words[start:start + n])) == key:
                return " ".join(words[start:start + n])
    return brand or ""


def title(text):
    """'HAS CEVHER' -> 'Has Cevher'; 'ALGİDA' -> 'Algida'. A capital I becomes a dotted i:
    brands the name does not spell out are mostly foreign ('KIWI' -> 'Kiwi', not 'Kıwı')."""
    def word(w):
        low = w.replace("İ", "i").replace("I", "i").lower()
        return low[:1].upper().replace("I", "İ") + low[1:] if low else w
    return " ".join(word(w) for w in text.split())


def is_capitalised(brand):
    """'ÜLKER', 'HAS CEVHER': written in capitals, with at least one real word (not 'EV', 'HP', 'E.S.T')."""
    return brand == brand.upper() and any(len(w) > 2 for w in re.findall(r"[a-z0-9]+", brands.fold(brand)))


def supplier_code(brand, name):
    """True for a capitalised brand none of whose words appear in the name and that is not the
    name's initials: HappyCenter's "DANDY" on Falım gum; not "AOÇ" (Atatürk Orman Çiftliği)."""
    words = [w for w in re.findall(r"[a-z0-9]+", brands.fold(brand)) if len(w) > 2]
    name_words = re.findall(r"[a-z0-9]+", brands.fold(name))
    initials = "".join(w[0] for w in name_words)
    return not any(w in name_words for w in words) and not initials.startswith(brands.key(brand))


def clean_brand(brand, name, retailer=""):
    """One spelling per brand. '' for "no brand", and for HappyCenter's supplier codes. A brand
    written in capitals (A101: 'ÜLKER', 'SOFFİO') takes the name's spelling when the name has
    it ('Soffio Pure Touch ...' -> 'Soffio'), else title case ('ÜLKER' -> 'Ülker')."""
    brand = clean.text(brand)
    if brands.fold(brand) in NO_BRAND:
        return ""
    if retailer == "HappyCenter" and is_capitalised(brand) and supplier_code(brand, name):
        return ""
    if retailer == "Mopas" and "ı" in brand:
        # Mopaş's brand field writes a dotless ı for i ("Molfıx", "Tchıbo"); its names do not.
        named = brand_as_named(brand, name, anywhere=True)
        if "ı" not in named and not is_capitalised(named):
            brand = named
    spelled = brands.canonical(brand)
    if spelled == brand and is_capitalised(brand):
        named = brand_as_named(brand, name, anywhere=True)
        spelled = brands.canonical(named if named != brand and not is_capitalised(named) else title(brand))
    return spelled


def full_name(row):
    """The name the size is read from. It is `name`, except where `name` (as the daily file
    writes it) is not the product's own name: the store's listing cuts long names short
    ("... Kedi Maması 1,4..") and keeps the whole name in attributes["full_name"] (Şehzade),
    or the store adds its sale unit to every name ("... Bebek Bezi 38'li 1 Adet") and the
    name without it is in attributes["size_name"] (Mopaş)."""
    attributes = row.get("attributes")
    if isinstance(attributes, str) and ('"full_name"' in attributes or '"size_name"' in attributes):
        try:
            attributes = json.loads(attributes)
        except ValueError:
            attributes = {}
    whole = (attributes.get("size_name") or attributes.get("full_name")) if isinstance(attributes, dict) else ""
    return " ".join((whole or row["name"] or "").split())


def clean_row(row):
    row["listing_id"] = clean.listing_id(row["retailer"], row["retailer_product_id"])
    # Whitespace only: the name is the join key with the daily files, which write it this way.
    row["name"] = " ".join((row["name"] or "").split())

    # A removed brand is kept in quality_reason, so re-cleaning (with changed rules) finds it again.
    removed = BRAND_REMOVED_RE.search(row["quality_reason"])
    given = row["brand"] or (removed.group(1) if removed else "")
    row["brand"] = clean_brand(given, row["name"], row["retailer"])
    reasons = [f"brand_removed ({given})"] if given and not row["brand"] else []

    row["barcode"] = clean.barcode(row["barcode"])
    whole = full_name(row)
    row.update(pack_size(whole))
    excluded = clean.not_a_product(whole)
    row["quality_status"] = "exclude" if excluded else "ok"
    row["quality_reason"] = "; ".join(excluded + reasons)
    return row
