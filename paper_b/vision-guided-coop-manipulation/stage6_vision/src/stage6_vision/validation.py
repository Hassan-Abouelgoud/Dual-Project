"""Input validation helpers."""

from __future__ import annotations

from typing import Optional, Tuple

import numpy as np

from .errors import InvalidImageError


def validate_bgr_image(image: object) -> None:
    """Check that ``image`` is a non-empty HxWx3 ``uint8`` numpy array (BGR)."""
    if not isinstance(image, np.ndarray):
        raise InvalidImageError(f"image must be a numpy array, got {type(image).__name__}")
    if image.dtype != np.uint8:
        raise InvalidImageError(f"image dtype must be uint8, got {image.dtype}")
    if image.ndim != 3 or image.shape[2] != 3:
        raise InvalidImageError(f"image must have shape HxWx3, got {image.shape}")
    if image.shape[0] == 0 or image.shape[1] == 0:
        raise InvalidImageError(f"image is empty: shape {image.shape}")


def validate_mask(mask: object, expected_hw: Optional[Tuple[int, int]] = None) -> None:
    """Check that ``mask`` is a 2D ``uint8`` array, optionally of a given size."""
    if not isinstance(mask, np.ndarray):
        raise InvalidImageError(f"mask must be a numpy array, got {type(mask).__name__}")
    if mask.dtype != np.uint8 or mask.ndim != 2:
        raise InvalidImageError(
            f"mask must be 2D uint8, got ndim={mask.ndim}, dtype={mask.dtype}")
    if expected_hw is not None and mask.shape != tuple(expected_hw):
        raise InvalidImageError(
            f"mask shape {mask.shape} does not match expected {tuple(expected_hw)}")
