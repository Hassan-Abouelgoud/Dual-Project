from __future__ import annotations

import cv2
import numpy as np

from ..config import SegmenterConfig
from ..errors import ConfigError
from ..results import CueColor
from .hsv_threshold import HsvThresholdSegmenter


class HsvOpeningSegmenter(HsvThresholdSegmenter):
    """Apply morphological opening to a baseline HSV binary mask."""

    def __init__(
        self,
        color: CueColor,
        config: SegmenterConfig,
    ) -> None:

        if config.method != "hsv_opening":
            raise ConfigError(
                "HsvOpeningSegmenter requires hsv_opening"
            )

        super().__init__(color, config)

        size = int(config.opening_kernel_size)

        self.kernel_size = size

        # Elliptical kernel suitable for general cue-mask cleanup.
        self.kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (size, size),
        )

    def _compute_mask(
        self,
        image: np.ndarray,
    ) -> np.ndarray:

        # Generate the original HSV binary mask.
        mask = super()._compute_mask(image)

        # Apply erosion followed by dilation.
        opened_mask = cv2.morphologyEx(
            mask,
            cv2.MORPH_OPEN,
            self.kernel,
            iterations=1,
        )

        return opened_mask