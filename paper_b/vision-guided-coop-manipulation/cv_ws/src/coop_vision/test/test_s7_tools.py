import re

import numpy as np
import pandas as pd
import pytest
import yaml
from s7_helpers import PIPELINES, baseline_params

from coop_vision import s7_tools
from coop_vision.loader import _make

NEEDS_K = {"s7_area_model": {"k": 16.4}, "s7_ellipse": {"k_major": 10.0, "k": 16.4}, "s7_kalman_distance": {"k": 16.4}}


def test_fit_constant_recovers_k_and_reports_error_per_bin():
    rng = np.random.default_rng(1)
    d = rng.uniform(0.1, 0.6, 500)
    raw = d / 16.4 * rng.normal(1, 0.02, 500)
    k, table = s7_tools.fit_constant(d, raw, 0.1, 0.6)
    assert k == pytest.approx(16.4, rel=0.01)
    assert table.frames.sum() == 500 and (table.median_error_pct < 5).all()


def test_fit_constant_uses_only_the_requested_range():
    d = np.array([0.05, 0.2, 0.3, 2.0])
    raw = np.array([1.0, d[1] / 10, d[2] / 10, 1.0])
    assert s7_tools.fit_constant(d, raw, 0.1, 0.5)[0] == pytest.approx(10.0)
    with pytest.raises(ValueError):
        s7_tools.fit_constant(d, raw, 5.0, 6.0)


