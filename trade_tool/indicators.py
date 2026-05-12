from __future__ import annotations

from statistics import mean

from .models import Bar


def closes(bars: list[Bar]) -> list[float]:
    return [bar.adjusted_close if bar.adjusted_close is not None else bar.close for bar in bars]


def sma(values: list[float], period: int) -> list[float | None]:
    out: list[float | None] = []
    window: list[float] = []
    for value in values:
        window.append(value)
        if len(window) > period:
            window.pop(0)
        out.append(mean(window) if len(window) == period else None)
    return out


def rolling_high(values: list[float], period: int) -> list[float | None]:
    out: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < period:
            out.append(None)
        else:
            out.append(max(values[index + 1 - period : index + 1]))
    return out


def rolling_low(values: list[float], period: int) -> list[float | None]:
    out: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < period:
            out.append(None)
        else:
            out.append(min(values[index + 1 - period : index + 1]))
    return out


def average_volume(bars: list[Bar], period: int) -> float | None:
    if len(bars) < period:
        return None
    return mean(bar.volume for bar in bars[-period:])


def percent_change(start: float, end: float) -> float:
    if start == 0:
        return 0.0
    return (end - start) / start


def max_drawdown_from_peak(values: list[float]) -> float:
    if not values:
        return 0.0
    peak = values[0]
    max_dd = 0.0
    for value in values:
        peak = max(peak, value)
        if peak:
            max_dd = min(max_dd, (value - peak) / peak)
    return abs(max_dd)


def relative_strength(symbol_bars: list[Bar], benchmark_bars: list[Bar], lookback: int = 120) -> float | None:
    if len(symbol_bars) < lookback + 1 or len(benchmark_bars) < lookback + 1:
        return None
    symbol_ret = percent_change(closes(symbol_bars)[-lookback - 1], closes(symbol_bars)[-1])
    benchmark_ret = percent_change(closes(benchmark_bars)[-lookback - 1], closes(benchmark_bars)[-1])
    return symbol_ret - benchmark_ret
