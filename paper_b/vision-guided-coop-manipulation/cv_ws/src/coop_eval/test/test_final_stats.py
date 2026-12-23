import numpy as np
import pandas as pd

from coop_eval.final_stats import bootstrap_ci, compare_trials, mcnemar, trend


def test_mcnemar_counts_discordant_pairs():
    a = [1, 1, 0, 0, 1, 1]
    b = [1, 0, 1, 1, 1, 1]
    only_a, only_b, p = mcnemar(a, b)
    assert (only_a, only_b) == (1, 2) and 0.99 < p <= 1.0
    assert mcnemar([1, 1], [1, 1])[2] == 1.0


def test_bootstrap_ci_contains_the_median_of_a_constant_shift():
    lo, hi = bootstrap_ci(np.full(10, -2.0))
    assert lo == hi == -2.0


def trials():
    rows = []
    for seed in range(6):
        for pipe, shift in (("baseline", 0.0), ("improved", -3.0)):
            ok = not (pipe == "baseline" and seed == 0)
            rows.append({"pipeline": pipe, "condition": "nominal", "pose_id": "fixed", "seed": seed, "success": ok,
                         **{m: 40.0 + seed + shift for m in ["total_time", "grip_latency", "t_phase1_r1",
                                                              "t_phase1_r2", "t_phase2_r1", "t_phase2_r2"]}})
    return pd.DataFrame(rows)


def test_compare_trials_pairs_by_pose_and_seed_and_uses_only_trials_both_finished():
    r = compare_trials(trials(), "baseline", "improved").set_index("condition")
    assert r.loc["ALL", "pairs"] == 6 and r.loc["ALL", "only_improved"] == 1
    assert r.loc["ALL", "total_time_diff_median"] == -3.0
    assert r.loc["ALL", "total_time_diff_ci_low"] == r.loc["ALL", "total_time_diff_ci_high"] == -3.0


def test_trend_slope_of_grip_latency_against_asymmetry(tmp_path):
    poses = tmp_path / "p.yaml"
    poses.write_text("test:\n  A: {r1: {d: 1.0}, r2: {d: 1.0}}\n  B: {r1: {d: 2.0}, r2: {d: 1.0}}\n")
    t = pd.DataFrame([{"pipeline": "x", "pose_id": p, "seed": s, "success": True,
                       "grip_latency": 1.0 + 10.0 * a} for p, a in (("A", 0.0), ("B", 1.0)) for s in range(3)])
    res, _ = trend(t, poses)
    assert abs(res.slope_s_per_m[0] - 10.0) < 1e-9
