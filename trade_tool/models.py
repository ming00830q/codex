from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any


class Market(str, Enum):
    A_SHARE = "A_SHARE"
    US_EQUITY = "US_EQUITY"
    CRYPTO = "CRYPTO"


class RuleType(str, Enum):
    ORIGINAL = "original_rule"
    ADAPTED = "adapted_extension"


class SignalConfidence(str, Enum):
    FULL = "FULL"
    HALF = "HALF"
    BLOCKED = "BLOCKED"
    WATCH = "WATCH"


@dataclass(frozen=True)
class Bar:
    symbol: str
    timestamp: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float | None = None
    market: Market = Market.A_SHARE
    adjusted_close: float | None = None
    source: str = "unknown"


@dataclass(frozen=True)
class RuleEvidence:
    rule_id: str
    rule_type: RuleType
    source: str
    chapter_or_page: str
    module: str
    passed: bool
    details: dict[str, Any] = field(default_factory=dict)
    score: float | None = None


@dataclass
class FilterResult:
    symbol: str
    passed: bool
    stage: str
    evidence: list[RuleEvidence]
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass
class VCPPattern:
    symbol: str
    pivot_price: float
    contractions: list[float]
    volume_dry_up: bool
    breakout_volume_ratio: float | None
    evidence: list[RuleEvidence]


@dataclass
class WyckoffContext:
    symbol: str
    cycle_phase: str
    structure_bias: str
    events: list[str]
    breakout_test_status: str
    evidence: list[RuleEvidence]
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass
class VolumeProfile:
    symbol: str
    poc: float
    vah: float
    val: float
    hvn: list[float]
    lvn: list[float]
    profile_shape: str
    evidence: list[RuleEvidence]
    bins: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class OrderFlowSnapshot:
    symbol: str
    available: bool
    delta: float | None = None
    cumulative_delta: float | None = None
    absorption: bool = False
    imbalance: bool = False
    evidence: list[RuleEvidence] = field(default_factory=list)


@dataclass
class Signal:
    symbol: str
    timestamp: date
    confidence: SignalConfidence
    direction: str
    entry_trigger: str
    pivot_price: float | None
    stop_price: float | None
    position_fraction: float
    evidence: list[RuleEvidence]
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class StopPlan:
    stop_price: float
    stop_type: str
    risk_per_share: float
    evidence: list[RuleEvidence]


@dataclass
class PositionPlan:
    shares: int
    risk_amount: float
    notional: float
    confidence: SignalConfidence


@dataclass
class Trade:
    symbol: str
    entry_time: date
    entry_price: float
    shares: int
    initial_stop: float
    entry_reason: str
    exit_time: date | None = None
    exit_price: float | None = None
    exit_reason: str | None = None
    pnl_amount: float | None = None
    r_multiple: float | None = None
    evidence: list[RuleEvidence] = field(default_factory=list)
