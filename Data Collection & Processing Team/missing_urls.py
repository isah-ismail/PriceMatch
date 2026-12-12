
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
REPORTS = DATA / "reports"

# group = the data folder (cosmetics, grocery, ...); category = the shop's own category.
LIST_COLUMNS = ["listing_id", "retailer_product_id", "barcode", "name",
                "brand", "category"]


def filled(series):
    return series.fillna("").astype(str).str.strip().ne("")


def main():
    missing_parts = []
    summary = []

    for path in sorted(DATA.glob("*/clean/*_specs.csv")):
        group = path.parent.parent.name
        shop = path.name.removesuffix("_specs.csv")
        specs = pd.read_csv(path, dtype=str, keep_default_na=False,
                            encoding="utf-8-sig")

        has_url = filled(specs["url"]) if "url" in specs else pd.Series(False, index=specs.index)
        has_barcode = filled(specs["barcode"]) if "barcode" in specs else pd.Series(False, index=specs.index)

        missing = specs.loc[~has_url].reindex(columns=LIST_COLUMNS, fill_value="")
        missing["group"] = group
        missing["shop"] = shop
        missing_parts.append(missing[["group", "shop"] + LIST_COLUMNS])

        rows = len(specs)
        summary.append({
            "group": group,
            "shop": shop,
            "listings": rows,
            "with_url": int(has_url.sum()),
            "missing_url": int((~has_url).sum()),
            "missing_url_pct": round(100 * (~has_url).sum() / rows, 1) if rows else 0,
            "with_barcode": int(has_barcode.sum()),
            "missing_barcode": int((~has_barcode).sum()),
        })

    REPORTS.mkdir(parents=True, exist_ok=True)
    missing_list = pd.concat(missing_parts, ignore_index=True)
    missing_list.to_csv(REPORTS / "missing_urls.csv", index=False, encoding="utf-8-sig")

    summary = pd.DataFrame(summary).sort_values(
        ["group", "missing_url"], ascending=[True, False])
    summary.to_csv(REPORTS / "missing_urls_summary.csv", index=False, encoding="utf-8-sig")

    print(summary.to_string(index=False))
    print(f"\nShops: {len(summary)}, listings without URL: {len(missing_list)} "
          f"of {summary['listings'].sum()}")
    print(f"Saved in {REPORTS}")


if __name__ == "__main__":
    main()
