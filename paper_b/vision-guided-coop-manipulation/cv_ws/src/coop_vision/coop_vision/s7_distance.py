"""Stage 7.2 distance techniques. The distance is only estimated for the red rim (Phase 2).

A rim that touches the image border is not fully visible and gets no distance (NaN). Each pipeline counts
frames, border frames and out-of-range frames in `counts`. With `raw: true` the model returns its feature
with k = 1, which `s7_tools calibrate` turns into k.
"""
import math
from dataclasses import replace

import cv2
import numpy as np

from coop_vision.s7_centroid import KalmanPipeline
from coop_vision.s7_common import Stage7Pipeline, touches_border

NAN = float("nan")


class AreaModelPipeline(Stage7Pipeline):
    """d = k / sqrt(area). config: k, area_range: [low, high] px^2 where the model is trusted, raw.

    confirm: true -> a distance is reported only if the previous frame gave one too. The first frame after the
    rim comes off the image border (or after a miss) can contain more than the rim and look far too close.
    """

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self.raw = bool(config.get("raw", False))
        if self.primary_constant() is None and not self.raw:
            raise ValueError("the distance constant is not fitted: run `s7_tools calibrate` first")
        self.counts = {"frames": 0, "border": 0, "out_of_range": 0, "fallback": 0}

    constant_key = "k"

    def primary_constant(self):
        return self.config.get(self.constant_key)

    def constant(self):
        return 1.0 if self.raw else self.primary_constant()

    def clear(self):
        self.had_distance = False

    def measure(self, hsv, mask, contour, cue):
        m = super().measure(hsv, mask, contour, cue)
        if cue != "red" or not m.detected:
            self.had_distance = False
            return m
        self.counts["frames"] += 1
        if touches_border(contour, mask.shape):
            self.counts["border"] += 1
            self.had_distance = False
            return replace(m, distance=NAN)
        d = self.estimate(m, contour)
        before, self.had_distance = self.had_distance, math.isfinite(d)
        if self.config.get("confirm") and not before:
            self.counts["unconfirmed"] = self.counts.get("unconfirmed", 0) + 1
            return replace(m, distance=NAN)
        return replace(m, distance=d)

    def estimate(self, m, contour):
        low, high = self.config.get("area_range", [0, math.inf])
        if not low <= m.area <= high:
            self.counts["out_of_range"] += 1
            return NAN
        return self.constant() / math.sqrt(m.area)


class EllipsePipeline(AreaModelPipeline):
    """d = k_major / major axis of the ellipse fitted to the rim contour (config: k_major).

    Under 5 contour points no ellipse can be fitted: the area model with `k` is used instead (not in raw mode).
    The same fallback is used when the contour fills less than `min_fill` of its fitted ellipse: a ring broken
    by blur leaves an arc, and the ellipse through an arc is far too large (distance far too small, early stop).
    """

    constant_key = "k_major"

    def major_axis(self, contour):
        if len(contour) < 5:
            return None
        (_, _), (a, b), _ = cv2.fitEllipse(contour)
        # A blob of a few pixels can give a degenerate fit (an axis of 0, or a huge one), which would give a
        # distance near 0 m and stop the robot far from the pipe (D76). Such a fit is not used (D82).
        _, _, w, h = cv2.boundingRect(contour)
        if not (math.isfinite(a) and math.isfinite(b)) or min(a, b) < 1 or max(a, b) > 2 * math.hypot(w, h):
            return None
        fill = self.config.get("min_fill")
        if fill is not None and cv2.contourArea(contour) < fill * math.pi / 4 * a * b:
            return None
        return max(a, b) or None

    def estimate(self, m, contour):
        major = self.major_axis(contour)
        if major is not None:
            return self.constant() / major
        self.counts["fallback"] += 1
        if self.raw or self.config.get("k") is None:
            return NAN
        return self.config["k"] / math.sqrt(m.area)


class KnownSizePipeline(EllipsePipeline):
    """d = f * D / major axis, with the focal length f in px and the rim's outer diameter D in m. Nothing fitted."""

    def __init__(self, config, side="left"):
        super().__init__({**config, "k_major": config["focal_px"] * config["diameter_m"]}, side)


class KalmanDistancePipeline(AreaModelPipeline, KalmanPipeline):
    """Kalman filter on (cx, area, distance), the distance coming from the area model."""

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self.distance_seen = False

    def clear(self):
        KalmanPipeline.clear(self)
        AreaModelPipeline.clear(self)
        self.distance_seen = False

    def observation(self, m):
        return [m.cx, m.area, m.distance]

    def observed(self, z):
        self.distance_seen = self.distance_seen or math.isfinite(z[2])

    def output_distance(self, m, x):
        return float(x[2]) if self.distance_seen else NAN
