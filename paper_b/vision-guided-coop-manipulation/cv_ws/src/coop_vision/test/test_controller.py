from pathlib import Path

import numpy as np
import pytest

from coop_vision.interfaces import Measurement
from coop_vision.loader import load_pipeline

CONFIG = Path(__file__).resolve().parents[4] / "configs" / "pipelines" / "oracle.yaml"
NONE = Measurement(False)


def seen(cx, distance=1.0):
    return Measurement(True, cx, 300, 100, distance)


@pytest.fixture
def ctrl():
    return load_pipeline(CONFIG)[2]


def test_phase1_keeps_its_direction_and_ends_after_8_absent_frames(ctrl):
    assert ctrl.phase1(NONE, 0)[0].linear.y == 0 and ctrl.absent == 0     # never seen: does not finish
    for cx in (500, 640, 900):                                            # passes the centre
        cmd, done = ctrl.phase1(seen(cx), 0)
        assert cmd.linear.y == 0.07 and not done                          # cue left -> moves left
    for _ in range(7):
        assert not ctrl.phase1(NONE, 0)[1]
    assert not ctrl.phase1(seen(1200), 0)[1]                              # seen again: count restarts
    assert [ctrl.phase1(NONE, 0)[1] for _ in range(8)] == [False] * 7 + [True]


def test_phase2_search_steering_and_stop(ctrl):
    ctrl.phase1(seen(500), 0)
    for _ in range(8):
        ctrl.phase1(NONE, 0)
    cmd, _ = ctrl.phase2(NONE, 0)
    assert cmd.angular.z < 0 and cmd.linear.x == 0          # cue left on the right: turn right
    cmd, done = ctrl.phase2(seen(740), 0)
    assert cmd.angular.z == pytest.approx(-0.3) and cmd.linear.x == 0.05 and not done
    assert ctrl.phase2(seen(640, distance=0.139), 0)[1]


def test_oracle_measures_the_true_mask():
    _, pipe, _ = load_pipeline(CONFIG, "right")
    mask = np.zeros((720, 1280), bool)
    mask[100:110, 200:221] = True
    pipe.truth = lambda cue, t: (mask, 0.5)
    m = pipe.process(None, "red", 0.0)
    assert (m.cx, m.cy, m.area, m.distance) == (210, 104.5, 210, 0.5)
    mask[:] = False
    assert not pipe.process(None, "red", 0.0).detected
