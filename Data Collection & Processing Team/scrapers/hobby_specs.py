"""
Spec files for the hobby stores (books, stationery, toys, music and sports), from the inflation
study's daily files only (no requests), the same way as the cosmetics stores (see cosmetics_specs.py).

Stores: D&R (its books, stationery and toys; its electronics are in data/tech/), Toyzz Shop,
Zuhal Müzik, Decathlon, Kitapyurdu, Sportive, Avansas and Korayspor, read from
<INFLATION_DATAS>/09_Recreation/<Store>/. Their daily files have the name, price and TÜİK codes;
D&R's and Decathlon's also the store's product id (Decathlon: and the link), used as
retailer_product_id. At the others the id is the name as a slug. A price joins through the name.

Brand: a known brand at the start of the name (known_brands(): HOBBY_BRANDS and the tech files'
brands), not one learned from the names: book titles start with everyday words that many stores
share ("Küçük Prens", "Osmanlı Tarihi", "TYT Matematik"). Books have no brand (the daily files do
not give the publisher).

Run: python scrapers/hobby_specs.py              (all stores)
     python scrapers/hobby_specs.py Decathlon    (one store)

Output: data/hobby/clean/<store>_specs.csv; the latest daily file is copied to data/hobby/raw/.
"""

import sys

import brands
import cosmetics_specs

FOLDER = "09_Recreation"
# Toy, stationery, sports and gift brands seen at the start of these stores' names.
HOBBY_BRANDS = [
    # toys and games
    "Lego", "Barbie", "Hot Wheels", "Matchbox", "Squishmallows", "Fisher Price", "Play Doh", "PAW Patrol",
    "Pilsan", "Clementoni", "Uno", "Silverlit", "Globber", "Cry Babies", "Rainbocorns", "Pokemon", "Slimy",
    "Disney", "Mattel", "Hasbro", "Monopoly", "Goliath", "Ravensburger", "Playmobil", "Bburago", "Maisto",
    "Majorette", "Nerf", "Funko", "Djeco", "Hape", "B.Toys", "Melissa & Doug", "Peppa Pig", "Bluey",
    "L.O.L. Surprise", "Polly Pocket", "Magformers", "Minix", "Koco", "Blx", "Stumble Guys", "Smoby",
    "Chicco", "Vtech", "Little Tikes", "Crayola", "Mega Bloks", "Kumtoys", "Canenco", "Sunman", "Dede",
    "Fen Toys", "Redbox", "Kikkerland", "Huch",
    # stationery and gifts
    "Edding", "Scrikss", "Uni-ball", "Rotring", "Lamy", "Faber-Castell", "Bic", "Pensan", "Schneider",
    "Pelikan", "Tombow", "Gıpta", "Keskin Color", "Staedtler", "Stabilo", "Moleskine", "Leuchtturm",
    "Leuchtturm1917", "Legami", "Copic", "Paperways", "Designworks", "Opinel", "Lexon", "Serve", "Penmark",
    "Bigpoint", "Giotto", "Kores", "Noki", "Cross", "Sheaffer", "Parker", "Pilot", "Pentel", "Zebra",
    "Sakura", "Winsor & Newton", "Derwent", "Artecho", "Mr. Paper", "Navigator", "Writech", "Nuuna",
    "Pulko", "Sassi", "Zee.Dog", "Metalmorphose", "Paper Moon", "Mustard", "Suck Uk", "Welb",
    # sports
    "Quechua", "Domyos", "Decathlon", "Kiprun", "Wedze", "Nabaiji", "Simond", "Forclaz", "Corength",
    "Kimjaly", "Olaian", "Kalenji", "Rockrider", "Btwin", "Kipsta", "Artengo", "Tarmak", "Inesis",
    "Solognac", "Caperlan", "Tribord", "Subea", "Itiwit", "Oxelo", "Van Rysel", "Triban", "Elops",
    "Newfeel", "Aptonia", "Fouganza", "Outshock", "Allsix", "Offload", "Pongori", "Perfly", "Kuikma",
    "Livepro", "Liveup", "Proforce", "Rebuwo", "Wodeco", "Petarya", "Bloom", "Norfolk", "Santini",
    "Liforme", "Manduka", "Dreamscape", "Everlast", "Walkingpad", "Triggerpoint", "Proform", "Sklz",
    "Tunturi", "Flowin", "Horizon", "Arena", "TYR", "Voit", "Adidas", "Reebok", "Nike", "Puma",
    "Slazenger", "Wilson", "Spalding", "Molten", "Usr",
    # music
    "Fender", "Yamaha", "Gibson", "Ibanez", "Epiphone", "Cort", "Valencia", "Roland", "Korg", "Casio",
    "Ernie Ball", "D'Addario", "Hohner",
]
# Tech brands that start book titles as plain words; folded.
NOT_HOBBY_BRANDS = {"life", "home", "smart", "pure", "eski", "kucuk", "ben", "benim", "the", "max", "mega"}


def known_brands():
    """HOBBY_BRANDS and the brands of the tech spec files (10 or more products: JBL, Philips)."""
    known = cosmetics_specs.brands_in(["tech"], 10) | set(HOBBY_BRANDS)
    return {b for b in known if brands.fold(b) not in NOT_HOBBY_BRANDS}


HOBBY = cosmetics_specs.Category("hobby", {
    "DR": (f"{FOLDER}/DR", "dr"),
    "ToyzzShop": (f"{FOLDER}/ToyzzShop", "toyzzshop"),
    "ZuhalMuzik": (f"{FOLDER}/Zuhal_Muzik", "zuhal_muzik"),
    "Decathlon": (f"{FOLDER}/Decathlon", "decathlon"),
    "Kitapyurdu": (f"{FOLDER}/Kitapyurdu", "kitapyurdu"),
    "Sportive": (f"{FOLDER}/Sportive", "sportive"),
    "Avansas": (f"{FOLDER}/Avansas", "avansas"),
    "Korayspor": (f"{FOLDER}/Korayspor", "korayspor"),
}, known_brands=known_brands)

if __name__ == "__main__":
    cosmetics_specs.run(HOBBY, sys.argv[1:])
