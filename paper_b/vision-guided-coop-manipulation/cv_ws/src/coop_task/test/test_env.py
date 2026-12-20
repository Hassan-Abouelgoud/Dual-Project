import math

import numpy as np
import pytest

from coop_task.image_degrader import NoiseModel
from coop_task.sim_control import arm_fk, arm_ik, load_params

P = load_params()


def test_arm_ik_matches_fk_and_keeps_gripper_level():
    for name, (x, z) in P["arm_poses"].items():
        q = arm_ik(x, z, P)
        assert arm_fk(q, P) == pytest.approx((x, z), abs=1e-9), name
        assert sum(q) == pytest.approx(0, abs=1e-9), name


def test_arm_ik_out_of_reach():
    with pytest.raises(ValueError):
        arm_ik(1.0, 0.2, P)


def test_noise_strength_and_seeding():
    img = np.full((720, 1280, 3), 128, np.uint8)
    a = NoiseModel(1280, 720, 0.007, seed=1, stream="/r1")
    out = a.apply(img, 1000)
    d = out.astype(float) - 128
    assert d.std() == pytest.approx(255 * 0.007, abs=0.1) and abs(d.mean()) < 0.02
    assert np.array_equal(out, NoiseModel(1280, 720, 0.007, 1, "/r1").apply(img, 1000))
    for other in (a.apply(img, 2000), NoiseModel(1280, 720, 0.007, 2, "/r1").apply(img, 1000),
                  NoiseModel(1280, 720, 0.007, 1, "/r2").apply(img, 1000)):
        assert not np.array_equal(out, other)


def test_camera_matches_paper_figure_4a():
    """Blue band centre from the nominal start pose: the paper has cx=490, cy=303."""
    c, cyl, s = P["camera"], P["cylinder"], P["start_pose"]["r1"]
    f = c["width"] / 2 / math.tan(c["hfov"] / 2)
    depth = -s["y"] - c["x"]
    band_x = -(cyl["length"] / 2 - cyl["rim_length"] - cyl["band_length"] / 2)
    assert 640 + f * (band_x - s["x"]) / depth == pytest.approx(490, abs=15)
    assert 360 - f * (cyl["z"] - c["z"]) / depth == pytest.approx(303, abs=10)
