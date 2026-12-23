import random
from pathlib import Path

import pytest
import yaml

from coop_vision.baseline_controller import BaselineController
from coop_vision.interfaces import Measurement
from coop_vision.s8_control import (CombinedController, GainScheduledController, HysteresisStopController,
                                    PLateralController, SpeedScheduledController, Stage8Controller, interpolate)

PIPELINES = Path(__file__).resolve().parents[4] / "configs" / "pipelines"
LIMITS = yaml.safe_load((PIPELINES.parent / "limits.yaml").read_text())
NONE = Measurement(False)
BASE = {"image_centre": 640, "lateral_speed": 0.07, "absent_frames": 8, "forward_speed": 0.05, "kp": 0.003,
        "search_yaw_rate": 0.5, "stop": {"distance": 0.1453}}


def seen(cx, distance=1.0, area=100):
    return Measurement(True, cx, 300, area, distance)


def make(cls, **extra):
    return cls({**BASE, **extra})


def params(name):
    return yaml.safe_load((PIPELINES / f"s8_{name}.yaml").read_text())["controller"]["params"]


def twist(t):
    return (t.linear.x, t.linear.y, t.angular.z)


def test_interpolate():
    assert interpolate(0.1, 0.2, 1, 0.6, 5) == 1
    assert interpolate(0.9, 0.2, 1, 0.6, 5) == 5
    assert interpolate(0.4, 0.2, 1, 0.6, 5) == pytest.approx(3)


def test_reference_equals_baseline_on_random_input():
    rng = random.Random(1)
    a, b = BaselineController(dict(BASE)), Stage8Controller(dict(BASE))
    for phase in ("phase1", "phase2"):
        for _ in range(400):
            m = NONE if rng.random() < 0.2 else seen(rng.uniform(0, 1280), rng.choice([float("nan"), rng.uniform(0.1, 2)]),
                                                     rng.uniform(0, 30000))
            ra, rb = getattr(a, phase)(m, 0), getattr(b, phase)(m, 0)
            assert twist(ra[0]) == twist(rb[0]) and ra[1] == rb[1]


def test_p_lateral_slows_near_the_exit_edge_and_never_exceeds_the_cap():
    c = make(PLateralController, image_width=1280, kp_lateral=0.0002, min_speed=0.015)
    cmd, _ = c.phase1(seen(100), 0)
    assert cmd.linear.y == 0.07 and c.slide == 1.0
    assert c.phase1(seen(1180), 0)[0].linear.y == pytest.approx(0.02)
    assert c.phase1(seen(1275), 0)[0].linear.y == pytest.approx(0.015)
    assert all(c.phase1(seen(x), 0)[0].linear.y <= 0.07 for x in range(0, 1281, 20))


def test_p_lateral_mirrors_for_the_other_direction_and_moves_at_the_minimum_speed_while_absent():
    c = make(PLateralController, image_width=1280, kp_lateral=0.0002, min_speed=0.015)
    assert c.phase1(seen(1200), 0)[0].linear.y == -0.07 and c.slide == -1.0
    cmd, _ = c.phase1(seen(100), 0)
    assert cmd.linear.y == pytest.approx(-0.02)
    held = [c.phase1(NONE, 0) for _ in range(8)]
    assert all(t.linear.y == pytest.approx(-0.015) for t, _ in held[:7]) and held[-1][1]


def test_p_lateral_does_not_move_before_the_first_detection():
    c = make(PLateralController, image_width=1280, kp_lateral=0.0002, min_speed=0.015)
    assert twist(c.phase1(NONE, 0)[0]) == (0, 0, 0)


def test_gain_scheduling():
    c = make(GainScheduledController, kp_far=0.004, kp_near=0.002, d_far=1.0, d_near=0.3)
    assert c.phase2(seen(740, 2.0), 0)[0].angular.z == pytest.approx(-0.4)
    assert c.phase2(seen(740, 0.2), 0)[0].angular.z == pytest.approx(-0.2)
    assert c.phase2(seen(740, 0.65), 0)[0].angular.z == pytest.approx(-0.3)
    assert c.phase2(seen(740, float("nan")), 0)[0].angular.z == pytest.approx(-0.3)