def test_write_constant_keeps_comments_and_other_lines(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("# note\nname: x\npipeline:\n  params:\n    k: null\n    k_major: 3  # keep\n    area_range: [1, 2]\n")
    s7_tools.write_constant(f, "k", 16.39312)
    text = f.read_text()
    assert "k: 16.3931\n" in text and "k_major: 3  # keep" in text and text.startswith("# note")
    assert yaml.safe_load(text)["pipeline"]["params"]["k"] == pytest.approx(16.3931)
    with pytest.raises(ValueError):
        s7_tools.write_constant(f, "missing", 1.0)


def frames(est_delay=0, seed=0):
    rng = np.random.default_rng(seed)
    n = 80
    true = 100 + 8 * np.arange(n, dtype=float)
    est = np.concatenate([np.full(est_delay, true[0]), true])[:n] + rng.normal(0, 0.0, n)
    return pd.DataFrame({"sequence_id": "s", "condition": "nominal", "frame": np.arange(n), "cue": "blue",
                         "visible": 1, "detected": 1, "hit": (np.abs(est - true) <= 20).astype(int), "cx": est,
                         "true_cx": true})


@pytest.mark.parametrize("delay", [0, 1, 3])
def test_lag_is_found_in_frames(delay):
    row = s7_tools.lag_and_jitter(frames(delay)).iloc[0]
    assert row.lag_frames == delay and row.error_at_best_lag_px == pytest.approx(0, abs=1e-9)
    assert row.moving_frames > 50


def test_jitter_is_the_spread_of_frame_to_frame_error_changes():
    df = frames()
    df["cx"] += np.tile([2.0, -2.0], 40)
    row = s7_tools.lag_and_jitter(df).iloc[0]
    assert row.jitter_px == pytest.approx(4.0, abs=0.1)


def test_missing_detections_do_not_break_the_lag():
    df = frames(2)
    df.loc[10:20, ["hit", "detected"]] = 0
    df.loc[10:20, "cx"] = np.nan
    assert s7_tools.lag_and_jitter(df).iloc[0].lag_frames == 2


def test_lag_beyond_the_hit_radius_is_still_measured():
    # 8 px per frame and 4 frames of delay = 32 px behind: no frame is a hit, the lag must still show
    df = frames(4)
    assert (df.hit.iloc[10:] == 0).all()
    assert s7_tools.lag_and_jitter(df).iloc[0].lag_frames == 4


def test_wrong_blobs_far_from_the_truth_are_left_out_of_the_lag():
    df = frames(1)
    df.loc[30:40, "cx"] = 1200.0
    assert s7_tools.lag_and_jitter(df).iloc[0].lag_frames == 1


def drive(area, distance=None, detour=False):
    n = len(area)
    d = np.linspace(0.30, 0.138, n)
    return pd.DataFrame({"sequence_id": "s", "condition": "nominal_detour" if detour else "nominal",
                         "frame": np.arange(n), "cue": "red", "detected": 1, "area": area, "true_distance": d,
                         "distance": d if distance is None else distance})


def test_stop_replay_reports_the_true_distance_of_the_first_trigger():
    df = drive(np.linspace(3000, 14000, 50))
    first = df[df.area >= 12700].iloc[0].true_distance
    r = s7_tools.stop_replay(df, {"area": 12700}).iloc[0]
    assert r.stop_distance == pytest.approx(first)
    assert r.verdict == ("in_window" if abs(first - 0.1453) <= 0.005 else "early" if first > 0.1453 else "late")


def test_stop_replay_verdicts():
    area = np.linspace(3000, 14000, 50)
    spike = area.copy()
    spike[5] = 20000                                          # one noisy frame far away
    assert s7_tools.stop_replay(drive(spike), {"area": 12700}).iloc[0].verdict == "early"
    assert s7_tools.stop_replay(drive(area), {"area": 99999}).iloc[0].verdict == "late"
    df = drive(area)
    assert s7_tools.stop_replay(df, {"distance": 0.1453}).iloc[0].verdict == "in_window"
    assert s7_tools.stop_replay(drive(area, detour=True), {"area": 12700}).empty


def test_undetected_frames_never_stop_the_robot():
    df = drive(np.linspace(3000, 14000, 50))
    df["detected"] = 0
    assert s7_tools.stop_replay(df, {"area": 12700}).iloc[0].verdict == "late"


def test_set_reaches_lists_and_nested_keys():
    tree = {"r": [4, 100], "min_area": {"red": 1}}
    s7_tools._set(tree, "r.0", 9)
    s7_tools._set(tree, "min_area.red", 50)
    assert tree == {"r": [9, 100], "min_area": {"red": 50}}


def test_tuning_commands_refuse_dev_val(monkeypatch):
    for cmd in ("calibrate", "stop-area"):
        monkeypatch.setattr("sys.argv", ["s7_tools", cmd, "--pipeline", "x.yaml", "--split", "dev_val"])
        with pytest.raises(SystemExit):
            s7_tools.main()


@pytest.mark.parametrize("path", sorted(PIPELINES.glob("s7_*.yaml")), ids=lambda p: p.stem)
def test_every_stage7_yaml_builds_and_changes_only_the_pipeline_and_the_stop_rule(path):
    cfg = yaml.safe_load(path.read_text())
    base = yaml.safe_load((PIPELINES / "baseline.yaml").read_text())
    assert cfg["name"] == path.stem
    for key in ("blue", "red"):
        assert cfg["pipeline"]["params"][key] == base["pipeline"]["params"][key]
    ctrl, base_ctrl = cfg["controller"], base["controller"]
    assert ctrl["class"] == base_ctrl["class"]
    assert {k: v for k, v in ctrl["params"].items() if k != "stop"} == {k: v for k, v in base_ctrl["params"].items() if k != "stop"}
    expected = {"distance": 0.1453} if path.stem in NEEDS_K or path.stem == "s7_known_size" else \
        {"area": 8266} if path.stem == "s7_subpixel" else {"area": 12700}
    assert ctrl["params"]["stop"] == expected
    params = {**cfg["pipeline"]["params"], **NEEDS_K.get(path.stem, {})}
    pipe = _make({**cfg["pipeline"], "params": params}, "left")
    pipe.reset()
    assert pipe.process(np.zeros((720, 1280, 3), np.uint8), "blue", 0.0).detected is False


def test_unfitted_yamls_refuse_to_run():
    for name in NEEDS_K:
        cfg = yaml.safe_load((PIPELINES / f"{name}.yaml").read_text())
        params = {**cfg["pipeline"]["params"], "k": None, "k_major": None}
        with pytest.raises(ValueError):
            _make({**cfg["pipeline"], "params": params}, "left")


def test_the_distance_yamls_are_fitted_on_dev_tune():
    # D65: k and k_major fitted on dev_tune at 0.12 to 0.20 m, results/7_calibrate/
    for name in NEEDS_K:
        params = yaml.safe_load((PIPELINES / f"{name}.yaml").read_text())["pipeline"]["params"]
        assert params["k"] == pytest.approx(16.3331)
    assert yaml.safe_load((PIPELINES / "s7_ellipse.yaml").read_text())["pipeline"]["params"]["k_major"] == \
        pytest.approx(19.3059)


def test_write_stop_area_changes_only_the_area(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("controller:\n  params:\n    kp: 0.003\n    stop: {area: null}\n    other: 1\n")
    s7_tools.write_stop_area(f, 5432.7)
    cfg = yaml.safe_load(f.read_text())["controller"]["params"]
    assert cfg == {"kp": 0.003, "stop": {"area": 5433}, "other": 1}
    f.write_text("controller:\n  params:\n    stop: {distance: 0.1453}\n")
    with pytest.raises(ValueError):
        s7_tools.write_stop_area(f, 1)


def test_the_subpixel_yaml_cannot_run_in_the_loop_before_its_stop_area_is_set():
    from coop_vision.baseline_controller import BaselineController
    from coop_vision.interfaces import Measurement
    cfg = yaml.safe_load((PIPELINES / "s7_subpixel.yaml").read_text())["controller"]["params"]
    with pytest.raises(TypeError):
        BaselineController({**cfg, "stop": {"area": None}}).phase2(Measurement(True, 640.0, 360.0, 5000.0), 0.0)
    # set by `s7_tools stop-area` (D43's method): stops at 8266 mask pixels, not before
    assert BaselineController(cfg).phase2(Measurement(True, 640.0, 360.0, 8300.0), 0.0)[1] is True
    assert BaselineController(cfg).phase2(Measurement(True, 640.0, 360.0, 8000.0), 0.0)[1] is False
