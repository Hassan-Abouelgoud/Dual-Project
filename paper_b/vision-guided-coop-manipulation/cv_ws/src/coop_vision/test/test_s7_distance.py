import math

import cv2
import numpy as np
import pytest
import yaml
from s7_helpers import PIPELINES, REPO, baseline_params, image

from coop_vision.interfaces import Measurement
from coop_vision.s7_distance import AreaModelPipeline, EllipsePipeline, KalmanDistancePipeline, KnownSizePipeline

DT = 1 / 15
K = 16.4


def area_cfg(**extra):
    return {**baseline_params(), "k": K, "area_range": [50, 60000], **extra}


def square(side, x=600, y=300, hue=0):
    return image(("rect", hue, 200, 150, x, y, side + 1, side + 1))


def test_area_model_follows_k_over_root_area():
    p = AreaModelPipeline(area_cfg())
    for side in (40, 80, 113, 200):
        m = p.process(square(side), "red", 0)
        assert m.distance == pytest.approx(K / side)


def test_area_model_gives_no_distance_for_blue_or_for_a_rim_at_the_border():
    p = AreaModelPipeline(area_cfg())
    assert math.isnan(p.process(square(100, hue=110), "blue", 0).distance)
    assert math.isnan(p.process(square(100, x=1200), "red", 0).distance)
    assert p.process(square(100, x=1200), "red", 0).detected
    assert p.counts["border"] == 2


def test_area_model_range_and_counters():
    p = AreaModelPipeline(area_cfg(area_range=[100, 5000]))
    assert math.isnan(p.process(square(5), "red", 0).distance)
    assert math.isnan(p.process(square(100), "red", 0).distance)
    assert not math.isnan(p.process(square(40), "red", 0).distance)
    assert p.counts == {"frames": 3, "border": 0, "out_of_range": 2, "fallback": 0}


def test_unfitted_model_refuses_to_run_but_raw_mode_gives_k_equal_one():
    with pytest.raises(ValueError):
        AreaModelPipeline({**baseline_params(), "k": None})
    p = AreaModelPipeline({**baseline_params(), "k": None, "raw": True})
    assert p.process(square(100), "red", 0).distance == pytest.approx(1 / 100)


def ellipse_img(major, minor, angle=0, cx=640, cy=360):
    return image(("ellipse", 0, 200, 150, cx, cy, int(major / 2), int(minor / 2), angle))


@pytest.mark.parametrize("angle", [0, 30, 75])
def test_ellipse_distance_from_the_major_axis(angle):
    p = EllipsePipeline({**baseline_params(), "k_major": 10.0})
    assert p.process(ellipse_img(120, 80, angle), "red", 0).distance == pytest.approx(10.0 / 120, rel=0.03)


def test_ellipse_falls_back_to_the_area_model_under_five_points():
    p = EllipsePipeline({**baseline_params(), "k_major": 10.0, "k": 5.0})
    m = p.process(image(("rect", 0, 200, 150, 600, 300, 2, 2)), "red", 0)
    assert m.detected and m.distance == pytest.approx(5.0 / math.sqrt(m.area)) and p.counts["fallback"] == 1


def arc_img(radius=150, thickness=6):
    """A quarter of a red ring: what blur leaves of the far rim."""
    img = np.zeros((720, 1280, 3), np.uint8)
    cv2.ellipse(img, (640, 360), (radius, radius), 0, 200, 290, (0, 0, 200), thickness)
    return img


def test_a_broken_ring_falls_back_to_the_area_model_with_min_fill():
    loose = EllipsePipeline({**baseline_params(), "k_major": 10.0, "k": 5.0})
    strict = EllipsePipeline({**baseline_params(), "k_major": 10.0, "k": 5.0, "min_fill": 0.5})
    m_loose, m_strict = loose.process(arc_img(), "red", 0), strict.process(arc_img(), "red", 0)
    assert m_strict.distance == pytest.approx(5.0 / math.sqrt(m_strict.area)) and strict.counts["fallback"] == 1
    assert loose.counts["fallback"] == 0
    # a whole ring is not affected
    assert strict.process(ellipse_img(120, 80), "red", 0).distance == pytest.approx(10.0 / 120, rel=0.03)


def test_confirm_reports_a_distance_only_after_a_frame_that_had_one():
    p = EllipsePipeline({**baseline_params(), "k_major": 10.0, "k": 5.0, "confirm": True})
    p.reset()
    img = ellipse_img(120, 80)
    assert math.isnan(p.process(img, "red", 0).distance)              # first frame: not confirmed
    assert p.process(img, "red", DT).distance == pytest.approx(10.0 / 120, rel=0.03)
    p.process(np.zeros((720, 1280, 3), np.uint8), "red", 2 * DT)       # a miss
    assert math.isnan(p.process(img, "red", 3 * DT).distance)
    edge = ellipse_img(120, 80, cx=30)                                 # touching the border: no distance
    assert math.isnan(p.process(edge, "red", 4 * DT).distance)
    assert math.isnan(p.process(img, "red", 5 * DT).distance)
    assert p.process(img, "red", 6 * DT).distance == pytest.approx(10.0 / 120, rel=0.03)


