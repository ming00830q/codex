from __future__ import annotations

import argparse
from pathlib import Path

from .backtest import SimpleBacktester
from .data.akshare_provider import AkshareDailyProvider
from .data.csv_provider import CsvDailyProvider
from .pipeline import DailyScanPipeline
from .prefilter import ASharePrefilter
from .reports.markdown import write_backtest_report, write_scan_report
from .reports.prefilter import write_prefilter_report
from .reports.single_stock import write_single_stock_report
from .reports.summary import write_scan_summary
from .storage import init_db, insert_bars, insert_signal, list_symbols, load_bars, load_bars_for_symbols, symbol_names, upsert_symbols


def main() -> None:
    parser = argparse.ArgumentParser(prog="trade-tool")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init-db")
    init.add_argument("db")
    scan = sub.add_parser("scan-csv")
    scan.add_argument("data_dir")
    scan.add_argument("--symbols", required=True)
    scan.add_argument("--report", default="daily_scan_report.md")
    scan.add_argument("--db")
    backtest = sub.add_parser("backtest-csv")
    backtest.add_argument("data_dir")
    backtest.add_argument("--symbol", required=True)
    backtest.add_argument("--report", default="backtest_report.md")
    sync = sub.add_parser("sync-akshare")
    sync.add_argument("db")
    sync.add_argument("--start", required=True, help="YYYYMMDD")
    sync.add_argument("--end", required=True, help="YYYYMMDD")
    sync.add_argument("--symbols", help="comma-separated A-share symbols; defaults to symbol list only")
    sync.add_argument("--limit", type=int, help="limit downloaded symbols for smoke tests")
    sync.add_argument("--benchmark", default="000300", help="index benchmark, default CSI 300")
    sync.add_argument("--continue-on-error", action="store_true", help="skip failed symbols and continue syncing")
    sync.add_argument("--reuse-symbols-on-error", action="store_true", help="reuse symbols already stored in SQLite if akshare symbol list fails")
    scan_db = sub.add_parser("scan-db")
    scan_db.add_argument("db")
    scan_db.add_argument("--symbols", help="comma-separated symbols; defaults to symbols table")
    scan_db.add_argument("--limit", type=int)
    scan_db.add_argument("--benchmark", default="000300")
    scan_db.add_argument("--report", default="daily_scan_report.md")
    scan_db.add_argument("--summary")
    prefilter = sub.add_parser("prefilter-db")
    prefilter.add_argument("db")
    prefilter.add_argument("--limit", type=int)
    prefilter.add_argument("--benchmark", default="000300")
    prefilter.add_argument("--report", default="reports/a_share_prefilter.md")
    scan_prefiltered = sub.add_parser("scan-prefiltered-db")
    scan_prefiltered.add_argument("db")
    scan_prefiltered.add_argument("--limit", type=int)
    scan_prefiltered.add_argument("--benchmark", default="000300")
    scan_prefiltered.add_argument("--prefilter-report", default="reports/a_share_prefilter.md")
    scan_prefiltered.add_argument("--report", default="reports/a_share_prefiltered_scan.md")
    scan_prefiltered.add_argument("--summary", default="reports/a_share_prefiltered_summary.md")
    single = sub.add_parser("single-report-db")
    single.add_argument("db")
    single.add_argument("--symbol", required=True)
    single.add_argument("--benchmark", default="000300")
    single.add_argument("--report")
    args = parser.parse_args()

    if args.command == "init-db":
        init_db(args.db)
        print(f"initialized {args.db}")
    elif args.command == "scan-csv":
        provider = CsvDailyProvider(args.data_dir)
        pipeline = DailyScanPipeline()
        results = []
        for symbol in [item.strip() for item in args.symbols.split(",") if item.strip()]:
            bars = provider.fetch_ohlcv(symbol)
            result = pipeline.scan_symbol(symbol, bars)
            results.append(result)
            if args.db:
                init_db(args.db)
                insert_bars(args.db, bars)
                insert_signal(args.db, result.signal)
        write_scan_report(args.report, results)
        print(f"wrote {args.report}")
    elif args.command == "backtest-csv":
        provider = CsvDailyProvider(args.data_dir)
        bars = provider.fetch_ohlcv(args.symbol)
        result = SimpleBacktester().run_symbol(args.symbol, bars)
        write_backtest_report(args.report, result)
        print(f"wrote {args.report}")
    elif args.command == "sync-akshare":
        init_db(args.db)
        provider = AkshareDailyProvider()
        try:
            symbols = provider.fetch_a_share_symbols()
            upsert_symbols(args.db, symbols)
            print(f"synced symbol list: {len(symbols)}")
        except Exception as exc:
            if not args.reuse_symbols_on_error:
                raise
            existing = list_symbols(args.db)
            symbols = [{"symbol": symbol, "name": ""} for symbol in existing]
            print(f"failed to sync symbol list, reused local symbols: {len(symbols)}; error={exc}")
        benchmark_bars = provider.fetch_index_ohlcv(args.benchmark, args.start, args.end)
        insert_bars(args.db, benchmark_bars)
        print(f"synced benchmark {args.benchmark}: {len(benchmark_bars)} bars")
        requested = [item.strip() for item in args.symbols.split(",")] if args.symbols else []
        if not requested:
            requested = [item["symbol"] for item in symbols]
        if args.limit:
            requested = requested[: args.limit]
        for symbol in requested:
            try:
                bars = provider.fetch_ohlcv(symbol, args.start, args.end)
                insert_bars(args.db, bars)
                print(f"synced {symbol}: {len(bars)} bars")
            except Exception as exc:
                if not args.continue_on_error:
                    raise
                print(f"failed {symbol}: {exc}")
    elif args.command == "scan-db":
        symbols = [item.strip() for item in args.symbols.split(",")] if args.symbols else list_symbols(args.db, limit=args.limit)
        benchmark = load_bars(args.db, args.benchmark)
        bars_by_symbol = load_bars_for_symbols(args.db, symbols)
        pipeline = DailyScanPipeline()
        results = []
        for symbol in symbols:
            bars = bars_by_symbol.get(symbol, [])
            if not bars:
                continue
            result = pipeline.scan_symbol(symbol, bars, benchmark)
            results.append(result)
            insert_signal(args.db, result.signal)
        write_scan_report(args.report, results)
        if args.summary:
            write_scan_summary(args.summary, results)
        print(f"wrote {args.report}; scanned {len(results)} symbols")
    elif args.command == "prefilter-db":
        symbols = list_symbols(args.db, limit=args.limit)
        benchmark = load_bars(args.db, args.benchmark)
        names = symbol_names(args.db)
        bars_by_symbol = load_bars_for_symbols(args.db, symbols)
        prefilter_engine = ASharePrefilter()
        results = []
        for symbol in symbols:
            bars = bars_by_symbol.get(symbol, [])
            if not bars:
                continue
            results.append(prefilter_engine.evaluate(symbol, bars, benchmark, names.get(symbol)))
        write_prefilter_report(args.report, results)
        print(f"wrote {args.report}; evaluated {len(results)} symbols")
    elif args.command == "scan-prefiltered-db":
        symbols = list_symbols(args.db, limit=args.limit)
        benchmark = load_bars(args.db, args.benchmark)
        names = symbol_names(args.db)
        bars_by_symbol = load_bars_for_symbols(args.db, symbols)
        prefilter_engine = ASharePrefilter()
        prefilter_results = []
        passed_symbols = []
        for symbol in symbols:
            bars = bars_by_symbol.get(symbol, [])
            if not bars:
                continue
            result = prefilter_engine.evaluate(symbol, bars, benchmark, names.get(symbol))
            prefilter_results.append(result)
            if result.passed:
                passed_symbols.append(symbol)
        write_prefilter_report(args.prefilter_report, prefilter_results)
        pipeline = DailyScanPipeline()
        scan_results = []
        for symbol in passed_symbols:
            bars = bars_by_symbol.get(symbol, [])
            result = pipeline.scan_symbol(symbol, bars, benchmark)
            scan_results.append(result)
            insert_signal(args.db, result.signal)
        write_scan_report(args.report, scan_results)
        write_scan_summary(args.summary, scan_results)
        print(f"wrote {args.summary}; prefilter passed {len(passed_symbols)} / {len(prefilter_results)}; scanned {len(scan_results)}")
    elif args.command == "single-report-db":
        bars = load_bars(args.db, args.symbol)
        benchmark = load_bars(args.db, args.benchmark)
        if not bars:
            raise SystemExit(f"no bars found for {args.symbol}")
        result = DailyScanPipeline().scan_symbol(args.symbol, bars, benchmark)
        report = args.report or f"reports/{args.symbol}_single_report.md"
        write_single_stock_report(report, args.symbol, bars, result)
        print(f"wrote {report}")


if __name__ == "__main__":
    main()
