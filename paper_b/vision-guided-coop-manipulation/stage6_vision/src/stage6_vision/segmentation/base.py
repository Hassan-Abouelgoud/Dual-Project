"""Segmenter interface using the template-method pattern."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod

import numpy as np

from ..results import CueColor, CueDetection
from ..validation import validate_bgr_image, validate_mask
from .mask_stats import largest_contour_stats


class ColorSegmenter(ABC):
    """Segments one color cue.

    Subclasses implement only ``_compute_mask``. ``segment`` handles
    validation, timing, contour statistics, and the detection decision, so all
    segmenters return consistent ``CueDetection`` objects.

    ``mask`` in the result is the full binary mask (all blobs). ``area_px`` and
    ``centroid_px`` describe the largest external contour in that mask.
    ``detected`` is True when that area is >= ``min_area_px``; an empty mask or
    a too-small blob is a normal "not detected" result, never an exception.
    """

    def __init__(self, color: CueColor, min_area_px: int = 50) -> None:
        if min_area_px < 0:
            raise ValueError("min_area_px must be >= 0")
        self.color = color
        self.min_area_px = int(min_area_px)

    @abstractmethod
    def _compute_mask(self, image: np.ndarray) -> np.ndarray:
        """Return an HxW ``uint8`` mask with values 0 or 255."""

    def segment(self, image: np.ndarray) -> CueDetection:
        """Segment ``image`` (BGR uint8) and return a ``CueDetection``."""
        validate_bgr_image(image)
        start = time.perf_counter()
        mask = self._compute_mask(image)
        validate_mask(mask, image.shape[:2])
        area, centroid, _ = largest_contour_stats(mask)
        detected = centroid is not None and area >= self.min_area_px
        return CueDetection(
            color=self.color,
            detected=detected,
            mask=mask,
            centroid_px=centroid if detected else None,
            area_px=area,
            area_ratio=min(1.0, area / float(mask.size)),
            processing_time_s=time.perf_counter() - start,
        )
