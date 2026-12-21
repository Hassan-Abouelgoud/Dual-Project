"""Stage 7 building blocks: the baseline with hooks for one change, and a small Kalman filter."""
import cv2
import numpy as np

from coop_vision.baseline import BaselinePipeline
from coop_vision.interfaces import Measurement

FRAME_PERIOD = 1 / 15


def component(mask, contour):
    """Pixels of the mask inside the filled contour -> (boolean patch, x offset, y offset)."""
    x, y, w, h = cv2.boundingRect(contour)
    fill = np.zeros((h, w), np.uint8)
    cv2.drawContours(fill, [contour], -1, 255, -1, offset=(-x, -y))
    return (mask[y:y + h, x:x + w] > 0) & (fill > 0), x, y


def touches_border(contour, shape):
    x, y, w, h = cv2.boundingRect(contour)
    return x <= 0 or y <= 0 or x + w >= shape[1] or y + h >= shape[0]


def colour_confidence(hsv_patch, centre, half, floor):
    """1 at the target hue and full saturation, falling to `floor` at the edge of the range."""
    hue = hsv_patch[..., 0].astype(np.float32)
    d = np.abs(hue - centre)
    d = np.minimum(d, 180 - d)
    return np.maximum(floor, 1 - d / half) * hsv_patch[..., 1].astype(np.float32) / 255


class Stage7Pipeline(BaselinePipeline):
    """The baseline segmentation, split into hooks. With no hook overridden it equals BaselinePipeline.

    measure(): mask and largest contour -> raw Measurement. refine(): raw Measurement -> what is returned.
    clear(): forget memory; called by reset() and whenever the cue changes (Phase 1 -> Phase 2).
    """

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self.cue = None
        self.clear()

    def reset(self):
        self.cue = None
        self.clear()

    def clear(self):
        pass

    def process(self, bgr, cue, stamp):
        if cue != self.cue:
            self.cue = cue
            self.clear()
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        mask = None
        for lo, hi in self.ranges[cue]:
            part = cv2.inRange(hsv, lo, hi)
            mask = part if mask is None else cv2.bitwise_or(mask, part)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea) if contours else None
        return self.refine(self.measure(hsv, mask, contour, cue), cue, stamp)

    def measure(self, hsv, mask, contour, cue):
        if contour is None:
            return Measurement(False, mask=mask)
        m = cv2.moments(contour)
        if m["m00"] == 0:
            return Measurement(False, mask=mask)
        return Measurement(True, m["m10"] / m["m00"], m["m01"] / m["m00"], m["m00"], mask=mask)

    def refine(self, m, cue, stamp):
        return m


class Kalman:
    """Constant-velocity filter over independent channels. State: [p0, v0, p1, v1, ...].

    q: acceleration noise per channel, r: measurement variance per channel, vel_var: starting velocity variance.
    Channels that are NaN in z are not observed in that step.
    """

    def __init__(self, q, r, vel_var):
        self.q, self.r, self.vel_var = np.asarray(q, float), np.asarray(r, float), np.asarray(vel_var, float)
        self.n = len(self.q)
        self.active = False

    def start(self, z, stamp):
        z = np.asarray(z, float)
        known = np.isfinite(z)
        self.x = np.zeros(2 * self.n)
        self.x[0::2] = np.where(known, z, 0.0)
        self.P = np.zeros((2 * self.n, 2 * self.n))
        self.P[np.arange(0, 2 * self.n, 2), np.arange(0, 2 * self.n, 2)] = np.where(known, self.r, 1e6)
        self.P[np.arange(1, 2 * self.n, 2), np.arange(1, 2 * self.n, 2)] = self.vel_var
        self.stamp, self.active = stamp, True

    def stop(self):
        self.active = False

    def predict(self, stamp):
        dt = stamp - self.stamp
        if dt <= 0:
            return
        F, Q = np.eye(2 * self.n), np.zeros((2 * self.n, 2 * self.n))
        for i in range(self.n):
            s = slice(2 * i, 2 * i + 2)
            F[2 * i, 2 * i + 1] = dt
            Q[s, s] = self.q[i] * np.array([[dt ** 3 / 3, dt ** 2 / 2], [dt ** 2 / 2, dt]])
        self.x, self.P, self.stamp = F @ self.x, F @ self.P @ F.T + Q, stamp

    def _observed(self, z):
        idx = np.flatnonzero(np.isfinite(z))
        H = np.zeros((len(idx), 2 * self.n))
        H[np.arange(len(idx)), 2 * idx] = 1
        return idx, H

    def mahalanobis2(self, z):
        z = np.asarray(z, float)
        idx, H = self._observed(z)
        if not len(idx):
            return 0.0
        y = z[idx] - H @ self.x
        return float(y @ np.linalg.solve(H @ self.P @ H.T + np.diag(self.r[idx]), y))

    def update(self, z):
        z = np.asarray(z, float)
        idx, H = self._observed(z)
        if not len(idx):
            return
        S = H @ self.P @ H.T + np.diag(self.r[idx])
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ (z[idx] - H @ self.x)
        self.P = (np.eye(2 * self.n) - K @ H) @ self.P

    @property
    def position(self):
        return self.x[0::2]
