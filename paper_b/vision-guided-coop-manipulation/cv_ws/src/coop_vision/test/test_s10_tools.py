import pandas as pd

from coop_vision.s10_tools import common_time, load, table


def trials(tmp_path, name, rows):
    cols = ["pose_set", "pose_id", "seed", "condition", "success", "failure_reason", "total_time", "grip_latency",
            "stop_distance_r1", "stop_distance_r2"]
    d = tmp_path / name
    d.mkdir()
    pd.DataFrame(rows, columns=cols).to_csv(d / "trials.csv", index=False)
    return f"{name}={d}"


def test_table_counts_success_stops_in_window_and_failures(tmp_path):
    a = trials(tmp_path, "baseline", [
        ["dev", "D1", 0, "dim_1", True, "", 80.0, 3.0, 0.140, 0.120],
        ["dev", "D2", 0, "dim_1", False, "grasp_failed", None, None, 0.110, 0.139],
        ["dev", "D2", 1, "dim_1", True, "", 70.0, 1.0, 0.140, 0.140],          # other seed: left out
        ["test", "T6", 0, "dim_1", True, "", 70.0, 1.0, 0.140, 0.140],         # test pose: left out (R2)
    ])
    b = trials(tmp_path, "improved", [["dev", "D1", 0, "dim_1", True, "", 76.0, 2.0, 0.141, 0.142]])
    t = load([a, b], seed=0)
    tab = table(t).set_index("version")
    assert tab.loc["baseline", "trials"] == 2 and tab.loc["baseline", "success"] == 1
    assert tab.loc["baseline", "stops_in_window"] == 2 and tab.loc["baseline", "failures"] == "D2:grasp_failed"
    assert tab.loc["improved", "time_s_mean"] == 76.0
    ct = common_time(t, "baseline", "improved")
    assert ct.loc["dim_1", ("baseline", "mean")] == 80.0 and ct.loc["dim_1", ("improved", "count")] == 1
