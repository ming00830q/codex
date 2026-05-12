from __future__ import annotations

from statistics import mean

from trade_tool.models import Bar, RuleType, VCPPattern
from trade_tool.rules import ADAPTED_SOURCE, MINERVINI_SOURCE, evidence


class VCPDetector:
    def __init__(self, min_contractions: int = 2, breakout_volume_ratio: float = 1.5) -> None:
        self.min_contractions = min_contractions
        self.breakout_volume_ratio = breakout_volume_ratio

    def detect(self, symbol: str, bars: list[Bar]) -> VCPPattern | None:
        module = "VCPDetector"
        if len(bars) < 80:
            return None
        recent = bars[-80:]
        pivots = _swing_points(recent)
        contractions = _contractions_from_swings(pivots)
        if len(contractions) < self.min_contractions:
            return None
        last_contractions = contractions[-4:]
        decreasing = all(left >= right for left, right in zip(last_contractions, last_contractions[1:]))
        avg_vol_50 = mean(bar.volume for bar in recent[-50:])
        avg_vol_10 = mean(bar.volume for bar in recent[-10:])
        volume_dry_up = avg_vol_10 < avg_vol_50
        pivot_price = max(bar.high for bar in recent[-20:-1])
        avg_vol_5 = mean(bar.volume for bar in bars[-6:-1]) if len(bars) >= 6 else None
        breakout_ratio = bars[-1].volume / avg_vol_5 if avg_vol_5 else None
        breakout = bars[-1].close > pivot_price and breakout_ratio is not None and breakout_ratio >= self.breakout_volume_ratio
        evidences = [
            evidence("MINERVINI_VCP_CONTRACTION_001", MINERVINI_SOURCE, "第6章", module, decreasing, {"contractions": last_contractions}),
            evidence("MINERVINI_VCP_VOLUME_DRY_002", MINERVINI_SOURCE, "第6章", module, volume_dry_up, {"avg_vol_10": avg_vol_10, "avg_vol_50": avg_vol_50}),
            evidence("MINERVINI_VCP_PIVOT_BREAK_003", MINERVINI_SOURCE, "第6-7章", module, breakout, {"pivot": pivot_price, "close": bars[-1].close}),
            evidence(
                "ADAPTED_VCP_BREAKOUT_VOLUME_004",
                ADAPTED_SOURCE,
                "用户确认：突破日量能 > 前5日均量150%，后续精校",
                module,
                breakout_ratio is not None and breakout_ratio >= self.breakout_volume_ratio,
                {"ratio": breakout_ratio, "threshold": self.breakout_volume_ratio},
                RuleType.ADAPTED,
            ),
        ]
        if not (decreasing and volume_dry_up and breakout):
            return None
        return VCPPattern(symbol, pivot_price, last_contractions, volume_dry_up, breakout_ratio, evidences)

    def diagnose(self, symbol: str, bars: list[Bar]):
        module = "VCPDetector"
        if len(bars) < 80:
            return [evidence("MINERVINI_VCP_READY_000", MINERVINI_SOURCE, "第6章", module, False, {"reason": "insufficient_data", "bars": len(bars)})]
        recent = bars[-80:]
        pivots = _swing_points(recent)
        contractions = _contractions_from_swings(pivots)
        last_contractions = contractions[-4:]
        decreasing = len(last_contractions) >= self.min_contractions and all(left >= right for left, right in zip(last_contractions, last_contractions[1:]))
        avg_vol_50 = mean(bar.volume for bar in recent[-50:])
        avg_vol_10 = mean(bar.volume for bar in recent[-10:])
        volume_dry_up = avg_vol_10 < avg_vol_50
        pivot_price = max(bar.high for bar in recent[-20:-1])
        avg_vol_5 = mean(bar.volume for bar in bars[-6:-1]) if len(bars) >= 6 else None
        breakout_ratio = bars[-1].volume / avg_vol_5 if avg_vol_5 else None
        breakout = bars[-1].close > pivot_price and breakout_ratio is not None and breakout_ratio >= self.breakout_volume_ratio
        return [
            evidence("MINERVINI_VCP_READY_000", MINERVINI_SOURCE, "第6章", module, decreasing and volume_dry_up and breakout, {"pivot": pivot_price, "close": bars[-1].close}),
            evidence("MINERVINI_VCP_CONTRACTION_001", MINERVINI_SOURCE, "第6章", module, decreasing, {"contractions": last_contractions, "min_contractions": self.min_contractions}),
            evidence("MINERVINI_VCP_VOLUME_DRY_002", MINERVINI_SOURCE, "第6章", module, volume_dry_up, {"avg_vol_10": avg_vol_10, "avg_vol_50": avg_vol_50}),
            evidence("MINERVINI_VCP_PIVOT_BREAK_003", MINERVINI_SOURCE, "第6-7章", module, breakout, {"pivot": pivot_price, "close": bars[-1].close}),
            evidence(
                "ADAPTED_VCP_BREAKOUT_VOLUME_004",
                ADAPTED_SOURCE,
                "用户确认：突破日量能 > 前5日均量150%，后续精校",
                module,
                breakout_ratio is not None and breakout_ratio >= self.breakout_volume_ratio,
                {"ratio": breakout_ratio, "threshold": self.breakout_volume_ratio},
                RuleType.ADAPTED,
            ),
        ]


def _swing_points(bars: list[Bar], span: int = 3) -> list[tuple[str, int, float]]:
    points: list[tuple[str, int, float]] = []
    for index in range(span, len(bars) - span):
        high = bars[index].high
        low = bars[index].low
        if high == max(bar.high for bar in bars[index - span : index + span + 1]):
            points.append(("H", index, high))
        if low == min(bar.low for bar in bars[index - span : index + span + 1]):
            points.append(("L", index, low))
    return sorted(points, key=lambda item: item[1])


def _contractions_from_swings(points: list[tuple[str, int, float]]) -> list[float]:
    contractions: list[float] = []
    last_high: float | None = None
    for kind, _, value in points:
        if kind == "H":
            last_high = value
        elif kind == "L" and last_high:
            contractions.append(max(0.0, (last_high - value) / last_high))
            last_high = None
    return contractions
