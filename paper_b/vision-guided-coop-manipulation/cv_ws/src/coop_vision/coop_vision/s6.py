"""Stage 6 techniques: preprocessing and segmentation. Plan: stage_06_preprocessing_segmentation.md.

Every class is the frozen baseline (`baseline.py`) with exactly one change (rule R1):
- preprocessing classes change the image, then run the baseline unchanged;
- segmentation classes replace how the mask is made, then take centroid and area from the
  largest outer contour exactly as the baseline does (D40).
One YAML per technique in configs/pipelines/s6_*.yaml. Parameters: see each class.
"""
from pathlib import Path

import cv2
import numpy as np

from coop_vision.baseline import BaselinePipeline
from coop_vision.interfaces import Measurement, VisionPipeline

CUES = ("blue", "red")


def contour_stats(mask, keep=None):
    """The baseline's measurement on a given mask: largest outer contour, its moments (D40).
    keep(contour) -> bool rejects contours before the largest is chosen (contour filtering)."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if keep is not None:
        contours = [c for c in contours if keep(c)]
    if not contours:
        return Measurement(False, mask=mask)
    m = cv2.moments(max(contours, key=cv2.contourArea))
    if m["m00"] == 0:
        return Measurement(False, mask=mask)
    return Measurement(True, m["m10"] / m["m00"], m["m01"] / m["m00"], m["m00"], mask=mask)


def ranges_mask(img, ranges):
    """OR of inRange over [(low, high), ...] in whatever colour space img is in."""
    mask = None
    for lo, hi in ranges:
        part = cv2.inRange(img, np.array(lo, np.uint8), np.array(hi, np.uint8))
        mask = part if mask is None else cv2.bitwise_or(mask, part)
    return mask


def _odd(k):
    return int(k) | 1


# ---------------------------------------------------------------- 6.1 preprocessing


class Preprocessed(BaselinePipeline):
    """Baseline after one image filter. params: blue, red (baseline ranges) and
    pre: {method: gaussian|median|bilateral|clahe|grayworld|gamma, ...}.

    gaussian: ksize            median: ksize
    bilateral: d, sigma_color, sigma_space
    clahe: clip_limit, tiles, channel (v = HSV value, l = Lab lightness)
    grayworld: (none)          gamma: target (mean grey level to reach), min_gamma, max_gamma
    """

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self.pre = dict(config["pre"])
        if self.pre["method"] == "clahe":
            t = int(self.pre.get("tiles", 8))
            self.clahe = cv2.createCLAHE(float(self.pre.get("clip_limit", 2.0)), (t, t))

    def filter(self, bgr):
        p, method = self.pre, self.pre["method"]
        if method == "gaussian":
            k = _odd(p["ksize"])
            return cv2.GaussianBlur(bgr, (k, k), 0)
        if method == "median":
            return cv2.medianBlur(bgr, _odd(p["ksize"]))
        if method == "bilateral":
            return cv2.bilateralFilter(bgr, int(p["d"]), float(p["sigma_color"]), float(p["sigma_space"]))
        if method == "clahe":
            if p.get("channel", "v") == "l":
                lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
                lab[..., 0] = self.clahe.apply(lab[..., 0])
                return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
            hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
            hsv[..., 2] = self.clahe.apply(hsv[..., 2])
            return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        if method == "grayworld":
            means = np.array(cv2.mean(bgr)[:3]) + 1e-6
            return cv2.transform(bgr, np.diag(means.mean() / means))     # saturates at 255
        if method == "gamma":
            mean = max(float(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).mean()), 1.0) / 255
            g = np.log(float(p.get("target", 128)) / 255) / np.log(min(mean, 0.999))
            g = float(np.clip(g, p.get("min_gamma", 0.25), p.get("max_gamma", 1.0)))
            lut = (255 * (np.arange(256) / 255) ** g).round().astype(np.uint8)
            return cv2.LUT(bgr, lut)
        raise ValueError(f"unknown preprocessing method {method}")

    def process(self, bgr, cue, stamp):
        return super().process(self.filter(bgr), cue, stamp)


class Downscaled(BaselinePipeline):
    """Baseline on an image scaled by `scale` (0.5: 640x360). Centroid and area are scaled back,
    the mask is resized to full size so that IoU stays comparable."""

    def process(self, bgr, cue, stamp):
        s = float(self.config.get("scale", 0.5))
        small = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        m = super().process(small, cue, stamp)
        h, w = bgr.shape[:2]
        mask = cv2.resize(m.mask, (w, h), interpolation=cv2.INTER_NEAREST)
        if not m.detected:
            return Measurement(False, mask=mask)
        # pixel centres: x_full = (x_small + 0.5) / s - 0.5
        return Measurement(True, (m.cx + 0.5) / s - 0.5, (m.cy + 0.5) / s - 0.5, m.area / s ** 2, mask=mask)


# ---------------------------------------------------------------- 6.2 segmentation


class ColourSpace(BaselinePipeline):
    """Fixed thresholds in another colour space (or retuned HSV). params:
    space: hsv|lab|ycrcb, blue / red: [[low, high], ...] in that space's OpenCV 8-bit units."""

    CONVERT = {"hsv": cv2.COLOR_BGR2HSV, "lab": cv2.COLOR_BGR2LAB, "ycrcb": cv2.COLOR_BGR2YCrCb}

    def process(self, bgr, cue, stamp):
        img = cv2.cvtColor(bgr, self.CONVERT[self.config.get("space", "hsv")])
        return contour_stats(ranges_mask(img, self.config[cue]))


