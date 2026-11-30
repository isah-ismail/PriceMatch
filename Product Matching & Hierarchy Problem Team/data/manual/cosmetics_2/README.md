# Manual comparison set: Cosmetics & Personal Care (Iftikhar)

**Category:** Cosmetics and Personal Care (TÜİK COICOP 13), as assigned in the comparison task
**Comparisons:** 250 pairs in `cosmetics_pairs_to_label.xlsx`, labelled by hand
**Shops:** Gratis, Watsons, Rossmann
**Price date:** 29 November 2026

## Source files

From the class repository `urazkagangunes/InflationResearchStudy`, folder
`InflationItems/Datas/13_Personal_Care/Cosmetics/`: `gratis_2026-11-29.csv`,
`watsons_2026-11-29.csv` and `rossmann_2026-11-29.csv`.

## How the pairs were chosen

The candidates come from Yake's script (`../cosmetics/build_candidates.py`), run on the
29 November files with a different random seed and a pool of 500 candidates:

1. Same first-word brand in both shops, RapidFuzz `token_set_ratio` top 3 above 55.
2. Every candidate that shares a product name with Yake's 250 pairs was removed (128 of 500),
   so the two sets do not overlap.
3. 250 pairs were sampled with the same mix as Yake's set: Gratis–Watsons 100, Gratis–Rossmann 75,
   Watsons–Rossmann 75; 40 % similarity ≥ 90, 40 % between 72 and 90, 20 % below 72.

The similarity score is kept out of the labelling sheet so it does not influence the judgement;
it is stored in `cosmetics_pairs_to_label_selection.json`.

## Labelling rules

The same rules as Yake's set (see `../cosmetics/README.md`), so the two sets can be combined:
`same` only when brand, product line, variant (shade, scent, flavour), size and pack count agree;
any difference is `different`; `unsure` when the names do not give enough information.
