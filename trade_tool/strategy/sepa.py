from __future__ import annotations

from trade_tool.indicators import closes, relative_strength, rolling_high, rolling_low, sma
from trade_tool.models import Bar, FilterResult
from trade_tool.rules import MINERVINI_SOURCE, evidence


class SEPATrendFilter:
    def __init__(self, rs_threshold: float = 0.0) -> None:
        self.rs_threshold = rs_threshold

    def evaluate(self, symbol: str, bars: list[Bar], benchmark: list[Bar] | None = None) -> FilterResult:
        values = closes(bars)
        module = "SEPATrendFilter"
        evidences = []
        if len(values) < 252:
            evidences.append(evidence("MINERVINI_SEPA_DATA_001", MINERVINI_SOURCE, "第6章", module, False, {"bars": len(values)}))
            return FilterResult(symbol, False, "insufficient_data", evidences)

        ma50 = sma(values, 50)[-1]
        ma150 = sma(values, 150)[-1]
        ma200_series = sma(values, 200)
        ma200 = ma200_series[-1]
        ma200_20_ago = ma200_series[-21] if len(ma200_series) >= 221 else None
        high52 = rolling_high(values, 252)[-1]
        low52 = rolling_low(values, 252)[-1]
        close = values[-1]

        price_above_long = ma150 is not None and ma200 is not None and close > ma150 and close > ma200
        ma_alignment = ma50 is not None and ma150 is not None and ma200 is not None and ma50 > ma150 > ma200
        ma200_rising = ma200 is not None and ma200_20_ago is not None and ma200 > ma200_20_ago
        near_high = high52 is not None and close >= high52 * 0.75
        away_low = low52 is not None and close >= low52 * 1.30
        rs_value = relative_strength(bars, benchmark) if benchmark else None
        rs_passed = True if rs_value is None else rs_value >= self.rs_threshold

        evidences.extend(
            [
                evidence("MINERVINI_SEPA_STAGE2_001", MINERVINI_SOURCE, "第6章", module, price_above_long, {"close": close, "ma150": ma150, "ma200": ma200}),
                evidence("MINERVINI_SEPA_MA_ALIGN_002", MINERVINI_SOURCE, "第6章", module, ma_alignment, {"ma50": ma50, "ma150": ma150, "ma200": ma200}),
                evidence("MINERVINI_SEPA_MA200_RISING_003", MINERVINI_SOURCE, "第6章", module, ma200_rising, {"ma200": ma200, "ma200_20_ago": ma200_20_ago}),
                evidence("MINERVINI_SEPA_52W_HIGH_004", MINERVINI_SOURCE, "第6章", module, near_high, {"close": close, "high52": high52, "threshold": 0.75}),
                evidence("MINERVINI_SEPA_52W_LOW_005", MINERVINI_SOURCE, "第6章", module, away_low, {"close": close, "low52": low52, "threshold": 1.30}),
                evidence("MINERVINI_SEPA_RS_006", MINERVINI_SOURCE, "第6章；待精校参数", module, rs_passed, {"rs": rs_value, "threshold": self.rs_threshold}),
            ]
        )
        passed = all(item.passed for item in evidences)
        stage = "stage_2" if passed else "not_stage_2"
        return FilterResult(
            symbol=symbol,
            passed=passed,
            stage=stage,
            evidence=evidences,
            metrics={"close": close, "ma50": ma50, "ma150": ma150, "ma200": ma200, "high52": high52, "low52": low52, "rs": rs_value},
        )
