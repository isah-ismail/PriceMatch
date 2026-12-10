"""
Petzzshop (petzzshop.com) pet-product specs, read from the inflation study's daily CSVs.

No requests: reads Datas/09_Recreation/Petzzshop/petzzshop_YYYY-MM-DD.csv (name, price, TUIK
codes only, no id or link), so a product's id is a hash of its name and the join with the
daily file is by name. Brand, animal and pack size come from the name.

    python scrapers/petzzshop_specs.py --datas "C:/path/to/InflationResearchStudy/InflationItems/Datas"

Output: data/pet/clean/petzzshop_specs.csv
"""

import pet

if __name__ == "__main__":
    pet.run_name_only("Petzzshop", "Petzzshop", "petzzshop", __doc__)
