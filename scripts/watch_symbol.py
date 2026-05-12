from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from trade_tool.models import Market
from trade_tool.storage import load_bars
from trade_tool.pipeline import DailyScanPipeline


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="data/a_share.sqlite")
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--benchmark", default="000300")
    parser.add_argument("--report-dir", default="reports/watch")
    args = parser.parse_args()

    with sqlite3.connect(args.db) as conn:
        row = conn.execute("SELECT name FROM symbols WHERE symbol = ?", (args.symbol,)).fetchone()
        name = row[0] if row else ""
    bars = load_bars(args.db, args.symbol, Market.A_SHARE)
    benchmark = load_bars(args.db, args.benchmark, Market.A_SHARE)
    if not bars:
        raise SystemExit(f"no bars for {args.symbol}")

    result = DailyScanPipeline().scan_symbol(args.symbol, bars, benchmark)
    signal = result.signal
    latest = bars[-1]
    evidence = {item.rule_id: item for item in signal.evidence}
    pivot = _detail(evidence, "MINERVINI_VCP_READY_000", "pivot") or signal.pivot_price
    vol_ratio = _detail(evidence, "ADAPTED_VCP_BREAKOUT_VOLUME_004", "ratio")
    rs = _detail(evidence, "MINERVINI_SEPA_RS_006", "rs")
    gap = None if not pivot else (float(pivot) - latest.close) / latest.close * 100
    stop_watch = min(bar.low for bar in bars[-10:])
    structure_stop = min(bar.low for bar in bars[-20:])

    report_dir = Path(args.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    report = report_dir / f"{args.symbol}_{latest.timestamp}.md"
    latest_report = report_dir / f"{args.symbol}_latest.md"

    lines = [
        f"# Watch Report: {args.symbol} {name}",
        "",
        f"- Generated at: `{datetime.now().isoformat(timespec='seconds')}`",
        f"- Data date: `{latest.timestamp}`",
        f"- Confidence: `{signal.confidence.value}`",
        f"- Trigger: `{signal.entry_trigger}`",
        "",
        "## Key Levels",
        "",
        f"- Current close: `{latest.close:.4f}`",
        f"- Latest high / low: `{latest.high:.4f}` / `{latest.low:.4f}`",
        f"- Pivot: `{_fmt(pivot)}`",
        f"- Gap to Pivot: `{_fmt(gap)}%`",
        f"- 10-day low watch line: `{stop_watch:.4f}`",
        f"- 20-day structure low: `{structure_stop:.4f}`",
        "",
        "## Model State",
        "",
        f"- RS: `{_fmt(rs)}`",
        f"- Breakout volume ratio: `{_fmt(vol_ratio)}`",
        f"- Wyckoff phase: `{signal.details.get('wyckoff_phase', '')}`",
        f"- Profile POC: `{_fmt(signal.details.get('profile_poc'))}`",
        "",
        "## Failed / Missing Conditions",
        "",
    ]
    failed = [item for item in signal.evidence if not item.passed]
    if failed:
        for item in failed:
            lines.append(f"- `{item.rule_id}` {item.chapter_or_page} details={item.details}")
    else:
        lines.append("- None")
    lines.extend(
        [
            "",
            "## Observation",
            "",
            observation(signal.confidence.value, latest.close, pivot, gap, vol_ratio, stop_watch),
        ]
    )
    text = "\n".join(lines) + "\n"
    report.write_text(text, encoding="utf-8")
    latest_report.write_text(text, encoding="utf-8")
    print(report)


def _detail(evidence: dict, rule_id: str, key: str):
    item = evidence.get(rule_id)
    if not item:
        return None
    return item.details.get(key)


def _fmt(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def observation(confidence: str, close: float, pivot, gap, vol_ratio, stop_watch: float) -> str:
    if confidence in {"FULL", "HALF"}:
        return "模型已升级为可交易信号级别；仍需人工复核涨跌停、滑点、盘口和仓位风险。"
    if pivot is not None and isinstance(gap, (int, float)) and gap < -2:
        return "价格已明显越过 Pivot，不追高；重点等待回踩 Pivot 后缩量确认。"
    if pivot is not None and isinstance(gap, (int, float)) and abs(gap) <= 2:
        if isinstance(vol_ratio, (int, float)) and vol_ratio >= 1.5:
            return "价格贴近 Pivot 且量能达到阈值，但收盘确认或结构测试仍未完整满足；继续重点观察。"
        return "价格贴近 Pivot，但量能确认不足；等待放量突破或缩量回踩。"
    if close < stop_watch:
        return "价格跌破近 10 日观察线，短线结构转弱，降低观察优先级。"
    return "仍在观察池，等待 VCP/Pivot/量能条件进一步收敛。"


if __name__ == "__main__":
    main()
