"""The paper's vision (section 3.3): fixed HSV thresholds, largest contour, centroid and area.

No blur, no morphology, no memory: those are techniques to test against this baseline (Stage 6).
"""
import cv2
import numpy as np

from coop_vision.interfaces import Measurement, VisionPipeline


class BaselinePipeline(VisionPipeline):
    """config: {blue: [[low, high], ...], red: [...]} in OpenCV HSV units (hue 0 to 179)."""

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self.ranges = {cue: [(np.array(lo, np.uint8), np.array(hi, np.uint8)) for lo, hi in config[cue]]
                       for cue in ("blue", "red")}

    def process(self, bgr, cue, stamp):
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        mask = None
        for lo, hi in self.ranges[cue]:
            part = cv2.inRange(hsv, lo, hi)
            mask = part if mask is None else cv2.bitwise_or(mask, part)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return Measurement(False, mask=mask)
        m = cv2.moments(max(contours, key=cv2.contourArea))
        if m["m00"] == 0:      # only single pixels or lines: no area, so no centroid
            return Measurement(False, mask=mask)
        return Measurement(True, m["m10"] / m["m00"], m["m01"] / m["m00"], m["m00"], mask=mask)
