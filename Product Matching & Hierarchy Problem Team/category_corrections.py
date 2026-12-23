"""Find products filed under the wrong site category and say where they belong.

Groceries on the site are split by the TÜİK code that comes with each product from the
inflation study's daily files: codes starting 011 are Food, 012 are Non-alcoholic Beverages.
The study gives those codes by keyword, so "Açık Kahve" hair dye gets the coffee code,
a "Su Tabancası" water gun the water code and Gofrik wafers (brand Kahve Dünyası) coffee.

This script checks every beverage-coded product against what the store itself says it is
(its category path) and its name, and writes one row per wrongly filed listing:

    data/results/generic/category_corrections.csv

status "fix"           the store's category clearly names another site category
status "check_by_hand" the store's category is too general to decide; nothing is guessed
"""

import csv
import glob
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "Data Collection & Processing Team", "data")
OUT = os.path.join(HERE, "data", "results", "generic", "category_corrections.csv")

BEVERAGES = "Groceries > Non-alcoholic Beverages"

# The store files it under drinks: the beverage code is right.
DRINK_CATEGORY = re.compile(r"içece|icece|\bsu\b|sular|suyu|soda|gazoz|kola|cola\b|çay|\bcay\b|kahve|hakve|"
                            r"coffee|tonik|limonata|ayran|kefir|şalgam|nektar|enerji|boza|salep")
# The store filed it oddly, but the name plainly says it is a drink (Nilky drink under "Long-life milk").
DRINK_NAME = re.compile(r"içece|ıcece|mocha|latte|boza|(ça|ca)yı\b(?!\s*yağ)|ıhlamur (yaprak|çiçek)\b|salep|şalgam|suyu|limonata|ayran|kefir|gazoz|soda\b|kola\b|"
                        r"kapsül kahve|türk kahvesi|hazır kahve|filtre kahve|\bçay \d|poşet çay")

# Names that say plainly what the product is, whatever shelf the store put it on.
NAME_TARGETS = [
    ("Groceries > Food", r"ülker pastil|gofret|gofrik|tambol|yumuşak şeker|jelibon|lokum|bisküvi|"
                         r"activia|probiyotik|börek|\bmama\b|tahıllı"),
    ("Health > Medicines & Health Products", r"pastil.*(vitamin|çinko|ekinezya)|(vitamin|çinko|ekinezya).*pastil|"
                                             r"yara ?band|multivitamin|tablet\b"),
    ("Personal Care & Other Services > Beauty & Personal Care", r"baby turco"),
    ("Home & Living", r"ayakkabı|ayak\.? ?boya|süet|nubuk|s[iı]til|likit boya|herevin|mikser|süpürge|"
                      r"su torbası|su pompası|su ısıtıcı"),
    ("Sports, Recreation & Culture > Pets & Garden", r"tohum"),
]

# Store category words -> where the product belongs on the site. Checked in this order.
TARGETS = [
    ("Groceries > Food", r"pastil|gofret|wafer|çikolata|şeker|sakız|jelibon|draje|lokum|bisküvi|kek\b|"
                         r"cips|atıştırmalık|kuruyemiş|helva|tatlı|bebeto"),
    ("Personal Care & Other Services > Beauty & Personal Care > Personal Care Appliances", r"elektrikli kişisel bakım"),
    ("Personal Care & Other Services > Beauty & Personal Care", r"kozmetik|kişisel bakım|cilt|saç|makyaj|ruj|yüz|dudak|göz kalemi|"
                                              r"vücut|şampuan|diş|ağız bakımı|hijyenik|bebek bezi|bebek bakım|"
                                              r"bebek banyo|loreal|traş|kaş|boya"),
    ("Health > Medicines & Health Products", r"sağlık|yara bandı|takviye|besin destek|propolis|apiterapi"),
    ("Sports, Recreation & Culture > Pets & Garden", r"\bkedi\b|köpek|pet shop|bahçe"),
    ("Sports, Recreation & Culture > Recreational Goods", r"oyuncak|deniz malzeme"),
    ("Sports, Recreation & Culture > Books & Stationery", r"kırtasiye"),
    ("Electronics & Communication", r"ses & görüntü|telefon aksesuar"),
    ("Fashion > Clothing", r"giyim"),
    ("Home & Living", r"züccaciye|ev eşya|ev gereç|mutfak|ev aletleri|süzgeç|sürahi|sofra|servis malzeme|"
                      r"çamaşır|deterjan|leke|kağıt havlu|ev düzenleme|hırdavat|ayakkabı|kar küresi|panduf|"
                      r"yıkama"),
    ("Groceries > Food", r"süt|yoğurt|krema|makarna|erişte|bulgur|buğday|un\b|ekmek|börek|unlu mamul|fırın|"
                         r"çorba|sos|salça|konserve|bal\b|reçel|marmelat|tahin|tuz|baharat|harç|kabartma|"
                         r"vanilya|pasta yardımcı|meze|sebze|meyve|fasülye|barbunya|gevrek|müsli|mama|"
                         r"beslenme|glutensiz|hazır yemek"),
]


def lower_tr(text):
    """Turkish lower case: 'İçecek' -> 'içecek' (Python's lower() would add a dot to the i)."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def site_target(category, name):
    for target, words in NAME_TARGETS:
        if re.search(words, name):
            return target
    for target, words in TARGETS:
        if re.search(words, category):
            return target
    return ""


def main():
    rows = []
    for path in sorted(glob.glob(os.path.join(DATA, "*", "clean", "*_specs.csv"))):
        with open(path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("quality_status") != "ok" or not r.get("tuik_code", "").startswith("012"):
                    continue
                category, name = lower_tr(r["category"]), lower_tr(r["name"])
                if DRINK_CATEGORY.search(category) or DRINK_NAME.search(name):
                    continue
                target = site_target(category, name)
                rows.append({
                    "listing_id": r["listing_id"], "retailer": r["retailer"],
                    "retailer_product_id": r["retailer_product_id"], "barcode": r.get("barcode", ""),
                    "name": r["name"], "store_category": r["category"], "tuik_code": r["tuik_code"],
                    "current_site_category": BEVERAGES, "suggested_site_category": target,
                    "status": "fix" if target else "check_by_hand",
                    "reason": (f"the store files it under '{r['category']}', not a drink; the TÜİK code "
                               f"{r['tuik_code']} came from a keyword in the name") if target else
                              f"beverage code but the store category '{r['category']}' is too general to decide",
                })
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    fixes = sum(r["status"] == "fix" for r in rows)
    print(f"{len(rows)} listings filed as beverages that are not: {fixes} fix, {len(rows) - fixes} check_by_hand")
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
