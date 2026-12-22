"""Preprocessor interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class Preprocessor(ABC):
    """One image-to-image step applied before segmentation.

    Contract: take a BGR ``uint8`` image and return a BGR ``uint8`` image of
    the **same height and width**, so masks stay aligned with the input frame.
    Do not modify the input array in place.
    """

    name: str = "preprocessor"

    @abstractmethod
    def apply(self, image: np.ndarray) -> np.ndarray:
        """Return the processed image."""
