"""
Welford's Online Statistics Accumulator for Elespa ERI v2 StatBlock (Section 2.4).
"""

import math
from typing import Optional

from src.contracts.elespa_schema import StatBlock


class WelfordStatAccumulator:
    """
    Computes exact online min, max, mean, sample stddev, last, and slopePerSec
    over a variable-duration acquisition window, matching Section 2.4 of the PDF.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.samples: int = 0
        self._mean: float = 0.0
        self._m2: float = 0.0
        self._min: float = math.inf
        self._max: float = -math.inf
        self._first: Optional[float] = None
        self._last: float = math.nan
        self._first_ms: Optional[int] = None
        self._last_ms: Optional[int] = None

    def update(self, value: float, timestamp_ms: int) -> None:
        """Add one raw sensor sample acquired at timestamp_ms."""
        if math.isnan(value) or math.isinf(value):
            return

        self.samples += 1
        if self._first is None:
            self._first = value
            self._first_ms = timestamp_ms
        self._last = value
        self._last_ms = timestamp_ms

        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value

        delta = value - self._mean
        self._mean += delta / self.samples
        delta2 = value - self._mean
        self._m2 += delta * delta2

    def finalize(self, window_ms_fallback: int = 200) -> StatBlock:
        """Produce a StatBlock adhering to Section 1 & 2.4 absence and stddev rules."""
        if self.samples == 0 or self._first is None:
            return StatBlock.absent(window_ms=0)

        if self.samples < 2:
            stddev = 0.0
            slope = 0.0
            actual_window_ms = window_ms_fallback
        else:
            variance = max(0.0, self._m2 / (self.samples - 1))
            stddev = math.sqrt(variance)
            span_ms = (self._last_ms or 0) - (self._first_ms or 0)
            actual_window_ms = span_ms if span_ms > 0 else window_ms_fallback
            slope = (self._last - self._first) / (actual_window_ms / 1000.0)

        return StatBlock(
            min=float(self._min),
            max=float(self._max),
            mean=float(self._mean),
            stddev=float(stddev),
            last=float(self._last),
            slopePerSec=float(slope),
            windowMs=int(actual_window_ms),
            samples=int(self.samples),
            reserved=0,
        )
