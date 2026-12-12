"""
Check every shop's clean and price files against the shared format.

Reads  data/<group>/clean/<shop>_specs.csv
       data/<group>/prices/<shop>_prices_<date>.csv   (the newest one)
Writes data/reports/format_check.csv   one row per shop, with a list of problems

Run
    python format_check.py
"""

from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
REPORTS = DATA / "reports"

# Columns every clean file must have, whatever the category.
CORE = ["listing_id", "retailer", "retailer_product_id", "barcode", "name",
        "brand", "category", "url", "image_url", "quality_status",
        "first_seen", "last_seen"]
PRICE_CORE = ["listing_id", "date", "price", "currency"]


def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def filled(frame, column):
    if column not in frame:
        return pd.Series(False, index=frame.index)
    return frame[column].str.strip().ne("")


def pct(part, whole):
    return round(100 * part / whole, 1) if whole else 0.0


def check_shop(group, spec_path):
    shop = spec_path.name.removesuffix("_specs.csv")
    specs = read(spec_path)
    problems = []

    missing_columns = [c for c in CORE if c not in specs]
    if missing_columns:
        problems.append("missing columns: " + " ".join(missing_columns))

    ids = specs["listing_id"].str.strip() if "listing_id" in specs else pd.Series("", index=specs.index)
    if ids.eq("").any():
        problems.append(f"{ids.eq('').sum()} blank listing_id")
    if ids.duplicated().any():
        problems.append(f"{ids.duplicated().sum()} duplicate listing_id")
    if (~filled(specs, "name")).any():
        problems.append(f"{(~filled(specs, 'name')).sum()} blank name")

    ok = specs["quality_status"].str.strip().ne("exclude") if "quality_status" in specs else pd.Series(True, index=specs.index)
    ok_ids = set(ids[ok])

    # Price file: newest one for this shop.
    price_files = sorted((spec_path.parent.parent / "prices").glob(f"{shop}_prices_*.csv"))
    price_date, priced, orphan, bad_price = "", 0, 0, 0
    if not price_files:
        problems.append("no price file")
    else:
        prices = read(price_files[-1])
        price_date = price_files[-1].stem.rsplit("_", 1)[-1]
        missing_price_columns = [c for c in PRICE_CORE if c not in prices]
        if missing_price_columns:
            problems.append("price file missing columns: " + " ".join(missing_price_columns))
        else:
            value = pd.to_numeric(prices["price"], errors="coerce")
            valid = value.gt(0) & prices["currency"].str.strip().eq("TRY")
            bad_price = int((~valid).sum())
            price_ids = prices["listing_id"].str.strip()
            if price_ids.duplicated().any():
                problems.append(f"{price_ids.duplicated().sum()} duplicate listing_id in price file")
            priced = len(set(price_ids[valid]) & ok_ids)
            orphan = len(set(price_ids) - set(ids))
            if bad_price:
                problems.append(f"{bad_price} invalid prices")
            if orphan:
                problems.append(f"{orphan} priced listings not in clean file")

    listings = len(specs)
    ok_count = len(ok_ids)
    row = {
        "group": group,
        "shop": shop,
        "listings": listings,
        "excluded": listings - int(ok.sum()),
        "price_date": price_date,
        "with_price": priced,
        "with_price_pct": pct(priced, ok_count),
        "brand_pct": pct(filled(specs, "brand").sum(), listings),
        "url_pct": pct(filled(specs, "url").sum(), listings),
        "image_pct": pct(filled(specs, "image_url").sum(), listings),
        "barcode_pct": pct(filled(specs, "barcode").sum(), listings),
    }
    if row["with_price_pct"] < 50:
        problems.append("under half of listings have a price")
    for column, label in (("url_pct", "url"), ("image_pct", "image"), ("brand_pct", "brand")):
        if row[column] < 50:
            problems.append(f"{label} under 50%")

    row["status"] = "ok" if not problems else "check"
    row["problems"] = "; ".join(problems)
    return row


def main():
    rows = [check_shop(path.parent.parent.name, path)
            for path in sorted(DATA.glob("*/clean/*_specs.csv"))]
    report = pd.DataFrame(rows)

    REPORTS.mkdir(parents=True, exist_ok=True)
    report.to_csv(REPORTS / "format_check.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 120)
    print(report.drop(columns="problems").to_string(index=False))
    print(f"\nShops ok: {(report['status'] == 'ok').sum()} of {len(report)}")
    print(f"Saved in {REPORTS / 'format_check.csv'}")


if __name__ == "__main__":
    main()