def test_without_confirm_the_first_frame_has_a_distance():
    p = EllipsePipeline({**baseline_params(), "k_major": 10.0, "k": 5.0})
    p.reset()
    assert p.process(ellipse_img(120, 80), "red", 0).distance == pytest.approx(10.0 / 120, rel=0.03)


def test_ellipse_raw_mode_has_no_fallback():
    p = EllipsePipeline({**baseline_params(), "k_major": None, "raw": True})
    assert math.isnan(p.process(image(("rect", 0, 200, 150, 600, 300, 2, 2)), "red", 0).distance)
    assert p.process(ellipse_img(100, 100), "red", 0).distance == pytest.approx(1 / 100, rel=0.03)


def test_known_size_uses_focal_length_and_diameter():
    p = KnownSizePipeline({**baseline_params(), "focal_px": 369.5, "diameter_m": 0.05})
    assert p.process(ellipse_img(100, 100), "red", 0).distance == pytest.approx(369.5 * 0.05 / 100, rel=0.03)


def test_known_size_focal_length_matches_the_camera_of_the_environment():
    env = yaml.safe_load((REPO / "cv_ws/src/coop_sim/config/env_params.yaml").read_text())
    focal = (env["camera"]["width"] / 2) / math.tan(env["camera"]["hfov"] / 2)
    cfg = yaml.safe_load((PIPELINES / "s7_known_size.yaml").read_text())["pipeline"]["params"]
    assert cfg["focal_px"] == pytest.approx(focal, abs=0.1)
    assert cfg["diameter_m"] == pytest.approx(2 * env["cylinder"]["radius"])


def kd_cfg():
    return {**area_cfg(), "q": [1e5, 1e7, 0.01], "r": [4, 1e4, 4e-4], "vel_var": [1e4, 1e6, 0.01],
            "gate": 11.34, "max_predict": 3}


def feed(p, sides, t0=0.0):
    out = []
    for i, s in enumerate(sides):
        out.append(p.process(square(s) if s else image(), "red", t0 + i * DT))
    return out


def test_kalman_distance_filters_the_distance_and_predicts_through_a_miss():
    p = KalmanDistancePipeline(kd_cfg())
    sides = [60 + i for i in range(25)]
    out = feed(p, sides + [0] + [85 + 1 + i for i in range(3)])
    assert out[24].distance == pytest.approx(K / 84, rel=0.03)
    assert out[25].detected and out[25].distance < out[24].distance
    assert out[28].distance == pytest.approx(K / 88, rel=0.05)


def test_kalman_distance_is_nan_until_a_distance_was_observed():
    p = KalmanDistancePipeline(kd_cfg())
    first = p.process(square(100, x=1180), "red", 0.0)
    assert first.detected and math.isnan(first.distance)
    second = p.process(square(100, x=1178), "red", DT)
    assert second.distance == pytest.approx(K / 100, rel=0.1)


def test_kalman_distance_a_gated_frame_before_any_distance_does_not_report_zero():
    p = KalmanDistancePipeline(kd_cfg())
    assert math.isnan(p.process(square(100, x=1200), "red", 0.0).distance)
    jump = p.process(square(100), "red", DT)
    assert jump.detected and math.isnan(jump.distance)


def test_kalman_distance_never_reports_zero_distance_from_an_unobserved_channel():
    p = KalmanDistancePipeline(kd_cfg())
    outs = [p.process(square(100, x=1200), "red", i * DT) for i in range(5)]
    assert all(math.isnan(o.distance) for o in outs)


def test_a_degenerate_ellipse_fit_falls_back_to_the_area_model(monkeypatch):
    """D76, D82: a blob of a few pixels gave a fit with an axis of ~0 or a huge one (distance 0.0 m, early stop)."""
    p = EllipsePipeline({**baseline_params(), "k_major": 19.3, "k": 16.3, "min_fill": 0.4})
    flat = np.array([[4, 6], [4, 8], [6, 6], [7, 6], [6, 6], [5, 7]], np.int32).reshape(-1, 1, 2)
    assert min(cv2.fitEllipse(flat)[1]) < 1e-6          # really degenerate in this OpenCV
    assert p.major_axis(flat) is None
    import coop_vision.s7_distance as s7d
    monkeypatch.setattr(s7d.cv2, "fitEllipse", lambda c: ((5.0, 5.0), (3.0, 1e9), 0.0))
    assert p.major_axis(flat) is None
    m = p.process(ellipse_img(120, 80), "red", 0)
    assert m.distance == pytest.approx(16.3 / math.sqrt(m.area)) and p.counts["fallback"] == 1