class Otsu(VisionPipeline):
    """Adaptive threshold: a broad colour gate in HSV, then Otsu on a chromaticity channel inside
    the gate (red: Lab a*, blue: 255 - Lab b*). Hue itself is never thresholded by Otsu (circular).
    params: gate: {blue: ranges, red: ranges} (HSV), min_gate_px (below: use the gate as it is)."""

    def process(self, bgr, cue, stamp):
        gate = ranges_mask(cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV), self.config["gate"][cue])
        idx = gate > 0
        if idx.sum() >= int(self.config.get("min_gate_px", 200)):
            lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
            chroma = lab[..., 1] if cue == "red" else 255 - lab[..., 2]
            t, _ = cv2.threshold(chroma[idx].reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            gate = np.where(idx & (chroma >= t), 255, 0).astype(np.uint8)
        return contour_stats(gate)


class KMeans(VisionPipeline):
    """k-means on (a*, b*) of a downscaled frame; the cluster whose centre is closest to the cue's
    target colour is the mask, if that centre is at least min_chroma away from grey (128, 128).
    params: k, scale, attempts, iterations, target: {blue: [a, b], red: [a, b]}, min_chroma."""

    def process(self, bgr, cue, stamp):
        c = self.config
        s = float(c.get("scale", 0.25))
        small = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        ab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)[..., 1:].reshape(-1, 2).astype(np.float32)
        cv2.setRNGSeed(0)          # same frame, same clusters
        crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, int(c.get("iterations", 10)), 0.5)
        _, labels, centres = cv2.kmeans(ab, int(c.get("k", 4)), None, crit, int(c.get("attempts", 1)),
                                        cv2.KMEANS_PP_CENTERS)
        target = np.array(c["target"][cue], np.float32)
        best = int(np.argmin(np.linalg.norm(centres - target, axis=1)))
        h, w = bgr.shape[:2]
        if np.linalg.norm(centres[best] - 128) < float(c.get("min_chroma", 8)):
            return Measurement(False, mask=np.zeros((h, w), np.uint8))
        small_mask = (labels.reshape(small.shape[:2]) == best).astype(np.uint8) * 255
        return contour_stats(cv2.resize(small_mask, (w, h), interpolation=cv2.INTER_NEAREST))


class BackProjection(VisionPipeline):
    """Histogram back-projection: hue-saturation ratio histograms (cue / all pixels) learned on
    dev_tune masks by `s6_tools learn_hist`, thresholded at `threshold` (0 to 255).
    params: histograms (path relative to the repository's configs/pipelines), threshold."""

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        path = Path(config["histograms"])
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[4] / "configs" / "pipelines" / path
        data = np.load(path)
        self.hist = {cue: data[cue].astype(np.float32) for cue in CUES}
        self.bins = [int(x) for x in data["bins"]]

    def process(self, bgr, cue, stamp):
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        bp = cv2.calcBackProject([hsv], [0, 1], self.hist[cue], [0, 180, 0, 256], 1)
        _, mask = cv2.threshold(bp, int(self.config.get("threshold", 128)) - 1, 255, cv2.THRESH_BINARY)
        return contour_stats(mask)


class Morphology(BaselinePipeline):
    """Baseline mask, then opening and closing with an elliptic kernel. params: open, close (px, 0 = skip)."""

    def process(self, bgr, cue, stamp):
        mask = super().process(bgr, cue, stamp).mask
        for op, k in ((cv2.MORPH_OPEN, self.config.get("open", 3)), (cv2.MORPH_CLOSE, self.config.get("close", 3))):
            if int(k) > 1:
                mask = cv2.morphologyEx(mask, op, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(k), int(k))))
        return contour_stats(mask)


class ContourFilter(BaselinePipeline):
    """Baseline mask; the largest contour is chosen only among those that pass:
    area >= min_area (px), solidity >= min_solidity, and bounding-box aspect (long/short) <= max_aspect."""

    def keep(self, c):
        a = cv2.contourArea(c)
        if a < float(self.config.get("min_area", 0)):
            return False
        hull = cv2.contourArea(cv2.convexHull(c))
        if hull > 0 and a / hull < float(self.config.get("min_solidity", 0)):
            return False
        _, (w, h), _ = cv2.minAreaRect(c)
        return max(w, h) / max(min(w, h), 1) <= float(self.config.get("max_aspect", 1e9))

    def process(self, bgr, cue, stamp):
        return contour_stats(super().process(bgr, cue, stamp).mask, self.keep)


class RegionOfInterest(BaselinePipeline):
    """Baseline inside a window around the last detection of the same cue (its bounding box grown by
    `grow` times its size plus `margin` px); the full frame if nothing is found there or nothing
    was found in the last frame. Has memory: reset() clears it."""

    def reset(self):
        self.last = {}

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self.reset()

    def process(self, bgr, cue, stamp):
        box = self.last.get(cue)
        if box is not None:
            x0, y0, x1, y1 = box
            m = super().process(bgr[y0:y1, x0:x1], cue, stamp)
            if m.detected:
                full = np.zeros(bgr.shape[:2], np.uint8)
                full[y0:y1, x0:x1] = m.mask
                m = Measurement(True, m.cx + x0, m.cy + y0, m.area, mask=full)
                self._remember(m, bgr.shape, cue)
                return m
        m = super().process(bgr, cue, stamp)
        self._remember(m, bgr.shape, cue)
        return m

    def _remember(self, m, shape, cue):
        if not m.detected:
            self.last[cue] = None
            return
        contours, _ = cv2.findContours(m.mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        x, y, w, h = cv2.boundingRect(max(contours, key=cv2.contourArea))
        g, margin = float(self.config.get("grow", 1.0)), int(self.config.get("margin", 40))
        dx, dy = int(g * w) + margin, int(g * h) + margin
        H, W = shape[:2]
        self.last[cue] = (max(0, x - dx), max(0, y - dy), min(W, x + w + dx), min(H, y + h + dy))
