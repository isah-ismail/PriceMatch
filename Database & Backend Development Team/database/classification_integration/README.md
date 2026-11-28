# Inflation Category Classification

Migration: 016_inflation_classification.sql
Deployment: 2026-11-28

## Interfaces

- v_inflation_category_map
- v_inflation_classified_catalog
- v_inflation_category_summary

## Verified results

- Total inflation records: 498,982
- Classified records: 319,247
- Missing COICOP: 179,735
- Unmapped existing COICOP codes: 0
- Classification coverage: 63.98%

Classification uses the longest matching global COICOP
prefix in the PriceMatch category hierarchy.

Unknown classifications remain NULL.
Original inflation records are not modified.

Source categories and product classifications are separate.

## Performance

- Dress category browsing: 777 ms
- Household maintenance browsing: 675 ms
- Food search with 20 latest prices: 950 ms

These are single-session benchmarks.

Migration was validated using a rollback transaction
before permanent deployment.

Do not rerun on the deployed database.
