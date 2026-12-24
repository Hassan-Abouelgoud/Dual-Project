import math

import numpy as np
import pytest
from s7_helpers import baseline_params, image

from coop_vision.baseline import BaselinePipeline
from coop_vision.interfaces import Measurement
from coop_vision.s7_centroid import ExpSmoothPipeline, KalmanPipeline, SubPixelPipeline, WeightedPipeline
from coop_vision.s7_common import Kalman, Stage7Pipeline

DT = 1 / 15
KALMAN = {"q": [1e5, 1e7], "r": [4, 1e4], "vel_var": [1e4, 1e6], "gate": 9.21, "max_predict": 3}


def meas(cx, area=5000.0, cy=300.0, detected=True):
    return Measurement(detected, cx, cy, area) if detected else Measurement(False)


def test_stage7_base_equals_baseline():
    img = image(("rect", 110, 200, 150, 100, 100, 101, 51), ("ring", 0, 200, 150, 800, 300, 40, 25))
    for cue in ("blue", "red"):
        a, b = BaselinePipeline(baseline_params()).process(img, cue, 0), Stage7Pipeline(baseline_params()).process(img, cue, 0)
        assert (a.detected, a.cx, a.cy, a.area) == (b.detected, b.cx, b.cy, b.area)
        assert np.array_equal(a.mask, b.mask)
    assert not Stage7Pipeline(baseline_params()).process(image(), "blue", 0).detected


def test_subpixel_counts_pixels_not_polygon_area():
    m = SubPixelPipeline(baseline_params()).process(image(("rect", 110, 200, 150, 100, 100, 101, 51)), "blue", 0)
    assert m.detected and m.area == 101 * 51 and m.cx == pytest.approx(150) and m.cy == pytest.approx(125)


def test_subpixel_ring_excludes_the_hole():
    img = image(("ring", 0, 200, 150, 800, 300, 40, 25))
    sub = SubPixelPipeline(baseline_params()).process(img, "red", 0)
    base = BaselinePipeline(baseline_params()).process(img, "red", 0)
    assert sub.area == (sub.mask > 0).sum() and sub.area < base.area
    assert sub.cx == pytest.approx(800, abs=0.5) and sub.cy == pytest.approx(300, abs=0.5)


def test_subpixel_leaves_other_components_out():
    img = image(("rect", 110, 200, 150, 100, 100, 101, 51), ("rect", 110, 200, 150, 600, 300, 41, 41))
    m = SubPixelPipeline(baseline_params()).process(img, "blue", 0)
    assert m.area == 101 * 51 and m.cx == pytest.approx(150)


def test_weighted_leans_towards_the_confident_pixels():
    config = {**baseline_params(), "weights": {"blue": {"hue": 110, "half": 20}, "red": {"hue": 0, "half": 20}},
              "min_weight": 0.1}
    img = image(("rect", 110, 200, 150, 100, 100, 50, 50), ("rect", 128, 200, 150, 150, 100, 50, 50))
    weighted = WeightedPipeline(config).process(img, "blue", 0)
    base = BaselinePipeline(baseline_params()).process(img, "blue", 0)
    assert weighted.cx < base.cx - 10 and weighted.area == base.area and weighted.cy == pytest.approx(base.cy, abs=0.6)


def test_weighted_equals_plain_centroid_for_one_colour():
    config = {**baseline_params(), "weights": {"blue": {"hue": 110, "half": 20}, "red": {"hue": 0, "half": 20}}}
    img = image(("rect", 110, 200, 150, 100, 100, 101, 51))
    assert WeightedPipeline(config).process(img, "blue", 0).cx == pytest.approx(150)


def test_expsmooth_alpha_one_is_identity_and_alpha_half_averages():
    p = ExpSmoothPipeline({**baseline_params(), "alpha": 1.0})
    assert [p.refine(meas(x), "blue", i).cx for i, x in enumerate((100, 140, 90))] == [100, 140, 90]
    p = ExpSmoothPipeline({**baseline_params(), "alpha": 0.5})
    assert [p.refine(meas(x), "blue", i).cx for i, x in enumerate((100, 140, 90))] == [100, 120, 105]


def test_expsmooth_reduces_jitter():
    rng = np.random.default_rng(0)
    p = ExpSmoothPipeline({**baseline_params(), "alpha": 0.4})
    raw = 300 + rng.normal(0, 5, 200)
    out = [p.refine(meas(x), "blue", i).cx for i, x in enumerate(raw)]
    assert np.std(out[10:]) < 0.6 * np.std(raw)


