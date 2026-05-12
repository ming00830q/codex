from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from trade_tool.models import Bar, Market, SignalConfidence
from trade_tool.pipeline import DailyScanPipeline


@dataclass
class Event:
    symbol: str
    name: str
    confidence: str
    signal_date: str
    entry_date: str
    entry: float
    pivot: float
    stop: float
    peak_date: str
    peak: float
    runup: float
    max_dd: float
    close_ret: float
    stop_hit: bool
    wyckoff: str
    rs: float | None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="data/a_share.sqlite")
    parser.add_argument("--benchmark", default="000300")
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--horizon", type=int, default=20)
    parser.add_argument("--report", default="reports/recent_year_model_backtest.md")
    parser.add_argument("--practical-report", default="reports/recent_year_model_practical_shortlist.md")
    args = parser.parse_args()

    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    max_date = datetime.strptime(
        conn.execute("SELECT MAX(timestamp) FROM ohlcv_bars").fetchone()[0], "%Y-%m-%d"
    ).date()
    start_date = max_date - timedelta(days=args.days)
    names = {
        str(row["symbol"]): str(row["name"] or "")
        for row in conn.execute("SELECT symbol, name FROM symbols WHERE market = ?", (Market.A_SHARE.value,))
    }
    benchmark = load_bars(conn, args.benchmark)

    pipeline = DailyScanPipeline()
    events: list[Event] = []
    approx_candidate_days = 0
    bars_by_symbol = load_all_bars(conn)
    symbols = sorted(bars_by_symbol)

    for offset, symbol in enumerate(symbols, start=1):
        if offset % 100 == 0:
            print(f"processed {offset}/{len(symbols)} symbols; events={len(events)}; approx={approx_candidate_days}", flush=True)
        if symbol == args.benchmark:
            continue
        bars = bars_by_symbol[symbol]
        if len(bars) < 273:
            continue
        closes = [bar.close for bar in bars]
        highs = [bar.high for bar in bars]
        lows = [bar.low for bar in bars]
        volumes = [bar.volume for bar in bars]
        close_sums = prefix_sums(closes)
        volume_sums = prefix_sums(volumes)
        high252 = rolling_max(highs, 252)
        low252 = rolling_min(lows, 252)
        pivot19 = rolling_max(highs, 19, lag=1)
        last_exit_index = -1
        for index in range(252, len(bars) - 1):
            if bars[index].timestamp < start_date:
                continue
            if index <= last_exit_index:
                continue
            if not approx_model_ready(index, closes, volumes, close_sums, volume_sums, high252, low252, pivot19):
                continue
            approx_candidate_days += 1
            window = bars[: index + 1]
            bench_window = benchmark[: index + 1] if benchmark else None
            result = pipeline.scan_symbol(symbol, window, bench_window)
            signal = result.signal
            if signal.confidence not in {SignalConfidence.FULL, SignalConfidence.HALF}:
                continue
            if not signal.pivot_price or not signal.stop_price:
                continue
            event = evaluate_event(symbol, names.get(symbol, ""), bars, index, args.horizon, result)
            events.append(event)
            last_exit_index = min(len(bars) - 1, index + args.horizon)

    conn.close()
    print(f"processed {len(symbols)}/{len(symbols)} symbols; events={len(events)}; approx={approx_candidate_days}", flush=True)
    events.sort(key=lambda item: (item.signal_date, item.symbol))
    write_report(Path(args.report), events, start_date, max_date, len(symbols), approx_candidate_days, args.horizon)
    practical = [
        event
        for event in events
        if "ST" not in event.name.upper()
        and not event.symbol.startswith("920")
        and not event.symbol.startswith(("688", "689"))
        and not event.stop_hit
        and event.runup >= 0.10
    ]
    practical.sort(key=lambda item: (item.runup, item.close_ret, -abs(item.max_dd)), reverse=True)
    write_practical_report(Path(args.practical_report), practical, start_date, max_date, args.horizon)
    print(f"wrote {args.report}; events={len(events)}; practical={len(practical)}")


