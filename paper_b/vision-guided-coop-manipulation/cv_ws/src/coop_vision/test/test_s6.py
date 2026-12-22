"""Stage 6 techniques: each one equals the baseline when its change is switched off, and does its job."""
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from coop_vision.loader import load_pipeline
from coop_vision.s6 import ColourSpace, ContourFilter, Downscaled, KMeans, Morphology, Otsu, \
    Preprocessed, RegionOfInterest

PIPES = Path(__file__).resolve().parents[4] / "configs" / "pipelines"
BASE = yaml.safe_load((PIPES / "baseline.yaml").read_text())["pipeline"]["params"]


def image(*patches, background=(0, 0, 200)):
    """Grey image with (hue, saturation, value, x, y, w, h) patches."""
    hsv = np.full((720, 1280, 3), background, np.uint8)
    for h, s, v, x, y, w, hh in patches:
        hsv[y:y + hh, x:x + w] = (h, s, v)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


BLUE = (110, 200, 150, 100, 100, 101, 51)
RED = (0, 200, 150, 600, 300, 41, 41)


@pytest.fixture
def baseline():
    return load_pipeline(PIPES / "baseline.yaml")[1]


def same(a, b):
    assert a.detected == b.detected
    if a.detected:
        assert (a.cx, a.cy, a.area) == pytest.approx((b.cx, b.cy, b.area))


@pytest.mark.parametrize("path", sorted(PIPES.glob("s6_*.yaml")), ids=lambda p: p.stem)
def test_every_yaml_loads_and_keeps_the_baseline_controller(path):
    cfg = yaml.safe_load(path.read_text())
    assert cfg["controller"] == yaml.safe_load((PIPES / "baseline.yaml").read_text())["controller"]
    if cfg["pipeline"]["class"].endswith("BackProjection") and not (PIPES / "s6_backproj_hist.npz").exists():
        pytest.skip("histograms not learned yet")
    _, pipe, _ = load_pipeline(path)
    pipe.reset()
    m = pipe.process(image(BLUE, RED), "red", 0)
    assert m.detected and m.mask.shape == (720, 1280)


@pytest.mark.parametrize("cls,extra", [
    (ColourSpace, {"space": "hsv"}),
    (Morphology, {"open": 0, "close": 0}),
    (ContourFilter, {}),
    (RegionOfInterest, {}),
    (Preprocessed, {"pre": {"method": "gamma", "target": 1, "max_gamma": 1.0}}),   # bright image: gamma 1
])
def test_switched_off_equals_baseline(baseline, cls, extra):
    pipe = cls({**BASE, **extra})
    pipe.reset()
    for img in (image(BLUE, RED), image(RED), image()):
        for cue in ("blue", "red"):
            same(pipe.process(img, cue, 0), baseline.process(img, cue, 0))


def test_morphology_removes_specks(baseline):
    specks = [(110, 200, 150, x, 600, 2, 2) for x in range(0, 1200, 40)]
    img = image(*specks)
    assert baseline.process(img, "blue", 0).detected
    assert not Morphology({**BASE, "open": 3, "close": 3}).process(img, "blue", 0).detected


def test_contour_filter_ignores_small_ones():
    img = image((110, 200, 150, 10, 10, 3, 3))
    assert not ContourFilter({**BASE, "min_area": 20}).process(img, "blue", 0).detected
    assert ContourFilter({**BASE, "min_area": 20}).process(image(BLUE), "blue", 0).detected


def test_downscale_scales_back():
    m = Downscaled({**BASE, "scale": 0.5}).process(image(BLUE), "blue", 0)
    assert m.detected and m.cx == pytest.approx(150, abs=1) and m.cy == pytest.approx(125, abs=1)
    assert m.area == pytest.approx(100 * 50, rel=0.05) and m.mask.shape == (720, 1280)


def test_lower_value_limit_sees_dark_cues(baseline):
    dark = image((110, 200, 50, 100, 100, 101, 51), background=(0, 0, 70))
    assert not baseline.process(dark, "blue", 0).detected
    low = {**BASE, "space": "hsv", "blue": [[[90, 80, 20], [130, 255, 255]]]}
    assert ColourSpace(low).process(dark, "blue", 0).detected


def test_gamma_brightens_dark_frames(baseline):
    dark = image((110, 200, 60, 100, 100, 101, 51), background=(0, 0, 70))
    assert not baseline.process(dark, "blue", 0).detected
    pipe = Preprocessed({**BASE, "pre": {"method": "gamma", "target": 128, "min_gamma": 0.25, "max_gamma": 1.0}})
    assert pipe.process(dark, "blue", 0).detected


def test_roi_prefers_the_cue_near_the_last_one():
    pipe = RegionOfInterest({**BASE, "grow": 1.0, "margin": 40})
    pipe.reset()
    small = (110, 200, 150, 100, 100, 41, 21)
    assert pipe.process(image(small), "blue", 0).cx == pytest.approx(120)
    big_elsewhere = (110, 200, 150, 900, 500, 201, 101)
    assert pipe.process(image(small, big_elsewhere), "blue", 1).cx == pytest.approx(120)   # stays
    pipe.reset()
    assert pipe.process(image(small, big_elsewhere), "blue", 2).cx == pytest.approx(1000)  # full frame


def test_otsu_and_kmeans_find_the_cue():
    for pipe in (Otsu(yaml.safe_load((PIPES / "s6_otsu.yaml").read_text())["pipeline"]["params"]),
                 KMeans(yaml.safe_load((PIPES / "s6_kmeans.yaml").read_text())["pipeline"]["params"])):
        m = pipe.process(image(BLUE, RED), "red", 0)
        assert m.detected and m.cx == pytest.approx(620, abs=3) and m.cy == pytest.approx(320, abs=3)
        assert not pipe.process(image(), "red", 0).detected
