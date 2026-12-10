"""
Spec files for the health product stores (contact lenses, medicines, medical aids, glasses), from
the inflation study's daily files only (no requests), the same way as the cosmetics stores (see
cosmetics_specs.py).

Stores: LensMarket, LensOptik, LensOptikal, Lensci (contact lenses and solutions), Selçuk Ecza
(medicines and medical nutrition), Medikalcim, Baymedikal, Poylin (wheelchairs, walkers, patient
beds) and Gözüm Optik (glasses frames), read from <INFLATION_DATAS>/06_Health/<Store>/. Their daily
files have only the name, price and TÜİK codes, so a product's id is its name as a slug and a price
joins through the name. The lens stores' first files (<Store>-<date>.csv, 2026-10-16 to 10-24) are
not read; the later ones are named <store>_<date>.csv.

Brand: a known brand (HEALTH_BRANDS) at the start of the name; lens brands also later in the name
("1 Day Acuvue Moist" -> Acuvue). Selçuk Ecza's medicines get no brand (the name is the medicine:
"AMOKLAVIN BID 400 MG 70 ML SUS"), nor do Gözüm Optik's frames (model codes: "RXO0RX8422").

Run: python scrapers/health_specs.py               (all stores)
     python scrapers/health_specs.py LensOptik     (one store)

Output: data/health/clean/<store>_specs.csv; the latest daily file is copied to data/health/raw/.
"""

import sys

import cosmetics_specs

FOLDER = "06_Health"
# Contact lens and lens care brands; found anywhere in the name.
LENS_BRANDS = [
    "Acuvue", "Air Optix", "Biofinity", "Dailies", "Total30", "Precision1", "Biotrue", "Bausch+Lomb",
    "Bausch & Lomb", "Soflens", "PureVision", "Freshlook", "Labella", "Lacelle", "Rainbow", "Desio",
    "Opti-Free", "Renu", "Avizor", "Wöhlk", "Menicon", "Clariti", "Proclear", "MyDay", "Avaira",
    "Biomedics", "Optifresh", "Iconic", "Adore", "Zeiss", "Systane", "Revitalens", "Optimity",
    "Eurocon", "Conflex", "Anesthesia", "Bella", "Solotica",
]
# Medical aid and pharmacy brands; found at the start of the name.
HEALTH_BRANDS = LENS_BRANDS + [
    "Comfort Plus", "Poylin", "Golfi", "Römer", "Pulsemed", "Kifidis", "Wipperman", "Ottobock", "Witra",
    "Loco", "Scuba", "Mywam", "Robooter", "Respirox", "Wollex", "Creative", "Jetty", "Dietz", "Balto",
    "Caretta", "Meyra", "Boreas", "Leo", "Asa", "Emek", "Beurer", "Omron", "Microlife", "Rossmax",
    "Medisana", "Accu-Chek", "Contour", "Wellion", "Durex", "Milupa", "Nicorette", "Pediasure",
    "Ensure", "Fortini", "Fortimel", "Resource", "Aptamil", "Bebelac", "Voltaren", "Tantum", "Solgar",
    "Bepanthen", "Eyelux",
]

HEALTH = cosmetics_specs.Category("health", {
    "LensMarket": (f"{FOLDER}/LensMarket", "lensmarket"),
    "LensOptik": (f"{FOLDER}/LensOptik", "lensoptik"),
    "LensOptikal": (f"{FOLDER}/LensOptikal", "lensoptikal"),
    "Lensci": (f"{FOLDER}/Lensci", "lensci"),
    "SelcukEcza": (f"{FOLDER}/Selcukecza", "selcuk_ecza"),
    "Medikalcim": (f"{FOLDER}/Medikalcim", "medikalcim"),
    "Baymedikal": (f"{FOLDER}/Baymedikal", "baymedikal"),
    "Poylin": (f"{FOLDER}/Poylin", "poylin"),
    "GozumOptik": (f"{FOLDER}/GozumOptik", "gozumoptik"),
}, known_brands=lambda: set(HEALTH_BRANDS), brands_anywhere=LENS_BRANDS)

if __name__ == "__main__":
    cosmetics_specs.run(HEALTH, sys.argv[1:])
