from __future__ import annotations

from dataclasses import dataclass

from .models import Bar, SignalConfidence, Trade
from .pipeline import DailyScanPipeline


@dataclass
class BacktestResult:
    trades: list[Trade]
    metrics: dict[str, float]


class SimpleBacktester:
    """Daily long-only prototype backtester using the same scan pipeline."""

    def __init__(self, equity: float = 100000.0, hold_days: int = 20) -> None:
        self.equity = equity
        self.hold_days = hold_days
        self.pipeline = DailyScanPipeline(equity)

    def run_symbol(self, symbol: str, bars: list[Bar], benchmark: list[Bar] | None = None) -> BacktestResult:
        trades: list[Trade] = []
        index = 252
        while index < len(bars) - 1:
            window = bars[: index + 1]
            result = self.pipeline.scan_symbol(symbol, window, benchmark[: index + 1] if benchmark else None)
            signal = result.signal
            if signal.confidence in {SignalConfidence.FULL, SignalConfidence.HALF} and result.shares > 0 and signal.pivot_price:
                entry_bar = bars[index + 1]
                entry_price = max(signal.pivot_price, entry_bar.open)
                stop = signal.stop_price or result.stop_price or entry_price * 0.9
                exit_index = min(len(bars) - 1, index + self.hold_days)
                exit_reason = "time_exit"
                exit_price = bars[exit_index].close
                for test_index in range(index + 1, exit_index + 1):
                    if bars[test_index].low <= stop:
                        exit_index = test_index
                        exit_price = stop
                        exit_reason = "initial_stop"
                        break
                pnl = (exit_price - entry_price) * result.shares
                risk_per_share = max(0.01, entry_price - stop)
                r_multiple = (exit_price - entry_price) / risk_per_share
                trades.append(
                    Trade(
                        symbol=symbol,
                        entry_time=entry_bar.timestamp,
                        entry_price=entry_price,
                        shares=result.shares,
                        initial_stop=stop,
                        entry_reason=signal.entry_trigger,
                        exit_time=bars[exit_index].timestamp,
                        exit_price=exit_price,
                        exit_reason=exit_reason,
                        pnl_amount=pnl,
                        r_multiple=r_multiple,
                        evidence=signal.evidence,
                    )
                )
                index = exit_index + 1
            else:
                index += 1
        return BacktestResult(trades, _metrics(trades))


def _metrics(trades: list[Trade]) -> dict[str, float]:
    if not trades:
        return {"trades": 0.0, "win_rate": 0.0, "profit_factor": 0.0, "avg_r": 0.0, "max_consecutive_losses": 0.0}
    wins = [trade for trade in trades if (trade.pnl_amount or 0) > 0]
    losses = [trade for trade in trades if (trade.pnl_amount or 0) <= 0]
    gross_profit = sum(trade.pnl_amount or 0 for trade in wins)
    gross_loss = abs(sum(trade.pnl_amount or 0 for trade in losses))
    max_loss_streak = 0
    current = 0
    for trade in trades:
        if (trade.pnl_amount or 0) <= 0:
            current += 1
            max_loss_streak = max(max_loss_streak, current)
        else:
            current = 0
    return {
        "trades": float(len(trades)),
        "win_rate": len(wins) / len(trades),
        "profit_factor": gross_profit / gross_loss if gross_loss else gross_profit,
        "avg_r": sum(trade.r_multiple or 0 for trade in trades) / len(trades),
        "max_consecutive_losses": float(max_loss_streak),
    }
