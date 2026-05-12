from __future__ import annotations

from trade_tool.models import Bar, PositionPlan, Signal, SignalConfidence, StopPlan
from trade_tool.rules import MINERVINI_SOURCE, WYCKOFF_SOURCE, evidence


class RiskPositionEngine:
    def __init__(self, account_risk_pct: float = 0.01, max_stop_pct: float = 0.10) -> None:
        self.account_risk_pct = account_risk_pct
        self.max_stop_pct = max_stop_pct

    def calculate_initial_stop(self, signal: Signal, bars: list[Bar]) -> StopPlan:
        if signal.pivot_price is None:
            raise ValueError("pivot price required")
        recent_low = min(bar.low for bar in bars[-20:])
        percent_stop = signal.pivot_price * (1 - self.max_stop_pct)
        stop_price = max(recent_low, percent_stop)
        risk = signal.pivot_price - stop_price
        evidences = [
            evidence("MINERVINI_RISK_MAX_LOSS_001", MINERVINI_SOURCE, "第2章", "RiskPositionEngine", percent_stop <= signal.pivot_price, {"max_stop_pct": self.max_stop_pct}),
            evidence("WYCKOFF_STRUCTURE_STOP_002", WYCKOFF_SOURCE, "第5章 page 135-139", "RiskPositionEngine", True, {"recent_low": recent_low}),
        ]
        return StopPlan(stop_price, "conservative_nearer_of_percent_or_structure", risk, evidences)

    def calculate_position_size(self, equity: float, entry: float, stop: float, confidence: SignalConfidence) -> PositionPlan:
        if entry <= stop:
            return PositionPlan(0, 0.0, 0.0, confidence)
        multiplier = 0.5 if confidence == SignalConfidence.HALF else 1.0 if confidence == SignalConfidence.FULL else 0.0
        risk_amount = equity * self.account_risk_pct * multiplier
        shares = int(risk_amount / (entry - stop))
        return PositionPlan(shares, risk_amount, shares * entry, confidence)
