#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

DB="${DB:-data/a_share.sqlite}"
BENCHMARK="${BENCHMARK:-000300}"

python -m trade_tool.cli scan-db "$DB" \
  --symbols "${SYMBOLS:-600519,000001}" \
  --benchmark "$BENCHMARK" \
  --report reports/a_share_scan.md \
  --summary reports/a_share_summary.md

sed -n '1,160p' reports/a_share_summary.md
