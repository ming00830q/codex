# Codex Public Projects

This repository collects public-safe prototypes, templates, and reusable tools.
Private runtime data, generated reports, bot/webhook configuration, customer
materials, OCR source documents, local logs, and credentials are intentionally
excluded.

## Projects

- `trade_tool/`: Wyckoff-style daily stock scanning and research prototype.
- `enterprise-support-copilot-template/`: Public-safe template for enterprise
  support knowledge bases and handoff copilot workflows.

## Wyckoff Trade Tool

A local Python prototype for daily stock scanning and research. It combines
Minervini SEPA/VCP style trend filters with Wyckoff 2.0 inspired structure,
volume profile, risk, backtest, and report generation workflows.

## Features

- Daily OHLCV scan pipeline for A-share style symbols.
- CSV provider for local examples and optional AkShare provider for live A-share data.
- SQLite storage schema for symbols, bars, rule evidence, signals, trades, and backtest runs.
- SEPA trend filter, VCP detector, Wyckoff structure checks, volume profile, and risk sizing modules.
- Markdown scan, summary, single-stock, and backtest reports.
- Batch scan, recent-year backtest, watchlist, and open-monitor helper scripts.
- Unit tests for evidence tracking, storage behavior, report generation, and core indicators.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

AkShare is optional. It is only required for `sync-akshare`.

## Quick Start

Run the bundled CSV example:

```bash
python -m trade_tool.cli scan-csv examples/data --symbols DEMO --report reports/daily_scan_report.md --db data/trade_tool.sqlite
python -m trade_tool.cli backtest-csv examples/data --symbol DEMO --report reports/backtest_report.md
```

Initialize a SQLite database:

```bash
python -m trade_tool.cli init-db data/trade_tool.sqlite
```

Sync A-share data with AkShare:

```bash
python -m trade_tool.cli sync-akshare data/trade_tool.sqlite --start 20240101 --end 20260508 --symbols 600519,000001 --benchmark 000300
```

Scan symbols from SQLite:

```bash
python -m trade_tool.cli scan-db data/trade_tool.sqlite --symbols 600519,000001 --benchmark 000300 --report reports/a_share_scan.md --summary reports/a_share_summary.md
```

## Testing

```bash
python -m unittest discover -s tests -v
```

## Notes

- This is research tooling, not financial advice or an execution system.
- Order-flow logic is represented as an optional/adapted extension when only daily bars are available.
- Generated data and reports are ignored by Git by default.
