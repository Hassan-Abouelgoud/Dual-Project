import math

import pytest
from s7_helpers import baseline_params, image

from coop_vision.interfaces import Measurement
from coop_vision.s7_decision import ConfidencePipeline, HysteresisPipeline, MinAreaPipeline


def hit(cx=300.0, area=5000.0):
    return Measurement(True, cx, 200.0, area)


MISS = Measurement(False)


def test_min_area_ignores_small_detections_per_cue():
    p = MinAreaPipeline({**baseline_params(), "min_area": {"blue": 100, "red": 500}})
    assert not p.process(image(("rect", 110, 200, 150, 100, 100, 9, 9)), "blue", 0).detected
    assert p.process(image(("rect", 110, 200, 150, 100, 100, 12, 12)), "blue", 0).detected
    assert not p.process(image(("rect", 0, 200, 150, 100, 100, 12, 12)), "red", 0).detected
    assert p.process(image(("rect", 0, 200, 150, 100, 100, 30, 30)), "red", 0).detected


def test_hysteresis_needs_m_detections_to_regain_and_n_misses_to_lose():
    p = HysteresisPipeline({**baseline_params(), "lose_after": 3, "regain_after": 2})
    seq = [hit(1), hit(2), hit(3), MISS, MISS, hit(4), MISS, MISS, MISS, hit(5), MISS, hit(6), hit(7)]
    got = [p.refine(m, "blue", i) for i, m in enumerate(seq)]
    assert [g.detected for g in got] == [False, True, True, True, True, True, True, True, False, False, False, False, True]
    assert got[3].cx == 3 and got[4].cx == 3 and got[8].detected is False


def test_hysteresis_one_bad_frame_does_not_end_a_cue_and_one_speck_does_not_start_one():
    p = HysteresisPipeline({**baseline_params(), "lose_after": 2, "regain_after": 3})
    assert not p.refine(hit(), "blue", 0).detected
    assert not p.refine(MISS, "blue", 1).detected
    assert not p.refine(hit(), "blue", 2).detected
    for i in range(3):
        last = p.refine(hit(), "blue", 3 + i)
    assert last.detected
    assert p.refine(MISS, "blue", 6).detected
    assert p.refine(hit(), "blue", 7).detected


def test_hysteresis_forgets_at_cue_change_and_reset():
    p = HysteresisPipeline({**baseline_params(), "lose_after": 3, "regain_after": 1})
    p.process(image(("rect", 110, 200, 150, 100, 100, 50, 50)), "blue", 0)
    assert p.seen
    p.process(image(), "red", 1)
    assert not p.seen and p.last is None
    p.reset()
    assert not p.seen


def conf_cfg(threshold=0.5, weights=(1, 1, 1)):
    return {**baseline_params(), "ref_area": {"blue": 500, "red": 200}, "weights": list(weights),
            "colour": {"blue": {"hue": 110, "half": 20}, "red": {"hue": 0, "half": 20}}, "min_weight": 0.1,
            "threshold": threshold}


def test_confidence_scores_a_clean_band_high_and_a_speck_low():
    p = ConfidencePipeline(conf_cfg())
    band = image(("rect", 110, 255, 150, 100, 100, 101, 31))
    assert p.process(band, "blue", 0).detected and p.last_score > 0.9
    speck = image(("rect", 110, 255, 150, 100, 100, 3, 3))
    assert not p.process(speck, "blue", 0).detected and p.last_score < 0.5


def test_confidence_shape_term_tells_a_ring_from_a_thin_streak():
    p = ConfidencePipeline(conf_cfg(threshold=0.0, weights=(0, 1, 0)))
    p.process(image(("ring", 0, 255, 150, 600, 300, 40, 25)), "red", 0)
    ring = p.last_score
    p.process(image(("rect", 0, 255, 150, 600, 300, 200, 4)), "red", 0)
    assert ring > 0.7 and p.last_score < 0.3


def test_confidence_colour_term_falls_towards_the_edge_of_the_hue_range():
    p = ConfidencePipeline(conf_cfg(threshold=0.0, weights=(0, 0, 1)))
    p.process(image(("rect", 110, 255, 150, 100, 100, 50, 50)), "blue", 0)
    centre = p.last_score
    p.process(image(("rect", 128, 255, 150, 100, 100, 50, 50)), "blue", 0)
    assert centre == pytest.approx(1.0) and p.last_score < 0.2
