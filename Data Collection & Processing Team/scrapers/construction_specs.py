"""
Spec files for the hardware and DIY stores (yapı market), from the inflation study's daily files
only (no requests), the same way as the cosmetics stores (see cosmetics_specs.py).

Stores: Bauhaus, Koçtaş, Nalburcuk, Afeks, Yapimaks, Nalburtek, Nalburadam, SanatYapi, LoyaMakina,
TasciYapi, Ereyon, HanCivata, Yapiyoz, FiltasYapi and Hausmart, read from
<INFLATION_DATAS>/05_Furnishings/ConstructionSuppliesMarkets/<Store>/. Daily files start
with the name, price and TÜİK codes. Bauhaus also exports sku, product_url and image_url.
PriceMatch uses a slug for its ID and joins on the name. The brand is read from the start of the name, learned from these stores' names.
Yapimaks (2026-12-04.csv), Ereyon (2026-12-04_Ereyonprices.csv) and FiltasYapi
(FiltaşYapı_2026-12-04.csv) name their files differently; their copy in raw/ is named
<store>_<date>.csv like the others.

Run: python scrapers/construction_specs.py           (all stores)
     python scrapers/construction_specs.py Koctas    (one store)

Output: data/construction/clean/<store>_specs.csv; the latest daily file is copied to
data/construction/raw/.
"""

import sys

import cosmetics_specs

FOLDER = "05_Furnishings/ConstructionSuppliesMarkets"
CONSTRUCTION = cosmetics_specs.Category("construction", {
    "Bauhaus": (f"{FOLDER}/Bauhaus", "bauhaus"),
    "Koctas": (f"{FOLDER}/Koctas", "koctas"),
    "Nalburcuk": (f"{FOLDER}/Nalburcuk", "nalburcuk"),
    "Afeks": (f"{FOLDER}/AfeksYapiMarket", "afeks"),
    "Yapimaks": (f"{FOLDER}/yapimaks", "{date}", "yapimaks"),
    "Nalburtek": (f"{FOLDER}/Nalburtek", "Nalburtek_Products"),
    "Nalburadam": (f"{FOLDER}/Nalburadam", "nalburadam"),
    "SanatYapi": (f"{FOLDER}/SanatYapiOnline", "sanatyapionline"),
    "LoyaMakina": (f"{FOLDER}/LoyaMakina", "loya_urunler"),
    "TasciYapi": (f"{FOLDER}/TasciYapiMarket", "tasciyapi_products"),
    "Ereyon": (f"{FOLDER}/Ereyon", "{date}_Ereyonprices", "ereyon"),
    "HanCivata": (f"{FOLDER}/HanCivata", "han_civata"),
    "Yapiyoz": (f"{FOLDER}/Yapıyoz", "yapiyoz"),
    "FiltasYapi": (f"{FOLDER}/FiltasYapi", "FiltaşYapı", "filtasyapi"),
    "Hausmart": (f"{FOLDER}/Hausmart", "hausmart"),
}, not_brands={
    # Product words that start names at two or more stores but are no brand ("Yapay Çiçek",
    # "Karabina 8 mm", "Trifonlu Kelepçe", "Bi Metal Panç 68 mm"); folded.
    "yapay", "kazma", "karabina", "stropiyer", "spanzet", "kollektor", "trifon", "trifonlu", "bi",
    "cakmali", "cirpi", "perlator",
})

if __name__ == "__main__":
    cosmetics_specs.run(CONSTRUCTION, sys.argv[1:])
