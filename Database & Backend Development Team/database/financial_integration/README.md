# Financial Services Integration

## Status

Successfully deployed on server 195 on November 28, 2026.

## Database objects

- financial_comparison_links
- v_financial_services
- v_financial_fee_history
- v_financial_latest_fees
- v_financial_comparisons

## Validated results

- 477 financial services
- 477 fee observations
- 464 clean service records
- 13 records requiring review
- 46 zero-fee observations
- 52,232 linked comparison records
- 182 comparable-service candidates
- 457 observations with explicit TRY currency
- 20 observations with unknown currency

## Architecture

Financial services remain separate from physical products.

Comparison relationships are resolved during ingestion and
stored using indexed numeric identifiers.

Original catalog records, fees and matching decisions are
preserved.

## Backend rules

Use v_financial_latest_fees for financial service browsing.
Use v_financial_fee_history for historical observations.
Use v_financial_comparisons for comparison candidates.

Zero fees are valid observations.
Unknown currencies must not be assumed.
Unspecified fee periods must not be treated as equivalent.
Records requiring review must be excluded from normal offers.

Similarity scores are available on both the original 0-100
scale and a normalized 0-1 scale.

No comparison currently passes all basic fee checks.
Candidate comparisons are not verified equivalent offers.

## Migration safety

Migration 014 creates the schema objects.
The linking script populates comparison relationships.
The validation script verifies the November 28 dataset.

The assembled dry-run script includes ROLLBACK.

These scripts are not intended to be rerun independently
against the already integrated production database.

Future imports must maintain the comparison-link table.
