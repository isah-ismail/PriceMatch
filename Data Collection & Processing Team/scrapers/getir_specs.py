"""
Getir (getir.com) pet-product specs, read from the inflation study's daily CSVs.

No requests: reads Datas/09_Recreation/Getir/getir_YYYY-MM-DD.csv (cat and dog food: name,
price, TUIK codes only, no id or link; from 2026-11-28), so a product's id is a hash of its
name and the join with the daily file is by name. Brand, animal and pack size come from the name.

    python scrapers/getir_specs.py --datas "C:/path/to/InflationResearchStudy/InflationItems/Datas"

Output: data/pet/clean/getir_specs.csv
"""

import pet

if __name__ == "__main__":
    pet.run_name_only("Getir", "Getir", "getir", __doc__)
