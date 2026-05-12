from __future__ import annotations

from trade_tool.models import OrderFlowSnapshot
from trade_tool.rules import WYCKOFF_SOURCE, evidence


class OrderFlowEngine:
    def unavailable(self, symbol: str) -> OrderFlowSnapshot:
        return OrderFlowSnapshot(
            symbol=symbol,
            available=False,
            evidence=[evidence("WYCKOFF_ORDER_FLOW_CONTEXT_REQUIRED_001", WYCKOFF_SOURCE, "第2章 page 057；第5章 page 117", "OrderFlowEngine", True, {"status": "unavailable_daily_mode"})],
        )
