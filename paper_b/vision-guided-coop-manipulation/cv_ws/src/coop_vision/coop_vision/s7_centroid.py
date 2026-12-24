"""Stage 7.1 centroid techniques. Each is the baseline with one change."""
from dataclasses import replace

import numpy as np

from coop_vision.interfaces import Measurement
from coop_vision.s7_common import Kalman, Stage7Pipeline, colour_confidence, component


class SubPixelPipeline(Stage7Pipeline):
    """Centroid and area from the mask pixels of the largest component, not from the contour polygon."""

    def measure(self, hsv, mask, contour, cue):
        if contour is None:
            return Measurement(False, mask=mask)
        patch, x0, y0 = component(mask, contour)
        ys, xs = np.nonzero(patch)
        if not len(xs):
            return Measurement(False, mask=mask)
        return Measurement(True, float(xs.mean() + x0), float(ys.mean() + y0), float(len(xs)), mask=mask)


class WeightedPipeline(Stage7Pipeline):
    """Centroid weighted by each pixel's colour confidence; the area stays the baseline's.

    config: weights: {blue: {hue, half}, red: {hue, half}}, min_weight.
    """

    def measure(self, hsv, mask, contour, cue):
        m = super().measure(hsv, mask, contour, cue)
        if not m.detected:
            return m
        patch, x0, y0 = component(mask, contour)
        ys, xs = np.nonzero(patch)
        if not len(xs):
            return m
        w = self.config["weights"][cue]
        sub = hsv[y0:y0 + patch.shape[0], x0:x0 + patch.shape[1]][ys, xs]
        weight = colour_confidence(sub, w["hue"], w["half"], self.config.get("min_weight", 0.1))
        total = float(weight.sum())
        if total <= 0:
            return m
        return replace(m, cx=float((weight * xs).sum() / total + x0), cy=float((weight * ys).sum() / total + y0))


class ExpSmoothPipeline(Stage7Pipeline):
    """x_k = alpha * z_k + (1 - alpha) * x_(k-1) on cx and cy. The memory is dropped after max_gap missed frames."""

    def clear(self):
        self.state, self.gap = None, 0

    def refine(self, m, cue, stamp):
        if not m.detected:
            self.gap += 1
            if self.gap > self.config.get("max_gap", 2):
                self.state = None
            return m
        self.gap = 0
        a = self.config["alpha"]
        self.state = (m.cx, m.cy) if self.state is None else (a * m.cx + (1 - a) * self.state[0],
                                                              a * m.cy + (1 - a) * self.state[1])
        return replace(m, cx=self.state[0], cy=self.state[1])


class KalmanPipeline(Stage7Pipeline):
    """Constant-velocity Kalman filter on (cx, area). Predicts through short misses and gates outliers.

    config: q: [cx, area] acceleration noise, r: [cx, area] measurement variance, vel_var: [cx, area],
    gate: Mahalanobis^2 limit (null = no gating), max_predict: frames of prediction without a detection.
    """

    channels = ("cx", "area")

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self.filter = Kalman(config["q"], config["r"], config["vel_var"])
        self.filter.stop()

    def clear(self):
        if hasattr(self, "filter"):
            self.filter.stop()
        self.misses, self.last_cy = 0, float("nan")

    def observation(self, m):
        return [m.cx, m.area]

    def observed(self, z):
        pass

    def output(self, m):
        x = self.filter.position
        area = float(x[1])
        if area <= 0:
            self.filter.stop()
            return Measurement(False, mask=m.mask)
        return Measurement(True, float(x[0]), self.last_cy, area, self.output_distance(m, x), mask=m.mask)

    def output_distance(self, m, x):
        return m.distance

    def refine(self, m, cue, stamp):
        f = self.filter
        if f.active:
            f.predict(stamp)
        if m.detected:
            self.last_cy = m.cy
            z = self.observation(m)
            if not f.active:
                f.start(z, stamp)
                self.observed(z)
                self.misses = 0
                return self.output(m)
            gate = self.config.get("gate")
            if gate is None or f.mahalanobis2(z) <= gate:
                f.update(z)
                self.observed(z)
                self.misses = 0
                return self.output(m)
        if not f.active:
            return Measurement(False, mask=m.mask)
        self.misses += 1
        if self.misses > self.config["max_predict"]:
            f.stop()
            return Measurement(False, mask=m.mask)
        return self.output(m)