def test_speed_scheduling_is_capped():
    c = make(SpeedScheduledController, speed_far=0.2, speed_near=0.02, d_far=0.6, d_near=0.25)
    assert c.phase2(seen(640, 2.0), 0)[0].linear.x == 0.05
    assert c.phase2(seen(640, 0.2), 0)[0].linear.x == 0.02
    assert c.phase2(seen(640, float("nan")), 0)[0].linear.x == 0.05


def test_hysteresis_stop_needs_confirmation_and_ignores_a_blip():
    c = make(HysteresisStopController, band=0.005, confirm_frames=2)
    assert not c.phase2(seen(640, 0.14), 0)[1]
    assert c.phase2(seen(640, 0.14), 0)[1]
    c.reset()
    assert not c.phase2(seen(640, 0.14), 0)[1]
    c.reset()
    c.phase2(seen(640, 0.14), 0)
    c.phase2(seen(640, 0.30), 0)
    assert not c.phase2(seen(640, 0.14), 0)[1]


def test_hysteresis_band_keeps_the_count():
    c = make(HysteresisStopController, band=0.005, confirm_frames=2)
    c.phase2(seen(640, 0.14), 0)
    assert c.phase2(seen(640, 0.1475), 0)[1] is False and c.below == 1
    assert c.phase2(seen(640, 0.14), 0)[1]


def test_hysteresis_stop_ignores_unobserved_distance():
    c = make(HysteresisStopController, band=0.005, confirm_frames=1)
    assert not c.phase2(seen(640, float("nan")), 0)[1]


def test_combined_slows_when_error_is_large():
    c = make(CombinedController, error_full=300, min_scale=0.3)
    assert c.phase2(seen(640), 0)[0].linear.x == 0.05
    assert c.phase2(seen(790), 0)[0].linear.x == pytest.approx(0.025)
    assert c.phase2(seen(1200), 0)[0].linear.x == pytest.approx(0.015)


@pytest.mark.parametrize("name", ["ref", "p_lateral", "gain_sched", "speed_sched", "hyst_stop", "combined"])
def test_forward_and_lateral_commands_stay_within_the_caps_and_both_robots_share_parameters(name):
    cfg = yaml.safe_load((PIPELINES / f"s8_{name}.yaml").read_text())
    module, cls = cfg["controller"]["class"].rsplit(".", 1)
    from importlib import import_module
    ctrl = getattr(import_module(module), cls)(cfg["controller"]["params"])
    other = getattr(import_module(module), cls)(cfg["controller"]["params"])
    rng = random.Random(2)
    for _ in range(600):
        m = NONE if rng.random() < 0.1 else seen(rng.uniform(0, 1280), rng.choice([float("nan"), rng.uniform(0.05, 3)]), rng.uniform(0, 30000))
        for phase in ("phase1", "phase2"):
            t, _ = getattr(ctrl, phase)(m, 0)
            assert abs(t.linear.x) <= LIMITS["forward"] + 1e-12
            assert abs(t.linear.y) <= LIMITS["lateral"] + 1e-12
            getattr(other, phase)(m, 0)


@pytest.mark.parametrize("name", ["ref", "p_lateral", "gain_sched", "speed_sched", "hyst_stop", "combined"])
def test_yaml_differs_from_the_reference_only_in_the_controller(name):
    ref = yaml.safe_load((PIPELINES / "s8_ref.yaml").read_text())
    cfg = yaml.safe_load((PIPELINES / f"s8_{name}.yaml").read_text())
    assert cfg["pipeline"] == ref["pipeline"]
    base = ref["controller"]["params"]
    expected = dict(base)
    if name == "speed_sched":
        expected["stop"] = {"distance": 0.1424}
    assert all(cfg["controller"]["params"][k] == v for k, v in expected.items())
