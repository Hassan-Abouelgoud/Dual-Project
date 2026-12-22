from __future__ import annotations

import cv2
import numpy as np

from ..config import SegmenterConfig
from ..errors import ConfigError
from ..results import CueColor
from .base import ColorSegmenter


class LabThresholdSegmenter(ColorSegmenter):
    """Detect color cues using configurable Lab thresholds."""

    def __init__(
        self,
        color: CueColor,
        config: SegmenterConfig,
    ) -> None:

        if config.method != "lab_threshold":
            raise ConfigError(
                "LabThresholdSegmenter requires lab_threshold"
            )

        super().__init__(
            color,
            config.min_area_px,
        )

        self._ranges = [
            (
                np.array(r.lower, dtype=np.uint8),
                np.array(r.upper, dtype=np.uint8),
            )
            for r in config.ranges
        ]

    def _compute_mask(
        self,
        image: np.ndarray,
    ) -> np.ndarray:

        # Convert the original BGR image to Lab.
        lab = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2Lab,
        )

        # Initialize an empty binary mask.
        mask = np.zeros(
            image.shape[:2],
            dtype=np.uint8,
        )

        # Combine the configured Lab ranges.
        for lower, upper in self._ranges:

            current_mask = cv2.inRange(
                lab,
                lower,
                upper,
            )

            mask = cv2.bitwise_or(
                mask,
                current_mask,
            )

        return mask