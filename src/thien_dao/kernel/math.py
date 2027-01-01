from __future__ import annotations


def clamp(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, value))
