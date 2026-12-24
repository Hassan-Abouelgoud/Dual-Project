import numpy as np
import pandas as pd
import pytest

from coop_vision import s8_tools as s


def test_error_metrics_follow_stage_5_formulas():
    t = np.arange(10) * 0.1
    e = np.array([200, 100, -50, 20, 10, 5, 0, 0, 0, 0], float)
    m = s.error_metrics(t, e)
    assert m["settling_s"] == pytest.approx(0.3)
    assert m["overshoot_px"] == pytest.approx(50)
    assert m["steady_px"] == pytest.approx(np.mean([20, 10, 5, 0, 0, 0, 0]))
    assert m["jitter_px"] == pytest.approx(np.std(np.diff(e[3:])))


def test_undetected_frames_count_as_outside_the_band():
    t = np.arange(6) * 0.1
    e = np.array([10, 5, np.nan, 5, 5, 5])
    m = s.error_metrics(t, e)
    assert m["settling_s"] == pytest.approx(0.3)


def test_never_settles_gives_nan():
    m = s.error_metrics(np.arange(4) * 0.1, np.array([100, 80, 60, 50.0]))
    assert np.isnan(m["settling_s"]) and np.isnan(m["steady_px"]) and m["overshoot_px"] == 0


def test_caps_flags_a_violation():
    f = pd.DataFrame({"cmd_vx": [0.05, 0.06], "cmd_vy": [0.07, 0], "cmd_wz": [1, 0]})
    assert not s.caps(f, {"forward": 0.05, "lateral": 0.07, "yaw": 1.0})["ok"]
    assert s.caps(f.iloc[:1], {"forward": 0.05, "lateral": 0.07, "yaw": 1.0})["ok"]


def make_run(tmp_path, name, pose_ids, success=True):
    trials, frames = [], []
    for i, pose in enumerate(pose_ids):
        tid = f"{name}_{i}"
        row = {"trial_id": tid, "pipeline": name, "condition": "nominal", "pose_set": "dev", "pose_id": pose, "seed": 0,
               "success": success, "grip_latency": 1.5 + i, "stop_distance_r1": 0.15, "stop_distance_r2": 0.14}
        for r in s.ROBOTS:
            row[f"t_phase1_{r}"], row[f"t_phase2_{r}"] = 5.0, 10.0
        trials.append(row)
        for r in s.ROBOTS:
            for k in range(8):
                frames.append(dict(trial_id=tid, robot=r, phase="2", stamp=k / 15, detected=True, error_px=100 / (k + 1),
                                   cmd_vx=0.05, cmd_vy=0, cmd_wz=0.1))
    d = tmp_path / name
    d.mkdir()
    pd.DataFrame(trials).to_csv(d / "trials.csv", index=False)
    pd.DataFrame(frames).to_csv(d / "frames.csv", index=False)
    return d


def test_report_splits_symmetric_and_asymmetric(tmp_path):
    d = make_run(tmp_path, "a", ["D2", "D7"])
    trials, frames = s.load_runs([d])
    per_trial, per_robot = s.report(trials, frames, {"D2": 0.0, "D7": 1.2}, 1.0, 30, 0.1453)
    groups = per_trial.index.get_level_values("group")
    assert set(groups) == {"symmetric", "asymmetric"}
    row = per_trial.xs("asymmetric", level="group").iloc[0]
    assert row.trials == 1 and row.success_rate == 1.0 and row.stop_error_mean == pytest.approx(0.0, abs=0.0101)
    assert (per_robot.phase2_s_mean == 10).all()


def test_plot_writes_a_file(tmp_path):
    d = make_run(tmp_path, "a", ["D2"])
    out = tmp_path / "f.png"
    s.plot([str(d)], "D2", 0, str(out))
    assert out.stat().st_size > 1000
