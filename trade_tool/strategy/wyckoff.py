from __future__ import annotations

from trade_tool.indicators import closes, max_drawdown_from_peak, sma
from trade_tool.models import Bar, WyckoffContext
from trade_tool.rules import WYCKOFF_SOURCE, evidence


class WyckoffStructureAnalyzer:
    def analyze_context(self, symbol: str, bars: list[Bar]) -> WyckoffContext:
        module = "WyckoffStructureAnalyzer"
        if len(bars) < 80:
            ev = [evidence("WYCKOFF_CONTEXT_DATA_001", WYCKOFF_SOURCE, "第5章 page 115", module, False, {"bars": len(bars)})]
            return WyckoffContext(symbol, "unknown", "neutral", [], "unknown", ev)
        values = closes(bars)
        ma20 = sma(values, 20)[-1]
        ma50 = sma(values, 50)[-1]
        recent = bars[-60:]
        prior = bars[-120:-60] if len(bars) >= 120 else bars[: -60]
        recent_range = (max(bar.high for bar in recent) - min(bar.low for bar in recent)) / values[-1]
        prior_trend_down = bool(prior and prior[-1].close < prior[0].close)
        prior_trend_up = bool(prior and prior[-1].close > prior[0].close)
        breakout_up = values[-1] > max(bar.high for bar in recent[:-1]) if len(recent) > 1 else False
        breakout_down = values[-1] < min(bar.low for bar in recent[:-1]) if len(recent) > 1 else False
        volume_recent = sum(bar.volume for bar in recent[-10:]) / 10
        volume_base = sum(bar.volume for bar in recent[:30]) / 30
        volume_decline = volume_recent < volume_base
        events: list[str] = []
        if prior_trend_down and recent_range < 0.35:
            phase = "accumulation"
            bias = "bullish" if breakout_up or (ma20 and ma50 and ma20 > ma50) else "neutral"
            if volume_decline:
                events.append("supply_dry_up_test")
            if breakout_up:
                events.append("SOS_candidate")
        elif prior_trend_up and recent_range < 0.35:
            phase = "distribution"
            bias = "bearish" if breakout_down or (ma20 and ma50 and ma20 < ma50) else "neutral"
            if breakout_down:
                events.append("markdown_candidate")
        elif ma20 and ma50 and ma20 > ma50:
            phase = "markup"
            bias = "bullish"
        elif ma20 and ma50 and ma20 < ma50:
            phase = "markdown"
            bias = "bearish"
        else:
            phase = "range"
            bias = "neutral"
        breakout_test_status = "breakout_confirmed" if breakout_up else "no_breakout"
        dd = max_drawdown_from_peak(values[-60:])
        evidences = [
            evidence("WYCKOFF_CONTEXT_CAUSE_EFFECT_001", WYCKOFF_SOURCE, "第5章 page 115", module, phase in {"accumulation", "markup"}, {"phase": phase, "bias": bias}),
            evidence("WYCKOFF_CONTEXT_BACKGROUND_002", WYCKOFF_SOURCE, "第5章 page 115-116", module, bias != "bearish", {"bias": bias}),
            evidence("WYCKOFF_CONTEXT_BREAK_TEST_003", WYCKOFF_SOURCE, "第5章 page 130-141", module, breakout_test_status == "breakout_confirmed" or bias == "neutral", {"status": breakout_test_status}),
        ]
        return WyckoffContext(symbol, phase, bias, events, breakout_test_status, evidences, {"recent_range": recent_range, "drawdown": dd, "volume_decline": volume_decline})
