"""
One spelling per brand.

Stores write the same brand differently ("APPLE", "Apple", "Beats Electronics",
"Beats"). To a database those are different words, so a brand filter would miss
products. canonical() gives every brand one spelling, from brand_spelling.json.
Brands that are not in the list are kept as written.

Adapted from the grocery brand code in cimri-akakce-team1 (brands.py, itself
adapted from Esra's grocery catalogue). The grocery brand finder and the grocery
catalog lookup are left out: electronics brands come from the store (Pozitif,
Samsung) or from name_parser (Beymen).
"""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

SPELLING_FILE = Path(__file__).resolve().parent / "brand_spelling.json"


def fold(text):
    """Turkish-aware lower case folded to ASCII: 'İthal Süt' -> 'ithal sut'."""
    text = text.replace("I", "ı").replace("İ", "i").lower()
    text = text.translate(str.maketrans("ığüşöç", "igusoc"))
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c))


def key(text):
    """fold() without spaces and punctuation: 'Dr. Oetker', 'Dr.Oetker', 'DR OETKER' -> 'droetker'."""
    return re.sub(r"[^a-z0-9]", "", fold(text))


@lru_cache(maxsize=1)
def spellings():
    """{folded brand: the one spelling}"""
    return json.loads(SPELLING_FILE.read_text(encoding="utf-8"))["spelling"]


@lru_cache(maxsize=1)
def spellings_by_key():
    """{key(): the one spelling}, for brands written with other spaces or punctuation."""
    return {key(k): v for k, v in spellings().items()}


def canonical(brand):
    """One spelling for a brand: 'APPLE', 'Apple' -> 'Apple'; 'Beats Electronics' -> 'Beats';
    'Dr.Oetker', 'Dr Oetker' -> 'Dr. Oetker'. Brands not in the list are kept as written.

    A stray combining dot ('Sabri̇', from upper-casing 'İ' on some sites) is removed."""
    brand = " ".join((brand or "").replace("̇", "").split())
    if not brand:
        return ""
    return spellings().get(fold(brand)) or spellings_by_key().get(key(brand)) or brand


def main():
    """List brands the spec files still write in more than one way (ignoring case, spaces,
    punctuation and Turkish letters), most products first, with the stores that use each
    spelling. Add the right one to brand_spelling.json and run `python scrapers/clean.py`."""
    import csv
    import sys
    from collections import Counter, defaultdict

    sys.stdout.reconfigure(errors="replace")
    data = SPELLING_FILE.parents[1] / "data"
    groups = defaultdict(lambda: defaultdict(Counter))  # key -> spelling -> store -> products
    for path in sorted(data.glob("*/clean/*_specs.csv")):
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("brand"):
                    groups[key(row["brand"])][row["brand"]][row["retailer"]] += 1
    found = [(k, spelled) for k, spelled in groups.items() if len(spelled) > 1]
    found.sort(key=lambda item: -sum(sum(s.values()) for s in item[1].values()))
    for k, spelled in found:
        usage = "; ".join(f"{s!r}: " + ", ".join(f"{store} {n}" for store, n in stores.most_common())
                          for s, stores in sorted(spelled.items(), key=lambda kv: -sum(kv[1].values())))
        print(f"{fold(max(spelled, key=lambda s: sum(spelled[s].values())))!r:28} {usage}")
    print(f"{len(found)} brands written in more than one way")


if __name__ == "__main__":
    main()
