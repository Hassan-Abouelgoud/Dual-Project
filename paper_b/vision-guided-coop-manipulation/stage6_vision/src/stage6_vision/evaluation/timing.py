"""Latency summary helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class TimingSummary:
    count: int
    mean_s: float
    median_s: float
    p95_s: float
    max_s: float

    @property
    def mean_fps(self) -> float:
        return 1.0 / self.mean_s if self.mean_s > 0 else float("inf")


def summarize_timings(times_s: Sequence[float]) -> TimingSummary:
    """Summarize per-frame processing times in seconds."""
    if len(times_s) == 0:
        raise ValueError("times_s must not be empty")
    arr = np.asarray(times_s, dtype=float)
    if np.any(arr < 0):
        raise ValueError("times must be non-negative")
    return TimingSummary(
        count=int(arr.size),
        mean_s=float(arr.mean()),
        median_s=float(np.median(arr)),
        p95_s=float(np.percentile(arr, 95)),
        max_s=float(arr.max()),
    )
