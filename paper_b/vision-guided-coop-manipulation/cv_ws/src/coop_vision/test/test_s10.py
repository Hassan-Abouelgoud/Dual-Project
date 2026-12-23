import math

import numpy as np
import pytest
import yaml
from s7_helpers import PIPELINES, baseline_params, image

from coop_vision.baseline import BaselinePipeline
from coop_vision.loader import load_pipeline
from coop_vision.s10 import Combined, CombinedArea
from coop_vision.s6 import Preprocessed
from coop_vision.s7_distance import EllipsePipeline

RIM = ("ellipse", 0, 200, 150, 640, 360, 60, 40, 0)


def noisy(img, seed=0):
    rng = np.random.default_rng(seed)
    return np.clip(img.astype(int) + rng.normal(0, 40, img.shape), 0, 255).astype(np.uint8)


def test_without_pre_the_parts_equal_their_stage_pipelines():
    cfg = {**baseline_params(), "k_major": 19.3, "k": 16.3, "min_fill": 0.4}
    img = noisy(image(RIM))
    a, b = Combined(cfg).process(img, "red", 0), EllipsePipeline(cfg).process(img, "red", 0)
    assert (a.cx, a.area, a.distance) == (b.cx, b.area, b.distance)
    a, b = CombinedArea(baseline_params()).process(img, "red", 0), BaselinePipeline(baseline_params()).process(img, "red", 0)
    assert (a.cx, a.area) == (b.cx, b.area) and math.isnan(a.distance)


def test_pre_applies_the_stage6_filter_first():
    cfg = {**baseline_params(), "pre": {"method": "median", "ksize": 5}}
    img = noisy(image(RIM))
    a, b = CombinedArea(cfg).process(img, "red", 0), Preprocessed(cfg).process(img, "red", 0)
    assert (a.cx, a.cy, a.area) == (b.cx, b.cy, b.area)
    e = Combined({**cfg, "k_major": 19.3, "k": 16.3}).process(img, "red", 0)
    assert e.area == b.area and e.distance == pytest.approx(19.3 / 120, rel=0.05)


@pytest.mark.parametrize("name", ["s10_improved_ellipse", "s10_no_pre", "s10_no_seg", "s10_no_est"])
def test_stage10_yamls_load_and_differ_from_improved_in_one_part(name):
    improved = yaml.safe_load((PIPELINES / "s10_improved_ellipse.yaml").read_text())
    cfg = yaml.safe_load((PIPELINES / f"{name}.yaml").read_text())
    load_pipeline(PIPELINES / f"{name}.yaml")
    p, q = improved["pipeline"]["params"], cfg["pipeline"]["params"]
    changed = {k for k in set(p) | set(q) if p.get(k) != q.get(k)}
    if name == "s10_no_pre":
        assert changed == {"pre"}
    elif name == "s10_no_seg":
        assert changed == {"blue", "red"} and q["blue"] == baseline_params()["blue"]
    elif name == "s10_no_est":
        assert cfg["pipeline"]["class"].endswith("CombinedArea") and "distance" not in cfg["controller"]["params"]["stop"]
    if name != "s10_no_est":
        assert cfg["controller"] == improved["controller"]


def test_improved_is_the_ellipse_version_without_the_estimator():
    final = yaml.safe_load((PIPELINES / "improved.yaml").read_text())
    no_est = yaml.safe_load((PIPELINES / "s10_no_est.yaml").read_text())
    assert final["pipeline"] == no_est["pipeline"] and final["controller"] == no_est["controller"]
    load_pipeline(PIPELINES / "improved.yaml")
