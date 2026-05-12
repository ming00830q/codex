from __future__ import annotations

from dataclasses import dataclass

from .models import Bar, Signal, SignalConfidence
from .strategy.order_flow import OrderFlowEngine
from .strategy.risk import RiskPositionEngine
from .strategy.sepa import SEPATrendFilter
from .strategy.signal import JointSignalEngine
from .strategy.vcp import VCPDetector
from .strategy.volume_profile import VolumeProfileEngine
from .strategy.wyckoff import WyckoffStructureAnalyzer


@dataclass
class ScanResult:
    signal: Signal
    stop_price: float | None
    shares: int
    notional: float
    risk_amount: float


class DailyScanPipeline:
    def __init__(self, equity: float = 100000.0) -> None:
        self.equity = equity
        self.sepa = SEPATrendFilter()
        self.vcp = VCPDetector()
        self.wyckoff = WyckoffStructureAnalyzer()
        self.profile = VolumeProfileEngine()
        self.order_flow = OrderFlowEngine()
        self.signal_engine = JointSignalEngine()
        self.risk = RiskPositionEngine()

    def scan_symbol(self, symbol: str, bars: list[Bar], benchmark: list[Bar] | None = None) -> ScanResult:
        sepa_result = self.sepa.evaluate(symbol, bars, benchmark)
        if bars:
            sepa_result.metrics["timestamp"] = bars[-1].timestamp
        vcp_pattern = self.vcp.detect(symbol, bars)
        vcp_evidence = self.vcp.diagnose(symbol, bars) if vcp_pattern is None else None
        wyckoff_context = self.wyckoff.analyze_context(symbol, bars)
        volume_profile = self.profile.build_profile(symbol, bars[-120:] if len(bars) >= 120 else bars)
        order_flow = self.order_flow.unavailable(symbol)
        signal = self.signal_engine.evaluate_long(sepa_result, vcp_pattern, wyckoff_context, volume_profile, order_flow, vcp_evidence)
        stop_price = None
        shares = 0
        notional = 0.0
        risk_amount = 0.0
        if signal.confidence in {SignalConfidence.FULL, SignalConfidence.HALF} and signal.pivot_price is not None:
            stop_plan = self.risk.calculate_initial_stop(signal, bars)
            signal.stop_price = stop_plan.stop_price
            signal.evidence.extend(stop_plan.evidence)
            position = self.risk.calculate_position_size(self.equity, signal.pivot_price, stop_plan.stop_price, signal.confidence)
            stop_price = stop_plan.stop_price
            shares = position.shares
            notional = position.notional
            risk_amount = position.risk_amount
        return ScanResult(signal, stop_price, shares, notional, risk_amount)
