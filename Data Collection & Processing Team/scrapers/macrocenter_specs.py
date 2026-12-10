"""
Macrocenter (macrocenter.com.tr) grocery product specs: barcode, brand, category path,
ingredients and nutrition values. Macrocenter is a Migros group chain on the same shop
software and API as Migros (see migros_platform.py).

    python scrapers/macrocenter_specs.py              # list, fetch new product details, save
    python scrapers/macrocenter_specs.py --limit 20   # fetch at most 20 details (a test)
    python scrapers/macrocenter_specs.py --no-pages   # cards only
    python scrapers/macrocenter_specs.py --refresh    # fetch details of known products again too
    python scrapers/macrocenter_specs.py --check      # no requests: how the latest daily file links

Output: data/grocery/clean/macrocenter_specs.csv
"""

import migros_platform

if __name__ == "__main__":
    migros_platform.main("Macrocenter", __doc__.strip().splitlines()[0])
