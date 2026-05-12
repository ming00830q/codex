#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

LIMIT="${1:-500}"
START="${START:-20240101}"
END="${END:-20260508}"
DB="${DB:-data/a_share.sqlite}"
BENCHMARK="${BENCHMARK:-000300}"

python -m trade_tool.cli sync-akshare "$DB" \
  --start "$START" \
  --end "$END" \
  --limit "$LIMIT" \
  --benchmark "$BENCHMARK" \
  --reuse-symbols-on-error \
  --continue-on-error

python -m trade_tool.cli scan-prefiltered-db "$DB" \
  --limit "$LIMIT" \
  --benchmark "$BENCHMARK" \
  --prefilter-report reports/a_share_prefiltered_prefilter.md \
  --report reports/a_share_prefiltered_scan.md \
  --summary reports/a_share_prefiltered_summary.md

sed -n '1,180p' reports/a_share_prefiltered_summary.md
