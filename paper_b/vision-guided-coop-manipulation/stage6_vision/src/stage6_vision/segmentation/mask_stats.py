"""Statistics computed from a binary mask."""

from __future__ import annotations

from typing import Optional, Tuple

import cv2
import numpy as np


def compute_mask_stats(mask: np.ndarray) -> Tuple[int, Optional[Tuple[float, float]]]:
    """Return ``(area_px, centroid_xy)`` of all non-zero pixels.

    The centroid covers the whole mask (not just the largest blob) and is None
    when the mask is empty.
    """
    area = int(cv2.countNonZero(mask))
    if area == 0:
        return 0, None
    m = cv2.moments(mask, binaryImage=True)
    return area, (m["m10"] / m["m00"], m["m01"] / m["m00"])


def largest_contour_stats(
    mask: np.ndarray,
) -> Tuple[int, Optional[Tuple[float, float]], int]:
    """Contour-based statistics of a binary mask.

    Extracts the **external** contours of ``mask`` and selects the one with the
    largest area. Returns ``(area_px, centroid_xy, contour_count)``:

    * ``area_px``: ``cv2.contourArea`` of the selected contour, rounded to int.
      This is the area enclosed by the contour outline, so holes inside a blob
      (for example the empty middle of a ring) are included, and the value is
      slightly smaller than the raw pixel count of a blob (the outline runs
      through pixel centers).
    * ``centroid_xy``: centroid of that contour (image moments). Degenerate
      contours with zero area (a single pixel or a 1-pixel-wide line) fall back
      to the mean of the contour points, so a centroid always exists whenever
      a contour does.
    * ``contour_count``: number of external contours found.

    An empty mask returns ``(0, None, 0)``.
    """
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]
    if len(contours) == 0:
        return 0, None, 0
    best = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(best)
    m = cv2.moments(best)
    if m["m00"] > 0:
        centroid = (m["m10"] / m["m00"], m["m01"] / m["m00"])
    else:
        pts = best.reshape(-1, 2).astype(float)
        centroid = (float(pts[:, 0].mean()), float(pts[:, 1].mean()))
    return int(round(area)), centroid, len(contours)
