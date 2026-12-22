from __future__ import annotations

from math import isfinite
from numbers import Integral, Real

import cv2
import numpy as np

from ..errors import ConfigError, ProcessingError
from ..validation import validate_bgr_image
from .base import Preprocessor


class CLAHEPreprocessor(Preprocessor):
    """Apply CLAHE independently to the HSV V or Lab L channel."""

    name = "clahe"

    def __init__(
        self,
        clip_limit: float = 2.0,
        tile_grid_size=(8, 8),
        channel: str = "hsv_v",
    ) -> None:

        if (
            isinstance(clip_limit, bool)
            or not isinstance(clip_limit, Real)
            or not isfinite(clip_limit)
            or clip_limit <= 0
        ):
            raise ConfigError(
                "clip_limit must be a finite positive number"
            )

        if (
            not isinstance(tile_grid_size, (list, tuple))
            or len(tile_grid_size) != 2
            or any(
                isinstance(v, bool)
                or not isinstance(v, Integral)
                or v <= 0
                for v in tile_grid_size
            )
        ):
            raise ConfigError(
                "tile_grid_size must contain two positive integers"
            )

        if channel not in ("hsv_v", "lab_l"):
            raise ConfigError(
                "channel must be 'hsv_v' or 'lab_l'"
            )

        self.clip_limit = float(clip_limit)
        self.tile_grid_size = tuple(int(v) for v in tile_grid_size)
        self.channel = channel

        self.clahe = cv2.createCLAHE(
            clipLimit=self.clip_limit,
            tileGridSize=self.tile_grid_size,
        )

    def apply(self, image: np.ndarray) -> np.ndarray:

        validate_bgr_image(image)

        try:
            if self.channel == "hsv_v":

                # Convert BGR to HSV.
                hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

                h, s, v = cv2.split(hsv)

                # Correct the brightness channel only.
                v = self.clahe.apply(v)

                hsv_corrected = cv2.merge((h, s, v))

                output = cv2.cvtColor(
                    hsv_corrected,
                    cv2.COLOR_HSV2BGR,
                )

            else:

                # Convert BGR to Lab.
                lab = cv2.cvtColor(image, cv2.COLOR_BGR2Lab)

                l, a, b = cv2.split(lab)

                # Correct the lightness channel only.
                l = self.clahe.apply(l)

                lab_corrected = cv2.merge((l, a, b))

                output = cv2.cvtColor(
                    lab_corrected,
                    cv2.COLOR_Lab2BGR,
                )

        except cv2.error as exc:
            raise ProcessingError(
                f"CLAHE processing failed: {exc}"
            ) from exc

        validate_bgr_image(output)

        if output.shape != image.shape:
            raise ProcessingError(
                "CLAHE changed the original image dimensions"
            )

        return output