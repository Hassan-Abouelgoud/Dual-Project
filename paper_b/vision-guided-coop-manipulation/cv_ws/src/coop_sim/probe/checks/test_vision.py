"""Offline tests for vision.py (no ROS, no Gazebo). Run: python3 -m pytest test_vision.py"""
import math

import cv2
import numpy as np

import vision as V


def synthetic_frame():
    """Grey background, a blue band and a red disk, plus a label image."""
    img = np.full((720, 1280, 3), 170, np.uint8)
    lab = np.zeros((720, 1280), np.uint8)
    cv2.rectangle(img, (560, 340), (720, 352), (255, 0, 0), -1)   # pure blue (BGR)
    cv2.rectangle(lab, (560, 340), (720, 352), 10, -1)
    cv2.circle(img, (640, 500), 70, (0, 0, 230), -1)                # red
    cv2.circle(lab, (640, 500), 70, 20, -1)
    return img, np.dstack([lab] * 3)


def test_labels_and_colors():
    img, lab3 = synthetic_frame()
    lab, note = V.labels_to_2d(lab3)
    assert note == "channels equal"
    counts = V.label_counts(lab)
    assert counts[10] > 0 and counts[20] > 0
    b = V.hsv_in_mask(img, lab == 10)
    r = V.hsv_in_mask(img, lab == 20)
    assert V.blue_ok(b["h"]) and b["h"] == 120
    assert V.red_ok(r["h"]) and r["h"] == 0


def test_red_hue_wraps():
    # half the red pixels at H=178, half at H=2: median must sit near 0/180, not 90
    hsv = np.zeros((10, 10, 3), np.uint8)
    hsv[:, :5] = (178, 255, 200)
    hsv[:, 5:] = (2, 255, 200)
    bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    r = V.hsv_in_mask(bgr, np.ones((10, 10), np.uint8), erode_px=0)
    assert V.red_ok(r["h"]), r


def test_paper_masks_find_cues():
    img, _ = synthetic_frame()
    blue, red = V.paper_masks(img)
    assert V.largest_blob(blue).sum() > 0 and V.largest_blob(red).sum() > 0


def test_lighting_metric():
    img, _ = synthetic_frame()
    dark = (img * 0.4).astype(np.uint8)
    assert V.mean_v(img) - V.mean_v(dark) > 10


def test_projection_straight_ahead():
    # robot at origin facing +x, camera 0.4 m high, no pitch: a point 1 m ahead
    # at camera height must land on the principal point
    cam = {"x": 0.0, "y": 0.0, "z": 0.4, "pitch": 0.0}
    t, R = V.camera_pose_world((0.0, 0.0, 0.0), cam)
    p = V.world_to_optical((1.0, 0.0, 0.4), t, R)
    K = [[1108.5, 0, 640], [0, 1108.5, 360], [0, 0, 1]]
    u, v = V.project_pinhole(K, p)
    assert abs(u - 640) < 1e-6 and abs(v - 360) < 1e-6
    # a point to the robot's left appears left in the image (u < 640); lower point -> v > 360
    u, v = V.project_pinhole(K, V.world_to_optical((1.0, 0.1, 0.3), t, R))
    assert u < 640 and v > 360


def test_probe_geometry_rim_in_view():
    """With the real probe numbers, robot1's near rim must project inside the image."""
    import yaml
    from pathlib import Path
    P = yaml.safe_load((Path(__file__).resolve().parent.parent / "probe_params.yaml").read_text())
    r = P["robots"]["robot1"]
    t, R = V.camera_pose_world((r["x"], r["y"], r["yaw"]), P["camera_in_robot"])
    fx = V.expected_fx(P["image"]["width"], P["image"]["hfov"])
    K = [[fx, 0, 640], [0, fx, 360], [0, 0, 1]]
    rim = (0.0, -(P["pipe"]["length"] / 2 + P["pipe"]["rim_thickness"] / 2), P["pipe"]["z"])
    stripe = (0.0, -0.45, P["pipe"]["z"] + P["pipe"]["radius"])
    for pt in (rim, stripe):
        p = V.world_to_optical(pt, t, R)
        assert p[2] > 0
        u, v = V.project_pinhole(K, p)
        assert 0 <= u < 1280 and 0 <= v < 720, (pt, u, v)
    assert math.isclose(fx, 1108.6, rel_tol=1e-3)
