from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterable

from datetime import datetime

from .models import Bar, Market, RuleEvidence, Signal, Trade

SCHEMA = """
CREATE TABLE IF NOT EXISTS symbols (
    symbol TEXT PRIMARY KEY,
    market TEXT NOT NULL,
    exchange TEXT,
    name TEXT,
    currency TEXT,
    timezone TEXT
);

CREATE TABLE IF NOT EXISTS ohlcv_bars (
    symbol TEXT NOT NULL,
    market TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL NOT NULL,
    amount REAL,
    adjusted_close REAL,
    source TEXT,
    PRIMARY KEY(symbol, market, timeframe, timestamp)
);

CREATE TABLE IF NOT EXISTS rule_evidence (
    evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    source TEXT NOT NULL,
    chapter_or_page TEXT NOT NULL,
    module TEXT NOT NULL,
    passed INTEGER NOT NULL,
    score REAL,
    details_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS signals (
    signal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    confidence TEXT NOT NULL,
    direction TEXT NOT NULL,
    entry_trigger TEXT NOT NULL,
    pivot_price REAL,
    stop_price REAL,
    position_fraction REAL NOT NULL,
    details_json TEXT NOT NULL,
    evidence_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trades (
    trade_id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    entry_time TEXT NOT NULL,
    entry_price REAL NOT NULL,
    shares INTEGER NOT NULL,
    initial_stop REAL NOT NULL,
    entry_reason TEXT NOT NULL,
    exit_time TEXT,
    exit_price REAL,
    exit_reason TEXT,
    pnl_amount REAL,
    r_multiple REAL,
    evidence_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS backtest_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    strategy_name TEXT NOT NULL,
    market TEXT NOT NULL,
    params_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL
);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path: str | Path) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)
        _migrate_signals_unique_index(conn)


def _migrate_signals_unique_index(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        DELETE FROM signals
        WHERE signal_id NOT IN (
            SELECT MAX(signal_id)
            FROM signals
            GROUP BY symbol, timestamp, entry_trigger
        )
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS ux_signals_symbol_timestamp_trigger
        ON signals(symbol, timestamp, entry_trigger)
        """
    )


def evidence_to_dict(item: RuleEvidence) -> dict:
    return {
        "rule_id": item.rule_id,
        "rule_type": item.rule_type.value,
        "source": item.source,
        "chapter_or_page": item.chapter_or_page,
        "module": item.module,
        "passed": item.passed,
        "score": item.score,
        "details": item.details,
    }


def insert_bars(path: str | Path, bars: Iterable[Bar], timeframe: str = "1d") -> None:
    with connect(path) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO ohlcv_bars
            (symbol, market, timeframe, timestamp, open, high, low, close, volume, amount, adjusted_close, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    bar.symbol,
                    bar.market.value,
                    timeframe,
                    bar.timestamp.isoformat(),
                    bar.open,
                    bar.high,
                    bar.low,
                    bar.close,
                    bar.volume,
                    bar.amount,
                    bar.adjusted_close,
                    bar.source,
                )
                for bar in bars
            ],
        )


def upsert_symbols(path: str | Path, symbols: Iterable[dict[str, str]], market: Market = Market.A_SHARE) -> None:
    with connect(path) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO symbols (symbol, market, exchange, name, currency, timezone)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    item["symbol"],
                    market.value,
                    item.get("exchange"),
                    item.get("name"),
                    item.get("currency", "CNY"),
                    item.get("timezone", "Asia/Shanghai"),
                )
                for item in symbols
            ],
        )


def list_symbols(path: str | Path, market: Market = Market.A_SHARE, limit: int | None = None) -> list[str]:
    sql = "SELECT symbol FROM symbols WHERE market = ? ORDER BY symbol"
    params: list[object] = [market.value]
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)
    with connect(path) as conn:
        return [str(row["symbol"]) for row in conn.execute(sql, params).fetchall()]


def symbol_names(path: str | Path, market: Market = Market.A_SHARE) -> dict[str, str]:
    with connect(path) as conn:
        rows = conn.execute("SELECT symbol, name FROM symbols WHERE market = ?", (market.value,)).fetchall()
    return {str(row["symbol"]): str(row["name"] or "") for row in rows}


def load_bars(path: str | Path, symbol: str, market: Market = Market.A_SHARE, timeframe: str = "1d") -> list[Bar]:
    with connect(path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM ohlcv_bars
            WHERE symbol = ? AND market = ? AND timeframe = ?
            ORDER BY timestamp
            """,
            (symbol, market.value, timeframe),
        ).fetchall()
    return [_row_to_bar(row) for row in rows]


def load_bars_for_symbols(
    path: str | Path,
    symbols: Iterable[str],
    market: Market = Market.A_SHARE,
    timeframe: str = "1d",
    chunk_size: int = 500,
) -> dict[str, list[Bar]]:
    requested = [symbol for symbol in symbols if symbol]
    bars_by_symbol: dict[str, list[Bar]] = {symbol: [] for symbol in requested}
    if not requested:
        return bars_by_symbol
    with connect(path) as conn:
        for start in range(0, len(requested), chunk_size):
            chunk = requested[start : start + chunk_size]
            placeholders = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"""
                SELECT * FROM ohlcv_bars
                WHERE market = ? AND timeframe = ? AND symbol IN ({placeholders})
                ORDER BY symbol, timestamp
                """,
                [market.value, timeframe, *chunk],
            ).fetchall()
            for row in rows:
                bars_by_symbol[str(row["symbol"])].append(_row_to_bar(row))
    return bars_by_symbol


def _row_to_bar(row: sqlite3.Row) -> Bar:
    return Bar(
        symbol=row["symbol"],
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


def insert_signal(path: str | Path, signal: Signal) -> None:
    if not signal.evidence:
        raise ValueError("Rule Evidence is mandatory for tradable signals")
    with connect(path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO signals
            (symbol, timestamp, confidence, direction, entry_trigger, pivot_price, stop_price,
             position_fraction, details_json, evidence_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                signal.symbol,
                signal.timestamp.isoformat(),
                signal.confidence.value,
                signal.direction,
                signal.entry_trigger,
                signal.pivot_price,
                signal.stop_price,
                signal.position_fraction,
                json.dumps(signal.details, ensure_ascii=False),
                json.dumps([evidence_to_dict(item) for item in signal.evidence], ensure_ascii=False),
            ),
        )


def insert_trade(path: str | Path, trade: Trade) -> None:
    if not trade.evidence:
        raise ValueError("Rule Evidence is mandatory for trades")
    with connect(path) as conn:
        conn.execute(
            """
            INSERT INTO trades
            (symbol, entry_time, entry_price, shares, initial_stop, entry_reason, exit_time,
             exit_price, exit_reason, pnl_amount, r_multiple, evidence_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trade.symbol,
                trade.entry_time.isoformat(),
                trade.entry_price,
                trade.shares,
                trade.initial_stop,
                trade.entry_reason,
                trade.exit_time.isoformat() if trade.exit_time else None,
                trade.exit_price,
                trade.exit_reason,
                trade.pnl_amount,
                trade.r_multiple,
                json.dumps([evidence_to_dict(item) for item in trade.evidence], ensure_ascii=False),
            ),
        )
