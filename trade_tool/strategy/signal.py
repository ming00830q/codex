from __future__ import annotations

from datetime import date

from trade_tool.models import FilterResult, OrderFlowSnapshot, RuleType, Signal, SignalConfidence, VCPPattern, VolumeProfile, WyckoffContext
from trade_tool.rules import ADAPTED_SOURCE, WYCKOFF_SOURCE, evidence


class JointSignalEngine:
    def evaluate_long(
        self,
        sepa: FilterResult,
        vcp: VCPPattern | None,
        wyckoff: WyckoffContext,
        profile: VolumeProfile,
        order_flow: OrderFlowSnapshot,
        vcp_evidence=None,
    ) -> Signal:
        evidences = []
        evidences.extend(sepa.evidence)
        if vcp:
            evidences.extend(vcp.evidence)
        elif vcp_evidence:
            evidences.extend(vcp_evidence)
        evidences.extend(wyckoff.evidence)
        evidences.extend(profile.evidence)
        evidences.extend(order_flow.evidence)
        module = "JointSignalEngine"
        if not sepa.passed:
            confidence = SignalConfidence.BLOCKED
            trigger = "sepa_failed"
            fraction = 0.0
        elif vcp is None:
            confidence = SignalConfidence.WATCH
            trigger = "vcp_not_ready"
            fraction = 0.0
        elif wyckoff.structure_bias == "bearish":
            confidence = SignalConfidence.BLOCKED
            trigger = "wyckoff_bearish"
            fraction = 0.0
        elif wyckoff.structure_bias == "neutral":
            confidence = SignalConfidence.HALF
            trigger = "minervini_bullish_wyckoff_neutral"
            fraction = 0.5
        else:
            confidence = SignalConfidence.FULL
            trigger = "minervini_bullish_wyckoff_confirmed"
            fraction = 1.0
        evidences.append(evidence("FUSION_CONFLICT_POLICY_001", ADAPTED_SOURCE, "用户确认：威科夫中性半仓；看空不入场", module, confidence != SignalConfidence.BLOCKED, {"confidence": confidence.value}, RuleType.ADAPTED))
        evidences.append(evidence("WYCKOFF_ORDER_FLOW_NOT_STANDALONE_002", WYCKOFF_SOURCE, "第2章 page 057", module, True, {"order_flow_available": order_flow.available}))
        timestamp = sepa.metrics.get("timestamp")
        return Signal(
            symbol=sepa.symbol,
            timestamp=timestamp or date.today(),
            confidence=confidence,
            direction="LONG" if confidence in {SignalConfidence.FULL, SignalConfidence.HALF} else "NONE",
            entry_trigger=trigger,
            pivot_price=vcp.pivot_price if vcp else None,
            stop_price=None,
            position_fraction=fraction,
            evidence=evidences,
            details={"wyckoff_phase": wyckoff.cycle_phase, "profile_poc": profile.poc, "profile_shape": profile.profile_shape},
        )
