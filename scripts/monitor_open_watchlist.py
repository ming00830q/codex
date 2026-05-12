from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from dataclasses import dataclass
from datetime import datetime, time as dtime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen


EASTMONEY_URL = "http://push2.eastmoney.com/api/qt/ulist.np/get"


@dataclass(frozen=True)
class WatchItem:
    symbol: str
    name: str
    group: str
    last_close: float
    pivot: float
    rs: float
    volume_ratio: float
    note: str


@dataclass
class Quote:
    symbol: str
    name: str
    price: float | None
    pct: float | None
    volume: float | None
    amount: float | None
    high: float | None
    low: float | None
    open: float | None
    previous_close: float | None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--watchlist", default="config/monday_open_watchlist_2026-05-11.csv")
    parser.add_argument("--out-dir", default="reports/open_monitor")
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--duration-minutes", type=int, default=150)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--market-hours-only", action="store_true")
    args = parser.parse_args()

    watchlist = read_watchlist(Path(args.watchlist))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = datetime.now().strftime("%Y-%m-%d")
    events_path = out_dir / f"events_{date_tag}.jsonl"
    snapshots_path = out_dir / f"snapshots_{date_tag}.csv"
    latest_path = out_dir / "latest.md"
    state_path = out_dir / "state.json"
    state = read_state(state_path)
    deadline = time.monotonic() + max(1, args.duration_minutes) * 60

    write_snapshot_header(snapshots_path)
    while True:
        now = datetime.now()
        if args.market_hours_only and not is_market_time(now):
            write_latest(latest_path, watchlist, {}, [], now, "outside market hours")
        else:
            quotes = fetch_quotes(watchlist)
            rows, events = evaluate(watchlist, quotes, state)
            append_snapshots(snapshots_path, rows, now)
            append_events(events_path, events, now)
            write_latest(latest_path, watchlist, quotes, events, now, "running")
            write_state(state_path, state)
            print(f"{now.isoformat(timespec='seconds')} quotes={len(quotes)} events={len(events)}", flush=True)

        if args.once or time.monotonic() >= deadline:
            break
        time.sleep(max(5, args.interval))


def read_watchlist(path: Path) -> list[WatchItem]:
    items: list[WatchItem] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            items.append(
                WatchItem(
                    symbol=row["symbol"].strip(),
                    name=row["name"].strip(),
                    group=row["group"].strip(),
                    last_close=float(row["last_close"]),
                    pivot=float(row["pivot"]),
                    rs=float(row["rs"]),
                    volume_ratio=float(row["volume_ratio"]),
                    note=row.get("note", "").strip(),
                )
            )
    return items


def fetch_quotes(watchlist: list[WatchItem]) -> dict[str, Quote]:
    secids = ",".join(secid(item.symbol) for item in watchlist)
    query = urlencode(
        {
            "fltt": "2",
            "invt": "2",
            "fields": "f12,f14,f2,f3,f5,f6,f15,f16,f17,f18",
            "secids": secids,
        }
    )
    request = Request(f"{EASTMONEY_URL}?{query}", headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=10) as response:
        payload = json.loads(response.read().decode("utf-8"))
    diff = (payload.get("data") or {}).get("diff") or []
    quotes: dict[str, Quote] = {}
    for item in diff:
        quote = Quote(
            symbol=str(item.get("f12") or ""),
            name=str(item.get("f14") or ""),
            price=clean_number(item.get("f2")),
            pct=clean_number(item.get("f3")),
            volume=clean_number(item.get("f5")),
            amount=clean_number(item.get("f6")),
            high=clean_number(item.get("f15")),
            low=clean_number(item.get("f16")),
            open=clean_number(item.get("f17")),
            previous_close=clean_number(item.get("f18")),
        )
        quotes[quote.symbol] = quote
    return quotes


