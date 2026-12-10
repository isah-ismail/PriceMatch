"""
Migros (migros.com.tr) grocery product specs: barcode, brand, category path,
ingredients and nutrition values from Migros's JSON API (see migros_platform.py).

    python scrapers/migros_specs.py              # list, fetch new product details, save
    python scrapers/migros_specs.py --limit 20   # fetch at most 20 details (a test)
    python scrapers/migros_specs.py --no-pages   # cards only
    python scrapers/migros_specs.py --refresh    # fetch details of known products again too
    python scrapers/migros_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/migros_specs.csv
"""

import migros_platform

if __name__ == "__main__":
    migros_platform.main("Migros", __doc__.strip().splitlines()[0])
