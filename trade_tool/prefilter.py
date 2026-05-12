from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean

from .indicators import closes, rolling_high, rolling_low, sma
from .models import Bar


@dataclass
class PrefilterConfig:
    min_bars: int = 252
    min_price: float | None = None
    min_avg_amount_60: float = 50_000_000
    require_price_above_200: bool = True
    require_ma_alignment: bool = True
    require_ma200_rising: bool = True
    min_52w_high_ratio: float = 0.75
    min_52w_low_ratio: float = 1.30
    require_positive_rs: bool = True


@dataclass
class PrefilterResult:
    symbol: str
    passed: bool
    failed_reasons: list[str] = field(default_factory=list)
    risk_tags: list[str] = field(default_factory=list)
    metrics: dict[str, float | str | None] = field(default_factory=dict)


class ASharePrefilter:
    def __init__(self, config: PrefilterConfig | None = None) -> None:
        self.config = config or PrefilterConfig()

    def evaluate(self, symbol: str, bars: list[Bar], benchmark: list[Bar] | None = None, name: str | None = None) -> PrefilterResult:
        failed: list[str] = []
        risk_tags: list[str] = []
        if name and "ST" in name.upper():
            risk_tags.append("ST风险标签")
        if name and ("退" in name or "退市" in name):
            failed.append("退市风险/退市整理")
        if len(bars) < self.config.min_bars:
            return PrefilterResult(symbol, False, [f"数据不足{self.config.min_bars}"], risk_tags, {"bars": len(bars), "name": name})
        values = closes(bars)
        close = values[-1]
        ma50 = sma(values, 50)[-1]
        ma150 = sma(values, 150)[-1]
        ma200_series = sma(values, 200)
        ma200 = ma200_series[-1]
        ma200_20_ago = ma200_series[-21] if len(ma200_series) >= 221 else None
        high52 = rolling_high(values, 252)[-1]
        low52 = rolling_low(values, 252)[-1]
        avg_amount_60 = _avg_amount(bars[-60:])
        rs = _relative_strength(values, closes(benchmark) if benchmark else None)
        if self.config.min_price is not None and close < self.config.min_price:
            failed.append("价格过低")
        if avg_amount_60 < self.config.min_avg_amount_60:
            failed.append("流动性不足")
        if self.config.require_price_above_200 and ma200 is not None and close <= ma200:
            failed.append("低于200日均线")
        if self.config.require_ma_alignment and ma50 is not None and ma150 is not None and ma200 is not None and not (ma50 > ma150 > ma200):
            failed.append("均线排列不合格")
        if self.config.require_ma200_rising and ma200 is not None and ma200_20_ago is not None and ma200 <= ma200_20_ago:
            failed.append("200日均线未上行")
        if high52 is not None and close < high52 * self.config.min_52w_high_ratio:
            failed.append("距离52周高点过远")
        if low52 is not None and close < low52 * self.config.min_52w_low_ratio:
            failed.append("距离52周低点过近")
        if self.config.require_positive_rs and rs is not None and rs <= 0:
            failed.append("RS弱于基准")
        return PrefilterResult(
            symbol=symbol,
            passed=not failed,
            failed_reasons=failed,
            risk_tags=risk_tags,
            metrics={
                "name": name,
                "bars": len(bars),
                "close": close,
                "ma50": ma50,
                "ma150": ma150,
                "ma200": ma200,
                "high52": high52,
                "low52": low52,
                "avg_amount_60": avg_amount_60,
                "rs": rs,
            },
        )


def _avg_amount(bars: list[Bar]) -> float:
    amounts = []
    for bar in bars:
        if bar.amount is not None:
            amounts.append(bar.amount)
        else:
            amounts.append(bar.close * bar.volume)
    return mean(amounts) if amounts else 0.0


def _relative_strength(values: list[float], benchmark_values: list[float] | None, lookback: int = 120) -> float | None:
    if benchmark_values is None or len(values) < lookback + 1 or len(benchmark_values) < lookback + 1:
        return None
    stock_ret = values[-1] / values[-lookback - 1] - 1
    bench_ret = benchmark_values[-1] / benchmark_values[-lookback - 1] - 1
    return stock_ret - bench_ret
