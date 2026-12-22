"""Result data structures shared by every pipeline implementation."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional, Tuple

import numpy as np


class CueColor(str, Enum):
    """Cue colors handled in Stage 6."""

    BLUE = "blue"
    RED = "red"


@dataclass(frozen=True)
class CueDetection:
    """Result of segmenting one color cue in one frame.

    Attributes:
        color: Which cue this result is for.
        detected: True if ``area_px`` reached the segmenter's minimum area.
        mask: HxW ``uint8`` array with values 0 or 255. Kept even when
            ``detected`` is False (useful for debugging).
        centroid_px: ``(x, y)`` in pixels of the original image, or None if
            not detected.
        area_px: Number of foreground pixels in ``mask``.
        area_ratio: ``area_px`` divided by the total pixel count, in [0, 1].
        processing_time_s: Wall-clock seconds spent segmenting this color.
    """

    color: CueColor
    detected: bool
    mask: np.ndarray
    centroid_px: Optional[Tuple[float, float]]
    area_px: int
    area_ratio: float
    processing_time_s: float

    def __post_init__(self) -> None:
        if not isinstance(self.mask, np.ndarray) or self.mask.ndim != 2 \
                or self.mask.dtype != np.uint8:
            raise ValueError("mask must be a 2D uint8 numpy array")
        if self.area_px < 0:
            raise ValueError("area_px must be >= 0")
        if not 0.0 <= self.area_ratio <= 1.0:
            raise ValueError("area_ratio must be within [0, 1]")
        if self.processing_time_s < 0:
            raise ValueError("processing_time_s must be >= 0")
        if self.detected and self.centroid_px is None:
            raise ValueError("a detected cue must have a centroid")
        if not self.detected and self.centroid_px is not None:
            raise ValueError("a non-detected cue must not have a centroid")


@dataclass(frozen=True)
class FrameResult:
    """Result of running a pipeline on one frame.

    ``frame_id`` and ``timestamp_s`` are optional pass-through metadata; the
    core never interprets them.
    """

    image_shape: Tuple[int, int]  # (height, width)
    detections: Dict[CueColor, CueDetection]
    preprocessing_time_s: float
    total_time_s: float
    frame_id: Optional[str] = None
    timestamp_s: Optional[float] = None

    def get(self, color: CueColor) -> CueDetection:
        """Return the detection for ``color`` (KeyError if not configured)."""
        return self.detections[color]
