"""Independent BGR smoothing filters for Stage 6 experiments."""

from __future__ import annotations

from math import isfinite
from numbers import Integral, Real

import cv2
import numpy as np

from ..errors import ConfigError, ProcessingError
from ..validation import validate_bgr_image
from .base import Preprocessor


def _odd_kernel(value: int, minimum: int = 1) -> int:
    if (isinstance(value, bool) or not isinstance(value, Integral)
            or value < minimum or value % 2 == 0):
        raise ConfigError(f"kernel_size must be an odd integer >= {minimum}")
    return int(value)


def _positive_sigma(value: float, name: str) -> float:
    if (isinstance(value, bool) or not isinstance(value, Real)
            or not isfinite(value) or value <= 0):
        raise ConfigError(f"{name} must be a finite positive number")
    return float(value)


def _apply_filter(image, name, filter_fn, *args) -> np.ndarray:
    """Validate the input and output even when a filter is used on its own."""
    validate_bgr_image(image)
    try:
        output = filter_fn(image, *args)
    except cv2.error as exc:
        raise ProcessingError(f"{name} failed: {exc}") from exc
    validate_bgr_image(output)
    if output.shape != image.shape:
        raise ProcessingError(f"{name} changed image shape: {image.shape} -> {output.shape}")
    return output


class IdentityPreprocessor(Preprocessor):
    """Returns the image unchanged. Useful as a baseline."""

    name = "identity"

    def apply(self, image: np.ndarray) -> np.ndarray:
        return image


class GaussianBlurPreprocessor(Preprocessor):
    """Gaussian smoothing; larger kernels reduce noise but soften edges."""

    name = "gaussian_blur"

    def __init__(self, kernel_size: int = 5) -> None:
        self.kernel_size = _odd_kernel(kernel_size)

    def apply(self, image: np.ndarray) -> np.ndarray:
        k = self.kernel_size
        # sigmaX=0 lets OpenCV derive sigma from the kernel size.
        return _apply_filter(image, self.name, cv2.GaussianBlur, (k, k), 0)


class MedianFilterPreprocessor(Preprocessor):
    """Median smoothing for impulse (salt-and-pepper) noise."""

    name = "median_filter"

    def __init__(self, kernel_size: int = 3) -> None:
        self.kernel_size = _odd_kernel(kernel_size, minimum=3)

    def apply(self, image: np.ndarray) -> np.ndarray:
        return _apply_filter(image, self.name, cv2.medianBlur, self.kernel_size)


class BilateralFilterPreprocessor(Preprocessor):
    """Edge-preserving smoothing using spatial and color similarity."""

    name = "bilateral_filter"

    def __init__(
        self, diameter: int = 9, sigma_color: float = 75, sigma_space: float = 75
    ) -> None:
        if (isinstance(diameter, bool) or not isinstance(diameter, Integral)
                or diameter <= 0):
            raise ConfigError("diameter must be a positive integer")
        self.diameter = int(diameter)
        self.sigma_color = _positive_sigma(sigma_color, "sigma_color")
        self.sigma_space = _positive_sigma(sigma_space, "sigma_space")

    def apply(self, image: np.ndarray) -> np.ndarray:
        return _apply_filter(
            image, self.name, cv2.bilateralFilter,
            self.diameter, self.sigma_color, self.sigma_space,
        )
