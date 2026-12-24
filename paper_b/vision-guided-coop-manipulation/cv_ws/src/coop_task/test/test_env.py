import math

import numpy as np
import pytest

from coop_task.image_degrader import NoiseModel, noise_seed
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


def test_noise_is_new_in_every_frame():
    """Env v1.0 reused one noise picture per seed, which made whole trials depend on the seed (D48)."""
    grey = np.full((720, 1280, 3), 128, np.uint8)
    for seed in range(3):
        m = NoiseModel(1280, 720, 0.08, noise_seed("D1", seed), "/r1")
        n = [m.apply(grey, k).astype(float) - 128 for k in range(4)]
        assert abs(n[0].std() - 20.4) < 0.2 and abs(n[0].mean()) < 0.1
        for other in n[1:]:
            # no shifted copy of an earlier frame either: peak of the cross-correlation
            c = np.fft.irfft2(np.fft.rfft2(n[0][:, :, 0]) * np.conj(np.fft.rfft2(other[:, :, 0])))
            assert np.abs(c).max() / (n[0][:, :, 0].std() * other[:, :, 0].std() * c.size) < 0.01


def test_noise_seed():
    seeds = {noise_seed(p, s) for p in ("D1", "D2", "D3") for s in range(5)}
    assert len(seeds) == 15 and noise_seed("D1", 2) == noise_seed("D1", 2)
