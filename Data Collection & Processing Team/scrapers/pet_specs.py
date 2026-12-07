"""
Spec files for three pet shops, from the inflation study's daily files only (no requests), the
same way as the cosmetics stores (see cosmetics_specs.py).

Stores: Petlebi, Petzzshop and Petchef, read from
<INFLATION_DATAS>/09_Recreation/<Store>/<prefix>_YYYY-MM-DD.csv. Petlebi's daily file also has
the store's product id and link, which become retailer_product_id and url; the other two have
only the name, price and TÜİK codes, so their id is the name as a slug. Petchef sells only its
own brand (PetChef); at the other two the brand is read from the start of the name.

Run: python scrapers/pet_specs.py             (all three stores)
     python scrapers/pet_specs.py Petlebi     (one store)

Output: data/pet/clean/<store>_specs.csv; the latest daily file is copied to data/pet/raw/.
"""

import sys

import cosmetics_specs

PET = cosmetics_specs.Category("pet", {
    "Petlebi": ("09_Recreation/Petlebi", "petlebi"),
    "Petzzshop": ("09_Recreation/Petzzshop", "petzzshop"),
    "Petchef": ("09_Recreation/Petchef", "petchef"),
}, learn_from=["09_Recreation/Petlebi", "09_Recreation/Petzzshop", "09_Recreation/Petchef"])

if __name__ == "__main__":
    cosmetics_specs.run(PET, sys.argv[1:])
