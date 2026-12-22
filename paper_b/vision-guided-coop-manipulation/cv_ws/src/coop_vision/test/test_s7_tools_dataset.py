import sys
import types
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml
from s7_helpers import image

from coop_vision import s7_tools

K = 16.4


class FakeSequence:
    """Stands in for coop_eval.dataset.Sequence: one red-cue approach from 0.7 m to 0.12 m, plus a blue frame first."""

    def __init__(self, folder, condition, conds):
        self.side = "left"
        steps = np.linspace(0.7, 0.12, 60)
        self.rows = [SimpleNamespace(cue="blue", visible=True, distance=2.0, true_cx=640.0, true_cy=360.0, stamp=0.0)]
        self.rows += [SimpleNamespace(cue="red", visible=True, distance=float(d), true_cx=640.0, true_cy=360.0,
                                      stamp=(i + 1) / 15) for i, d in enumerate(steps)]

    def __len__(self):
        return len(self.rows)

    def read(self, i):
        f = self.rows[i]
        side = int(round(K / f.distance))
        return f, image(("rect", 0, 200, 150, 640 - side // 2, 360 - side // 2, side + 1, side + 1)), None


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    ds = types.ModuleType("coop_eval.dataset")
    ds.Sequence, ds.DETOUR_SEED = FakeSequence, 10
    cond = types.ModuleType("coop_task.conditions")
    cond.load_conditions = lambda path: {"nominal": {}}
    for name, mod in (("coop_eval", types.ModuleType("coop_eval")), ("coop_eval.dataset", ds),
                      ("coop_task", types.ModuleType("coop_task")), ("coop_task.conditions", cond)):
        monkeypatch.setitem(sys.modules, name, mod)
    pd.DataFrame([{"sequence_id": "D1_s0_nominal_r1", "split": "dev_tune", "seed": 0, "conditions": "nominal"},
                  {"sequence_id": "D1_s10_nominal_r1", "split": "dev_tune", "seed": 10, "conditions": "nominal"},
                  {"sequence_id": "D2_s0_dim_1_r1", "split": "dev_tune", "seed": 0, "conditions": "dim_1"}]
                 ).to_csv(tmp_path / "manifest.csv", index=False)
    return tmp_path


def test_red_frames_skip_blue_detours_and_other_lights(dataset):
    cls, params = s7_tools.build_pipeline(_yaml(dataset, "area"), raw=True)
    got = list(s7_tools.red_frames(cls, params, "dev_tune", dataset, 0.1, 0.6, 1))
    assert len(got) == sum(0.1 <= d <= 0.6 for d in np.linspace(0.7, 0.12, 60)) and all(f.cue == "red" for f, _ in got)


def _yaml(tmp, kind):
    path = tmp / f"{kind}.yaml"
    params = {"blue": [[[90, 80, 80], [130, 255, 255]]], "red": [[[0, 80, 80], [10, 255, 255]], [[160, 80, 80], [179, 255, 255]]]}
    cls = "coop_vision.s7_distance.AreaModelPipeline" if kind == "area" else "coop_vision.s7_centroid.SubPixelPipeline"
    path.write_text(yaml.safe_dump({"name": kind, "pipeline": {"class": cls, "params": {**params, "k": None} if kind == "area" else params},
                                    "controller": {"class": "x", "params": {"stop": {"area": None}}}}, default_flow_style=None)
                    .replace("area: null", "area: null"))
    return path


def test_calibrate_recovers_k_and_writes_it(dataset):
    path = _yaml(dataset, "area")
    k, table = s7_tools.calibrate(path, "dev_tune", dataset, 0.1, 0.6, 1, True, [])
    assert k == pytest.approx(K, rel=0.02) and (table.median_error_pct < 4).all()
    assert yaml.safe_load(path.read_text())["pipeline"]["params"]["k"] == pytest.approx(K, rel=0.02)


def test_stop_area_gives_the_area_at_the_stop_distance(dataset):
    path = _yaml(dataset, "subpixel")
    area = s7_tools.stop_area(path, "dev_tune", dataset, 0.1453, 0.01, 1, False)
    assert area == pytest.approx((K / 0.1453) ** 2, rel=0.08)


def test_lag_report_joins_the_truth_of_each_sequence(dataset):
    n = 40
    true = 100 + 6 * np.arange(n, dtype=float)
    folder = dataset / "dev_val" / "S1"
    folder.mkdir(parents=True)
    pd.DataFrame({"frame": np.arange(n), "true_cx": true}).to_csv(folder / "frames.csv", index=False)
    est = np.concatenate([[true[0]] * 2, true])[:n]
    pd.DataFrame({"sequence_id": "S1", "condition": "nominal", "frame": np.arange(n), "cue": "blue", "visible": 1,
                  "hit": 1, "detected": 1, "cx": est}).to_csv(dataset / "frames.csv.gz", index=False)
    table = s7_tools.lag_report(dataset / "frames.csv.gz", "dev_val", dataset, dataset / "lag.csv")
    assert table.iloc[0].lag_frames == 2 and (dataset / "lag.csv").exists()