def evaluate(
    watchlist: list[WatchItem],
    quotes: dict[str, Quote],
    state: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    for item in watchlist:
        quote = quotes.get(item.symbol)
        price = quote.price if quote else None
        high = quote.high if quote else None
        gap_to_pivot = None if price is None else (price - item.pivot) / item.pivot * 100
        high_to_pivot = None if high is None else (high - item.pivot) / item.pivot * 100
        status = classify(item, price, high)
        key = f"{item.symbol}:{status}"
        if status != "NO_QUOTE" and not state.get(key):
            if status in {"PIVOT_BREAK", "ABOVE_PIVOT", "RETEST_ZONE", "FAR_ABOVE", "NEAR_PIVOT"}:
                events.append(
                    {
                        "symbol": item.symbol,
                        "name": item.name,
                        "group": item.group,
                        "status": status,
                        "price": price,
                        "pivot": item.pivot,
                        "gap_to_pivot_pct": gap_to_pivot,
                        "note": item.note,
                    }
                )
                state[key] = True
        rows.append(
            {
                "symbol": item.symbol,
                "name": item.name,
                "group": item.group,
                "status": status,
                "price": price,
                "pct": quote.pct if quote else None,
                "open": quote.open if quote else None,
                "high": high,
                "low": quote.low if quote else None,
                "volume": quote.volume if quote else None,
                "amount": quote.amount if quote else None,
                "pivot": item.pivot,
                "gap_to_pivot_pct": gap_to_pivot,
                "high_to_pivot_pct": high_to_pivot,
                "rs": item.rs,
                "base_volume_ratio": item.volume_ratio,
                "note": item.note,
            }
        )
    return rows, events


def classify(item: WatchItem, price: float | None, high: float | None) -> str:
    if price is None:
        return "NO_QUOTE"
    gap = (price - item.pivot) / item.pivot * 100
    high_gap = -math.inf if high is None else (high - item.pivot) / item.pivot * 100
    if item.group == "retest":
        if abs(gap) <= 1.0:
            return "RETEST_ZONE"
        if gap > 6.0:
            return "FAR_ABOVE"
        return "RETEST_WAIT"
    if price >= item.pivot and high_gap >= 0:
        return "PIVOT_BREAK"
    if -1.0 <= gap < 0:
        return "NEAR_PIVOT"
    if gap < -4.0:
        return "WEAK_BELOW"
    return "WAIT"


def write_latest(
    path: Path,
    watchlist: list[WatchItem],
    quotes: dict[str, Quote],
    events: list[dict[str, Any]],
    now: datetime,
    status: str,
) -> None:
    lines = [
        "# Open Watch Monitor",
        "",
        f"- Generated at: `{now.isoformat(timespec='seconds')}`",
        f"- Status: `{status}`",
        "- Source: Eastmoney quote snapshot",
        "- Meaning: model observation only, not trading advice",
        "",
    ]
    if events:
        lines.extend(["## New Events", ""])
        for event in events:
            lines.append(
                f"- `{event['status']}` {event['symbol']} {event['name']} "
                f"price={fmt(event['price'])} pivot={fmt(event['pivot'])} "
                f"gap={fmt(event['gap_to_pivot_pct'])}%"
            )
        lines.append("")

    lines.extend(
        [
            "## Snapshot",
            "",
            "| Group | Symbol | Name | Status | Price | Chg% | Pivot | Gap% | High | Volume | BaseVolRatio | Note |",
            "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for item in watchlist:
        quote = quotes.get(item.symbol)
        price = quote.price if quote else None
        high = quote.high if quote else None
        gap = None if price is None else (price - item.pivot) / item.pivot * 100
        status_text = classify(item, price, high)
        lines.append(
            f"| {item.group} | {item.symbol} | {item.name} | {status_text} | "
            f"{fmt(price)} | {fmt(quote.pct if quote else None)} | {item.pivot:.4f} | "
            f"{fmt(gap)} | {fmt(high)} | {fmt(quote.volume if quote else None)} | "
            f"{item.volume_ratio:.4f} | {item.note} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def append_snapshots(path: Path, rows: list[dict[str, Any]], now: datetime) -> None:
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["timestamp", *rows[0].keys()] if rows else ["timestamp"])
        for row in rows:
            writer.writerow({"timestamp": now.isoformat(timespec="seconds"), **row})


def write_snapshot_header(path: Path) -> None:
    if path.exists() and path.stat().st_size > 0:
        return
    fields = [
        "timestamp",
        "symbol",
        "name",
        "group",
        "status",
        "price",
        "pct",
        "open",
        "high",
        "low",
        "volume",
        "amount",
        "pivot",
        "gap_to_pivot_pct",
        "high_to_pivot_pct",
        "rs",
        "base_volume_ratio",
        "note",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.DictWriter(handle, fieldnames=fields).writeheader()


def append_events(path: Path, events: list[dict[str, Any]], now: datetime) -> None:
    if not events:
        return
    with path.open("a", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps({"timestamp": now.isoformat(timespec="seconds"), **event}, ensure_ascii=False) + "\n")


def read_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def write_state(path: Path, state: dict[str, Any]) -> None:
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def secid(symbol: str) -> str:
    prefix = "1" if symbol.startswith("6") else "0"
    return f"{prefix}.{symbol}"


def clean_number(value: Any) -> float | None:
    if value in (None, "-", ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(value: float | None) -> str:
    if value is None:
        return ""
    if abs(value) >= 100000:
        return f"{value:.0f}"
    return f"{value:.4f}"


def is_market_time(now: datetime) -> bool:
    t = now.time()
    return dtime(9, 25) <= t <= dtime(11, 35) or dtime(12, 55) <= t <= dtime(15, 5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
