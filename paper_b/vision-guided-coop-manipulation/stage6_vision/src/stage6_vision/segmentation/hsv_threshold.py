"""Baseline HSV threshold segmenter."""

from __future__ import annotations

import cv2
import numpy as np

from ..config import SegmenterConfig
from ..results import CueColor
from .base import ColorSegmenter


class HsvThresholdSegmenter(ColorSegmenter):
    """Thresholds in HSV space; the union of all configured ranges is kept.

    Multiple ranges allow hues that wrap around (red spans both ends of the
    OpenCV hue axis). Morphological cleanup and blob selection are not
    implemented yet.
    """

    def __init__(self, color: CueColor, config: SegmenterConfig) -> None:
        super().__init__(color, config.min_area_px)
        self._ranges = [
            (np.array(r.lower, dtype=np.uint8), np.array(r.upper, dtype=np.uint8))
            for r in config.ranges
        ]

    def _compute_mask(self, image: np.ndarray) -> np.ndarray:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        mask = np.zeros(image.shape[:2], dtype=np.uint8)
        for lower, upper in self._ranges:
            mask = cv2.bitwise_or(mask, cv2.inRange(hsv, lower, upper))
        return mask
