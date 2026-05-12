#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

DB="${DB:-data/a_share.sqlite}"
START="${START:-20240101}"
END="${END:-20260508}"
BENCHMARK="${BENCHMARK:-000300}"

python -m trade_tool.cli sync-akshare "$DB" \
  --start "$START" \
  --end "$END" \
  --symbols "${SYMBOLS:-600519,000001}" \
  --benchmark "$BENCHMARK"
