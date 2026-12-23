> **Brought back on 2026-12-23.** ideal.com.tr works again and the inflation study collects İdeal again
> (daily files up to 2026-12-22), so `ideal_specs.py` is back in `scrapers/` and İdeal is in the price
> builder. The note below is kept for the record.

# İdeal (left out)

İdeal (ideal.com.tr) was dropped from the grocery stores on 2026-12-07.

- ideal.com.tr's TLS certificate expired on 2026-12-03, so `ideal_specs.py` was never run and
  there is no `ideal_specs.csv`.
- The inflation study's İdeal daily files stop at 2026-12-03 (`Datas/01_Food/Ideal/`), so its
  prices would not be kept up to date.
- The other twelve grocery stores sell most of the same products.

Kept here so İdeal can be brought back if the study collects it again:

- `ideal_specs.py`: the spec scraper (category pages + product pages). To use it again, move it
  back to `scrapers/`, add `grocery_match("Ideal", "ideal")` to `price_match/build_price_sample.py`,
  and copy a daily file to `data/grocery/raw/`.
- `ideal_2026-12-03.csv`: the last daily file, unchanged.
