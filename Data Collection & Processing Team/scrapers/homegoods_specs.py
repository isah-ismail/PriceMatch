"""
Spec files for the home goods stores (ev eşyası: furniture, textiles, kitchenware, appliances), from
the inflation study's daily files only (no requests), the same way as the cosmetics stores (see
cosmetics_specs.py).

Stores: Bellona, Chakra, English Home, IKEA, İstikbal, Karaca, LCW Home, Madame Coco, MediaMarkt,
OnlineKombi, Tchibo, Vestel, Vivense and Jysk, read from
<INFLATION_DATAS>/05_Furnishings/HomeGoods/<Store>/. Their daily files have only the name, price
and TÜİK codes, so a product's id is its name as a slug and a price joins through the name.
Stores that sell only their own brand get it as the brand (IKEA's names start with the product
line, "SPRUTTIG giysi askısı"); at the others the brand is a known brand at the start of the
name (known_brands(): the other categories' brands and HOME_BRANDS), not one learned from the names.
Armut (same folder) is left out: it lists service offers ("Çamaşır makinesi tamiri | İstanbul"),
not products. LCW Home's first files (lcwhome_<date>.csv, 2026-05-11 to 05-24) are not read; the
later ones are named "lcw_home - <date>.csv".

Run: python scrapers/homegoods_specs.py           (all stores)
     python scrapers/homegoods_specs.py Ikea      (one store)

Output: data/homegoods/clean/<store>_specs.csv; the latest daily file is copied to
data/homegoods/raw/<store>_<date>.csv.
"""

import csv
import sys
from collections import Counter

import brands
import common
import cosmetics_specs

FOLDER = "05_Furnishings/HomeGoods"
# Home goods brands that no other category sells (checked by hand on the names).
HOME_BRANDS = [
    "Karaca", "English Home", "Mudo Home", "Emsan", "Bella Maison", "Koza", "Minar", "The Mia", "Bambum",
    "Jumbo", "Kaşmir", "Berghoff", "KitchenAid", "Fissler", "Baci Milano", "3rd Culture", "Dreame", "Smeg",
    "Brita", "Nespresso", "Victorinox", "Demirdöküm", "Protherm", "Altus", "Profilo", "Grundig", "LG",
    "Siemens", "Gree", "Daikin", "Baymak", "Electrolux", "Kenwood", "Korkmaz", "Hisar", "Paşabahçe",
    "Schafer", "Tefal", "Arzum", "Fakir", "Sinbo", "Kütahya Porselen", "Porland", "Bernardo", "Taç",
    "Özdilek", "Yataş", "Doğtaş", "Kelebek", "Enza Home", "Weltew", "Adore", "Lucky Art", "Homend", "Rice",
    "Sancak Ofis", "Özcan Aydınlatma",
]
MIN_PRODUCTS = 3  # a brand from another category counts when it has this many products there
# Brands of other categories that home goods names use as series or product words ("Luna Baza",
# "Golden Royal Tepsi", "Kale Yüklüklü Gardırop", "Deluxe Pamuklu Havlu"); folded.
NOT_HOME_BRANDS = {
    "garden", "golden", "gold", "essence", "aqua", "fresh", "glow", "simple", "animal", "yesil", "inci",
    "lina", "vera", "pastel", "luna", "alaska", "bahar", "ege", "nora", "dolce", "lotus", "atlas", "alfa",
    "mila", "flora", "happy", "sandy", "deluxe", "kale", "punto", "venus", "tetra", "apple", "lara", "king",
    "boss", "made", "fly", "mars", "leo", "elegance", "space", "sun", "pixel", "mega", "osaka", "kristal",
    "master", "best", "delta",
}


def known_brands():
    """Brands of the tech and hardware store spec files (MIN_PRODUCTS or more products: Bosch,
    Philips, Samsung), HOME_BRANDS and the one-brand stores' own brands. Grocery and cosmetics
    brands are left out: their names (Eti, Golden, Fresh) start home goods names as plain words.
    Home goods names often start with a series name that several stores share ("Luna Baza",
    "Pure Pamuk Nevresim"), so a brand is not learned from the names as at the other stores."""
    counts = Counter()
    for path in [*common.DATA_DIR.glob("tech/clean/*_specs.csv"), *common.DATA_DIR.glob("construction/clean/*_specs.csv")]:
        with open(path, newline="", encoding="utf-8-sig") as f:
            counts.update(row["brand"] for row in csv.DictReader(f) if row.get("brand"))
    known = {b for b, n in counts.items() if n >= MIN_PRODUCTS}
    known |= set(HOME_BRANDS) | set(HOMEGOODS.store_brand.values())
    return {b for b in known if brands.fold(b) not in NOT_HOME_BRANDS}
HOMEGOODS = cosmetics_specs.Category("homegoods", {
    "Bellona": (f"{FOLDER}/Bellona", "Bellona", "bellona"),
    "Chakra": (f"{FOLDER}/Chakra", "chakra_all_categories", "chakra"),
    "EnglishHome": (f"{FOLDER}/EnglishHome", "englishhome"),
    "Ikea": (f"{FOLDER}/Ikea", "ikea"),
    "Istikbal": (f"{FOLDER}/Istikbal", "istikbal"),
    "Karaca": (f"{FOLDER}/Karaca", "karaca"),
    "LCWHome": (f"{FOLDER}/LCW Home", "lcw_home - {date}", "lcwhome"),
    "MadameCoco": (f"{FOLDER}/MadameCoco", "madamecoco"),
    "MediaMarkt": (f"{FOLDER}/MediaMarkt", "mediamarkt"),
    "OnlineKombi": (f"{FOLDER}/OnlineKombi", "onlinekombi"),
    "Tchibo": (f"{FOLDER}/Tchibo", "tchibo_ev_yasam", "tchibo"),
    "Vestel": (f"{FOLDER}/Vestel", "vestel"),
    "Vivense": (f"{FOLDER}/Vivense", "vivense"),
    "Jysk": (f"{FOLDER}/jysk", "jysk_prices", "jysk"),
}, store_brand={
    "Bellona": "Bellona", "Chakra": "Chakra", "Ikea": "IKEA", "Istikbal": "İstikbal",
    "LCWHome": "LCW Home", "MadameCoco": "Madame Coco", "Tchibo": "Tchibo", "Vestel": "Vestel",
    "Jysk": "Jysk",
}, known_brands=known_brands)

if __name__ == "__main__":
    cosmetics_specs.run(HOMEGOODS, sys.argv[1:])
