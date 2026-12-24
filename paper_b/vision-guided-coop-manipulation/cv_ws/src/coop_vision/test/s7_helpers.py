from pathlib import Path

import cv2
import numpy as np
import yaml

REPO = Path(__file__).resolve().parents[4]
PIPELINES = REPO / "configs" / "pipelines"


def baseline_params():
    return yaml.safe_load((PIPELINES / "baseline.yaml").read_text())["pipeline"]["params"]


def image(*shapes):
    """Grey image with shapes: ('rect', h, s, v, x, y, w, h) or ('ellipse', h, s, v, cx, cy, ax, ay, angle) or ('ring', h, s, v, cx, cy, r_out, r_in)."""
    hsv = np.full((720, 1280, 3), (0, 0, 200), np.uint8)
    for kind, h, s, v, *g in shapes:
        colour = (int(h), int(s), int(v))
        if kind == "rect":
            x, y, w, hh = g
            hsv[y:y + hh, x:x + w] = colour
        elif kind == "ellipse":
            cx, cy, ax, ay, angle = g
            cv2.ellipse(hsv, (cx, cy), (ax, ay), angle, 0, 360, colour, -1)
        else:
            cx, cy, r_out, r_in = g
            cv2.circle(hsv, (cx, cy), r_out, colour, -1)
            cv2.circle(hsv, (cx, cy), r_in, (0, 0, 200), -1)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
