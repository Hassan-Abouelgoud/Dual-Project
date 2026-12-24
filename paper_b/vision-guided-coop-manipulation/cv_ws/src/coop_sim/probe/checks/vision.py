"""Pure NumPy/OpenCV helpers for the Stage 0 checks. No ROS imports here, so
this module can be unit-tested anywhere (see test_vision.py).

All hue values are OpenCV units (H in 0..179), as the plan says for Stage 4.
"""
import math

import cv2
import numpy as np

# Pass windows from stage_00 table C1 (OpenCV units)
BLUE_H = (100, 125)
RED_H_LOW, RED_H_HIGH = (0, 10), (170, 179)
# Paper's thresholds (Phase 1 / Phase 2), only reported, not used for pass/fail
PAPER_S_MIN = PAPER_V_MIN = 80


def labels_to_2d(img):
    """Segmentation 'labels_map' -> 2-D uint8 label image.

    In semantic mode Gazebo writes the label value into the channels of an RGB
    image. Returns (labels, note) where note says whether the channels agreed.
    """
    if img.ndim == 2:
        return img.astype(np.uint8), "single channel"
    c0 = img[:, :, 0]
    same = all(np.array_equal(c0, img[:, :, i]) for i in range(1, img.shape[2]))
    return c0.astype(np.uint8), ("channels equal" if same else "channels differ; used channel 0")


def label_counts(labels):
    vals, counts = np.unique(labels, return_counts=True)
    return {int(v): int(c) for v, c in zip(vals, counts)}


def _circular_hue_median(h):
    """Median of OpenCV hues that may wrap around 0/180 (red)."""
    h = h.astype(np.int32)
    lin = float(np.median(h))
    wrapped = np.where(h >= 90, h - 180, h)  # puts 170..179 next to 0..10
    wrp = float(np.median(wrapped)) % 180
    # choose the representation with the smaller spread
    spread_lin = float(np.percentile(h, 75) - np.percentile(h, 25))
    spread_wrp = float(np.percentile(wrapped, 75) - np.percentile(wrapped, 25))
    return wrp if spread_wrp < spread_lin else lin


def hsv_in_mask(bgr, mask, erode_px=2):
    """Median H, S, V of the pixels under mask (eroded to avoid anti-aliased edges)."""
    m = (mask > 0).astype(np.uint8)
    if erode_px > 0:
        k = np.ones((2 * erode_px + 1, 2 * erode_px + 1), np.uint8)
        eroded = cv2.erode(m, k)
        if eroded.sum() >= 20:  # thin stripes: keep the un-eroded mask if erosion kills it
            m = eroded
    n = int(m.sum())
    if n == 0:
        return {"n": 0}
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    px = hsv[m > 0]
    return {
        "n": n,
        "h": round(_circular_hue_median(px[:, 0]), 1),
        "s": float(np.median(px[:, 1])),
        "v": float(np.median(px[:, 2])),
        "h_p05": float(np.percentile(px[:, 0], 5)),
        "h_p95": float(np.percentile(px[:, 0], 95)),
    }


def blue_ok(h):
    return BLUE_H[0] <= h <= BLUE_H[1]


def red_ok(h):
    return RED_H_LOW[0] <= h <= RED_H_LOW[1] or RED_H_HIGH[0] <= h <= RED_H_HIGH[1]


def paper_masks(bgr):
    """The paper's HSV masks, used as fallback when there is no segmentation."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    blue = cv2.inRange(hsv, (90, 80, 80), (130, 255, 255))
    red = cv2.inRange(hsv, (0, 80, 80), (10, 255, 255)) | cv2.inRange(hsv, (160, 80, 80), (179, 255, 255))
    return blue, red


def largest_blob(mask):
    """Largest connected component of a binary mask (keeps one object only)."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8))
    if n <= 1:
        return np.zeros_like(mask)
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return ((lab == i) * 255).astype(np.uint8)


def mean_v(bgr):
    return float(cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[:, :, 2].mean())


# ---------------------------------------------------------------- geometry
def yaw_from_quat(x, y, z, w):
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def rot_zy(yaw, pitch):
    """Rotation world<-camera for a camera with yaw (about z) then pitch (about y)."""
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    return rz @ ry


def camera_pose_world(robot_xy_yaw, cam):
    """Camera position and rotation in the world for a planar robot pose.

    cam: dict with x, y, z (z measured from the ground) and pitch, from probe_params.yaml
    """
    rx, ry, yaw = robot_xy_yaw
    c, s = math.cos(yaw), math.sin(yaw)
    t = np.array([rx + c * cam["x"] - s * cam["y"], ry + s * cam["x"] + c * cam["y"], cam["z"]])
    return t, rot_zy(yaw, cam["pitch"])


def world_to_optical(p_world, t, R):
    """Gazebo camera frame is x forward, y left, z up. ROS optical frame is
    z forward, x right, y down. Returns the point in the optical frame."""
    pc = R.T @ (np.asarray(p_world, float) - t)
    return np.array([-pc[1], -pc[2], pc[0]])


def project_pinhole(K, p_opt):
    x, y, z = p_opt
    return (K[0][0] * x / z + K[0][2], K[1][1] * y / z + K[1][2])


def expected_fx(width, hfov):
    return (width / 2.0) / math.tan(hfov / 2.0)
