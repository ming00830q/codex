from __future__ import annotations

from statistics import mean

from trade_tool.models import Bar, VolumeProfile
from trade_tool.rules import WYCKOFF_SOURCE, evidence


class VolumeProfileEngine:
    def __init__(self, bins: int = 24, value_area_ratio: float = 0.682) -> None:
        self.bins = bins
        self.value_area_ratio = value_area_ratio

    def build_profile(self, symbol: str, bars: list[Bar]) -> VolumeProfile:
        module = "VolumeProfileEngine"
        if not bars:
            raise ValueError("bars required")
        low = min(bar.low for bar in bars)
        high = max(bar.high for bar in bars)
        width = (high - low) / self.bins if high > low else 1.0
        buckets = [0.0 for _ in range(self.bins)]
        for bar in bars:
            typical = (bar.high + bar.low + bar.close) / 3
            index = min(self.bins - 1, max(0, int((typical - low) / width)))
            buckets[index] += bar.volume
        total_volume = sum(buckets)
        poc_index = max(range(self.bins), key=lambda idx: buckets[idx])
        poc = low + (poc_index + 0.5) * width
        selected = {poc_index}
        running = buckets[poc_index]
        left = poc_index - 1
        right = poc_index + 1
        while total_volume and running / total_volume < self.value_area_ratio and (left >= 0 or right < self.bins):
            left_volume = buckets[left] if left >= 0 else -1
            right_volume = buckets[right] if right < self.bins else -1
            if right_volume >= left_volume:
                selected.add(right)
                running += buckets[right]
                right += 1
            else:
                selected.add(left)
                running += buckets[left]
                left -= 1
        val = low + min(selected) * width
        vah = low + (max(selected) + 1) * width
        avg_bucket = mean(buckets) if buckets else 0.0
        hvn = [low + (idx + 0.5) * width for idx, vol in enumerate(buckets) if vol >= avg_bucket * 1.5]
        lvn = [low + (idx + 0.5) * width for idx, vol in enumerate(buckets) if vol <= avg_bucket * 0.5]
        shape = _profile_shape(buckets)
        evidences = [
            evidence("WYCKOFF_VP_VALUE_AREA_001", WYCKOFF_SOURCE, "第3章 page 060", module, True, {"value_area_ratio": self.value_area_ratio, "vah": vah, "val": val}),
            evidence("WYCKOFF_VP_POC_002", WYCKOFF_SOURCE, "第3章 page 063", module, True, {"poc": poc}),
            evidence("WYCKOFF_VP_HVN_LVN_003", WYCKOFF_SOURCE, "第3章 page 065-067", module, True, {"hvn": hvn, "lvn": lvn}),
        ]
        bin_prices = [(low + (idx + 0.5) * width, vol) for idx, vol in enumerate(buckets)]
        return VolumeProfile(symbol, poc, vah, val, hvn, lvn, shape, evidences, bin_prices)


def _profile_shape(buckets: list[float]) -> str:
    if not buckets:
        return "unknown"
    peak = max(range(len(buckets)), key=lambda idx: buckets[idx])
    middle = len(buckets) // 2
    if abs(peak - middle) <= len(buckets) * 0.15:
        return "D"
    if peak > middle:
        return "P"
    return "b"
