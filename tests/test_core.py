from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from trade_tool.models import Bar, SignalConfidence
from trade_tool.pipeline import DailyScanPipeline
from trade_tool.reports.markdown import write_scan_report
from trade_tool.rules import MINERVINI_SOURCE, WYCKOFF_SOURCE
from trade_tool.storage import init_db, insert_bars, insert_signal, load_bars_for_symbols
from trade_tool.strategy.sepa import SEPATrendFilter
from trade_tool.strategy.volume_profile import VolumeProfileEngine


def make_bars(symbol: str = "T") -> list[Bar]:
    bars: list[Bar] = []
    price = 10.0
    start = date(2024, 1, 1)
    for index in range(280):
        price *= 1.004
        bars.append(
            Bar(
                symbol=symbol,
                timestamp=start + timedelta(days=index),
                open=price * 0.99,
                high=price * 1.02,
                low=price * 0.98,
                close=price,
                volume=1_000_000 + index * 1000,
            )
        )
    return bars


class CoreTests(unittest.TestCase):
    def test_sepa_emits_rule_evidence(self) -> None:
        result = SEPATrendFilter().evaluate("T", make_bars())
        self.assertTrue(result.evidence)
        self.assertTrue(any(item.rule_id.startswith("MINERVINI_SEPA") for item in result.evidence))

    def test_volume_profile_has_source_evidence(self) -> None:
        profile = VolumeProfileEngine().build_profile("T", make_bars()[-120:])
        self.assertGreater(profile.poc, 0)
        self.assertTrue(all(item.source.startswith("《威科夫2.0") for item in profile.evidence))

    def test_pipeline_signal_has_mandatory_evidence(self) -> None:
        signal = DailyScanPipeline().scan_symbol("T", make_bars()).signal
        self.assertTrue(signal.evidence)
        self.assertIn(signal.confidence, set(SignalConfidence))

    def test_storage_rejects_signal_without_evidence(self) -> None:
        signal = DailyScanPipeline().scan_symbol("T", make_bars()).signal
        signal.evidence = []
        with tempfile.NamedTemporaryFile() as handle:
            init_db(handle.name)
            with self.assertRaises(ValueError):
                insert_signal(handle.name, signal)

    def test_insert_signal_upserts_same_symbol_timestamp_trigger(self) -> None:
        signal = DailyScanPipeline().scan_symbol("T", make_bars()).signal
        with tempfile.NamedTemporaryFile() as handle:
            init_db(handle.name)
            insert_signal(handle.name, signal)
            signal.details["rerun"] = True
            insert_signal(handle.name, signal)
            import sqlite3

            with sqlite3.connect(handle.name) as conn:
                count = conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
                details_json = conn.execute("SELECT details_json FROM signals").fetchone()[0]
            self.assertEqual(count, 1)
            self.assertIn("rerun", details_json)

    def test_load_bars_for_symbols_groups_and_sorts(self) -> None:
        bars_a = make_bars("A")[:3]
        bars_b = make_bars("B")[:2]
        with tempfile.NamedTemporaryFile() as handle:
            init_db(handle.name)
            insert_bars(handle.name, [bars_a[2], bars_b[1], bars_a[0], bars_b[0], bars_a[1]])
            grouped = load_bars_for_symbols(handle.name, ["B", "A", "MISSING"], chunk_size=1)
        self.assertEqual([bar.symbol for bar in grouped["A"]], ["A", "A", "A"])
        self.assertEqual([bar.timestamp for bar in grouped["A"]], sorted(bar.timestamp for bar in bars_a))
        self.assertEqual(len(grouped["B"]), 2)
        self.assertEqual(grouped["MISSING"], [])

    def test_reports_and_sources_are_readable_utf8(self) -> None:
        self.assertIn("股票魔法师", MINERVINI_SOURCE)
        self.assertIn("威科夫", WYCKOFF_SOURCE)
        result = DailyScanPipeline().scan_symbol("T", make_bars())
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "scan.md"
            write_scan_report(path, [result])
            text = path.read_text(encoding="utf-8")
        self.assertIn("《股票魔法师2", text)
        self.assertIn("《威科夫2.0", text)
        self.assertNotIn("ã€", text)
        self.assertNotIn("ç¬", text)


if __name__ == "__main__":
    unittest.main()