def test_expsmooth_memory_survives_short_gaps_only():
    p = ExpSmoothPipeline({**baseline_params(), "alpha": 0.5, "max_gap": 2})
    p.refine(meas(100), "blue", 0)
    p.refine(meas(0, detected=False), "blue", 1)
    assert p.refine(meas(200), "blue", 2).cx == 150
    for i in range(3):
        p.refine(meas(0, detected=False), "blue", 3 + i)
    assert p.refine(meas(400), "blue", 6).cx == 400


def test_cue_change_and_reset_clear_the_memory():
    p = ExpSmoothPipeline({**baseline_params(), "alpha": 0.5})
    img = image(("rect", 110, 200, 150, 100, 100, 50, 50), ("rect", 0, 200, 150, 900, 100, 50, 50))
    first = p.process(img, "blue", 0)
    second = p.process(img, "red", 1)
    assert second.cx == pytest.approx(924.5, abs=1) and first.cx == pytest.approx(124.5, abs=1)
    p.reset()
    assert p.state is None


def test_kalman_class_tracks_constant_velocity():
    f = Kalman([1e5], [4], [1e4])
    f.start([100.0], 0.0)
    for i in range(1, 40):
        f.predict(i * DT)
        f.update([100 + 30 * i * DT])
    assert f.position[0] == pytest.approx(100 + 30 * 39 * DT, abs=0.5) and f.x[1] == pytest.approx(30, abs=1.0)


def test_kalman_ignores_unobserved_channels():
    f = Kalman([1e5, 1e5], [4, 4], [1e4, 1e4])
    f.start([100.0, math.nan], 0.0)
    assert f.P[2, 2] == 1e6
    f.predict(DT)
    f.update([102.0, math.nan])
    assert f.position[1] == 0.0 and f.position[0] > 100


def run(p, xs, areas=None, t0=0.0):
    out = []
    for i, x in enumerate(xs):
        stamp = t0 + i * DT
        out.append(p.refine(meas(x, areas[i] if areas else 5000.0) if x is not None else meas(0, detected=False), "red", stamp))
    return out


def test_kalman_smooths_and_predicts_through_a_short_miss():
    p = KalmanPipeline({**baseline_params(), **KALMAN})
    truth = [100 + 30 * i * DT for i in range(40)]
    xs = list(truth)
    xs[30] = xs[31] = None
    out = run(p, xs)
    assert out[30].detected and out[31].detected
    assert out[30].cx == pytest.approx(truth[30], abs=3) and out[31].cx == pytest.approx(truth[31], abs=5)
    assert out[35].cx == pytest.approx(truth[35], abs=1)


def test_kalman_reports_not_detected_after_max_predict_misses():
    p = KalmanPipeline({**baseline_params(), **KALMAN})
    out = run(p, [100 + i for i in range(20)] + [None] * 6)
    assert [o.detected for o in out[20:]] == [True, True, True, False, False, False]
    again = run(p, [500, 501], t0=10.0)
    assert again[0].cx == 500


def test_kalman_gates_a_jump():
    p = KalmanPipeline({**baseline_params(), **KALMAN})
    xs = [300 + i * 0.5 for i in range(30)]
    out = run(p, xs + [900] + [300 + 15 + i * 0.5 for i in range(5)])
    assert out[30].detected and abs(out[30].cx - 315) < 5
    assert abs(out[-1].cx - 317) < 3


def test_kalman_restarts_after_repeated_outliers():
    p = KalmanPipeline({**baseline_params(), **KALMAN})
    out = run(p, [300] * 20 + [900] * 8)
    assert not out[-1].detected or abs(out[-1].cx - 900) < 5


def test_kalman_area_channel_and_cy_hold():
    p = KalmanPipeline({**baseline_params(), **KALMAN})
    out = run(p, [300] * 20 + [None], [1000 + 100 * i for i in range(20)] + [0])
    assert out[19].area == pytest.approx(2900, rel=0.05)
    assert out[20].cy == 300 and out[20].area > out[19].area


def test_kalman_cue_change_and_reset_clear_the_filter():
    p = KalmanPipeline({**baseline_params(), **KALMAN})
    img = image(("rect", 110, 200, 150, 100, 100, 50, 50), ("rect", 0, 200, 150, 900, 100, 50, 50))
    p.process(img, "blue", 0.0)
    assert p.filter.active
    p.process(img, "red", DT)
    assert p.filter.position[0] == pytest.approx(924.5, abs=1)
    p.reset()
    assert not p.filter.active and not p.process(image(), "red", 2.0).detected
