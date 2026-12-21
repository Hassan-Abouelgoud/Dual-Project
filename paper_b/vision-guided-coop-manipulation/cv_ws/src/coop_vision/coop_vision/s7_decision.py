"""Stage 7.3 detection decisions. Each is the baseline with one rule on whether a cue counts as seen."""
import math
from dataclasses import replace

import cv2
import numpy as np

from coop_vision.interfaces import Measurement
from coop_vision.s7_common import Stage7Pipeline, colour_confidence, component


class MinAreaPipeline(Stage7Pipeline):
    """Detections smaller than min_area[cue] px^2 count as not detected."""

    def refine(self, m, cue, stamp):
        if m.detected and m.area < self.config["min_area"][cue]:
            return Measurement(False, mask=m.mask)
        return m


class HysteresisPipeline(Stage7Pipeline):
    """Seen -> lost needs `lose_after` missed frames in a row, lost -> seen needs `regain_after` detections in a row.

    While a cue is seen and a frame is missed, the last measurement is repeated.
    """

    def clear(self):
        self.seen, self.hits, self.misses, self.last = False, 0, 0, None

    def refine(self, m, cue, stamp):
        if m.detected:
            self.misses = 0
            if not self.seen:
                self.hits += 1
                if self.hits < self.config["regain_after"]:
                    return Measurement(False, mask=m.mask)
                self.seen = True
            self.last = m
            return m
        self.hits = 0
        if not self.seen:
            return m
        self.misses += 1
        if self.misses >= self.config["lose_after"]:
            self.seen = False
            return m
        return replace(self.last, mask=m.mask)


class ConfidencePipeline(Stage7Pipeline):
    """Score in [0, 1] from size, shape and colour (weighted geometric mean, so one very low term vetoes);
    below `threshold` the cue counts as not detected.

    config: ref_area: {blue, red} (area that earns the full size score), weights: [size, shape, colour],
    colour: {blue: {hue, half}, red: {hue, half}}, min_weight, threshold.
    Shape: the blue stripe is a band (area / area of its rotated bounding box), the red rim a ring (circularity).
    """

    def clear(self):
        self.last_score = float("nan")

    def score(self, hsv, mask, contour, area, cue):
        size = min(1.0, area / self.config["ref_area"][cue])
        if cue == "blue":
            (_, (w, h), _) = cv2.minAreaRect(contour)
            shape = area / (w * h) if w * h > 0 else 0.0
        else:
            perimeter = cv2.arcLength(contour, True)
            shape = 4 * math.pi * area / perimeter ** 2 if perimeter > 0 else 0.0
        patch, x0, y0 = component(mask, contour)
        ys, xs = np.nonzero(patch)
        c = self.config["colour"][cue]
        sub = hsv[y0:y0 + patch.shape[0], x0:x0 + patch.shape[1]][ys, xs]
        colour = float(colour_confidence(sub, c["hue"], c["half"], self.config.get("min_weight", 0.1)).mean()) \
            if len(xs) else 0.0
        w = np.asarray(self.config["weights"], float)
        terms = np.clip([size, shape, colour], 1e-6, 1)
        return float(np.exp(w @ np.log(terms) / w.sum()))

    def measure(self, hsv, mask, contour, cue):
        m = super().measure(hsv, mask, contour, cue)
        if not m.detected:
            return m
        self.last_score = self.score(hsv, mask, contour, m.area, cue)
        return m if self.last_score >= self.config["threshold"] else Measurement(False, mask=mask)