def load_bars(conn: sqlite3.Connection, symbol: str) -> list[Bar]:
    rows = conn.execute(
        """
        SELECT * FROM ohlcv_bars
        WHERE symbol = ? AND market = ? AND timeframe = '1d'
        ORDER BY timestamp
        """,
        (symbol, Market.A_SHARE.value),
    ).fetchall()
    return [
        Bar(
            symbol=str(row["symbol"]),
            market=Market(row["market"]),
            timestamp=datetime.strptime(row["timestamp"], "%Y-%m-%d").date(),
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
            volume=float(row["volume"]),
            amount=row["amount"],
            adjusted_close=row["adjusted_close"],
            source=row["source"] or "sqlite",
        )
        for row in rows
    ]


def load_all_bars(conn: sqlite3.Connection) -> dict[str, list[Bar]]:
    rows = conn.execute(
        """
        SELECT * FROM ohlcv_bars
        WHERE market = ? AND timeframe = '1d'
        ORDER BY symbol, timestamp
        """,
        (Market.A_SHARE.value,),
    ).fetchall()
    bars_by_symbol: dict[str, list[Bar]] = {}
    for row in rows:
        symbol = str(row["symbol"])
        bars_by_symbol.setdefault(symbol, []).append(
            Bar(
                symbol=symbol,
                market=Market(row["market"]),
                timestamp=datetime.strptime(row["timestamp"], "%Y-%m-%d").date(),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]),
                amount=row["amount"],
                adjusted_close=row["adjusted_close"],
                source=row["source"] or "sqlite",
            )
        )
    return bars_by_symbol


def prefix_sums(values: list[float]) -> list[float]:
    sums = [0.0]
    for value in values:
        sums.append(sums[-1] + value)
    return sums


def window_sum(sums: list[float], start: int, end: int) -> float:
    return sums[end + 1] - sums[start]


def rolling_max(values: list[float], window: int, lag: int = 0) -> list[float | None]:
    result: list[float | None] = [None] * len(values)
    for index in range(len(values)):
        end = index - lag
        start = end - window + 1
        if start >= 0:
            result[index] = max(values[start : end + 1])
    return result


def rolling_min(values: list[float], window: int) -> list[float | None]:
    result: list[float | None] = [None] * len(values)
    for index in range(len(values)):
        start = index - window + 1
        if start >= 0:
            result[index] = min(values[start : index + 1])
    return result


def approx_model_ready(
    index: int,
    closes: list[float],
    volumes: list[float],
    close_sums: list[float],
    volume_sums: list[float],
    high252: list[float | None],
    low252: list[float | None],
    pivot19: list[float | None],
) -> bool:
    ma50 = window_sum(close_sums, index - 49, index) / 50
    ma150 = window_sum(close_sums, index - 149, index) / 150
    ma200 = window_sum(close_sums, index - 199, index) / 200
    ma200_20_ago = window_sum(close_sums, index - 219, index - 20) / 200
    close = closes[index]
    if not (close > ma150 and close > ma200 and ma50 > ma150 > ma200 and ma200 > ma200_20_ago):
        return False
    high52 = high252[index]
    low52 = low252[index]
    if high52 is None or low52 is None:
        return False
    if close < high52 * 0.75 or close < low52 * 1.30:
        return False
    pivot = pivot19[index]
    if pivot is None:
        return False
    avg_vol_5 = window_sum(volume_sums, index - 5, index - 1) / 5
    return close > pivot and avg_vol_5 > 0 and volumes[index] / avg_vol_5 >= 1.5


def evaluate_event(symbol: str, name: str, bars: list[Bar], signal_index: int, horizon: int, result) -> Event:
    signal = result.signal
    entry_index = signal_index + 1
    entry_bar = bars[entry_index]
    entry = max(float(signal.pivot_price), entry_bar.open)
    exit_index = min(len(bars) - 1, signal_index + horizon)
    future = bars[entry_index : exit_index + 1]
    peak_bar = max(future, key=lambda bar: bar.high)
    trough = min(bar.low for bar in future)
    stop = float(signal.stop_price)
    close_ret = future[-1].close / entry - 1
    rs = detail(signal.evidence, "MINERVINI_SEPA_RS_006", "rs")
    return Event(
        symbol=symbol,
        name=name,
        confidence=signal.confidence.value,
        signal_date=bars[signal_index].timestamp.isoformat(),
        entry_date=entry_bar.timestamp.isoformat(),
        entry=entry,
        pivot=float(signal.pivot_price),
        stop=stop,
        peak_date=peak_bar.timestamp.isoformat(),
        peak=peak_bar.high,
        runup=peak_bar.high / entry - 1,
        max_dd=trough / entry - 1,
        close_ret=close_ret,
        stop_hit=any(bar.low <= stop for bar in future),
        wyckoff=str(signal.details.get("wyckoff_phase", "")),
        rs=float(rs) if isinstance(rs, (int, float)) else None,
    )


