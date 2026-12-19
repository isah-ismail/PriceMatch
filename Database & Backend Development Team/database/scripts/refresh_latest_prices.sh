#!/bin/bash
set -euo pipefail
umask 077

exec 9>"$HOME/pricematch_logs/refresh_latest_prices.lock"

if ! flock -n 9; then
    echo "Refresh already running."
    exit 0
fi

echo "Refresh started: $(date -u)"

export PGOPTIONS="-c lock_timeout=5s -c statement_timeout=180s -c work_mem=16MB"

psql -X -d enf -v ON_ERROR_STOP=1 <<'SQL'
REFRESH MATERIALIZED VIEW CONCURRENTLY
    pricematch.mv_combined_latest_prices;

ANALYZE pricematch.mv_combined_latest_prices;
SQL

echo "Refresh completed: $(date -u)"
