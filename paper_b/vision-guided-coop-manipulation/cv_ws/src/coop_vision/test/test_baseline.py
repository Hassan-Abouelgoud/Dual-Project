from pathlib import Path

import cv2
import numpy as np
import pytest

from coop_vision.loader import load_pipeline

CONFIG = Path(__file__).resolve().parents[4] / "configs" / "pipelines" / "baseline.yaml"


def image(*patches):
    """Grey image with (hue, saturation, value, x, y, w, h) patches."""
    hsv = np.full((720, 1280, 3), (0, 0, 200), np.uint8)
    for h, s, v, x, y, w, hh in patches:
        hsv[y:y + hh, x:x + w] = (h, s, v)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


@pytest.fixture
def pipe():
    return load_pipeline(CONFIG)[1]


def test_largest_contour_wins(pipe):
    m = pipe.process(image((110, 200, 150, 100, 100, 101, 51), (110, 200, 150, 600, 300, 41, 41)), "blue", 0)
    assert m.detected and m.cx == pytest.approx(150) and m.cy == pytest.approx(125) and m.area == 100 * 50


@pytest.mark.parametrize("hue", [0, 5, 10, 160, 170, 179])
def test_red_on_both_ends_of_the_hue_circle(pipe, hue):
    assert pipe.process(image((hue, 200, 150, 100, 100, 50, 50)), "red", 0).detected


@pytest.mark.parametrize("hsv", [(80, 200, 150), (110, 60, 150), (110, 200, 60)])
def test_outside_the_ranges(pipe, hsv):
    assert not pipe.process(image((*hsv, 100, 100, 50, 50)), "blue", 0).detected


def test_cues_are_kept_apart(pipe):
    assert not pipe.process(image((110, 200, 150, 100, 100, 50, 50)), "red", 0).detected
    assert not pipe.process(image(), "blue", 0).detected