def detail(evidence, rule_id: str, key: str):
    for item in evidence:
        if item.rule_id == rule_id:
            return item.details.get(key)
    return None


def write_report(path: Path, events: list[Event], start_date, max_date, universe: int, approx_candidate_days: int, horizon: int) -> None:
    runners = [event for event in events if event.runup >= 0.10]
    stopped = [event for event in events if event.stop_hit]
    lines = [
        "# Recent Year Model Backtest",
        "",
        f"- Period: `{start_date}` to `{max_date}`",
        f"- Universe: `{universe}` symbols",
        f"- Horizon: `{horizon}` trading days after next-day entry",
        f"- Approx candidate days: `{approx_candidate_days}`",
        f"- Confirmed FULL/HALF events: `{len(events)}`",
        f"- Events with run-up >= 10%: `{len(runners)}`",
        f"- Stop-hit events: `{len(stopped)}`",
        "- Entry model: next trading day at `max(pivot, open)`, no slippage/fees/limit-up fill constraints.",
        "",
    ]
    if events:
        lines.extend(
            [
                "## Metrics",
                "",
                f"- Win/run-up >= 10% rate: `{len(runners) / len(events):.2%}`",
                f"- Stop-hit rate: `{len(stopped) / len(events):.2%}`",
                f"- Median run-up: `{median(event.runup for event in events):.2%}`",
                f"- Median max drawdown: `{median(event.max_dd for event in events):.2%}`",
                f"- Median 20d close return: `{median(event.close_ret for event in events):.2%}`",
                "",
                "## By Confidence",
                "",
            ]
        )
        for confidence, count in Counter(event.confidence for event in events).most_common():
            group = [event for event in events if event.confidence == confidence]
            lines.append(
                f"- `{confidence}`: {count}, runner_rate={sum(event.runup >= 0.10 for event in group) / count:.2%}, "
                f"median_runup={median(event.runup for event in group):.2%}, stop_hit={sum(event.stop_hit for event in group) / count:.2%}"
            )
    top = sorted(events, key=lambda event: event.runup, reverse=True)[:80]
    lines.extend(["", "## Top Events", "", event_table_header()])
    lines.extend(event_row(event) for event in top)
    path.write_text("\n".join(lines), encoding="utf-8")


def write_practical_report(path: Path, events: list[Event], start_date, max_date, horizon: int) -> None:
    lines = [
        "# Recent Year Practical Potential Shortlist",
        "",
        f"- Period: `{start_date}` to `{max_date}`",
        f"- Filter: exclude ST names, 920 symbols, and STAR Market 688/689 symbols; require run-up >= 10% and no initial stop hit in {horizon} trading days.",
        "",
        event_table_header(),
    ]
    lines.extend(event_row(event) for event in events[:50])
    path.write_text("\n".join(lines), encoding="utf-8")


def event_table_header() -> str:
    return "| Symbol | Name | Conf | Signal | Entry Date | Entry | Pivot | Stop | Peak Date | Run-up | Max DD | 20d Close Ret | Stop Hit | Wyckoff | RS |\n|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---:|"


def event_row(event: Event) -> str:
    rs = "" if event.rs is None else f"{event.rs:.4f}"
    return (
        f"| {event.symbol} | {event.name} | {event.confidence} | {event.signal_date} | {event.entry_date} | "
        f"{event.entry:.4f} | {event.pivot:.4f} | {event.stop:.4f} | {event.peak_date} | "
        f"{event.runup:.2%} | {event.max_dd:.2%} | {event.close_ret:.2%} | {event.stop_hit} | {event.wyckoff} | {rs} |"
    )


if __name__ == "__main__":
    main()
