"""The plan's four sanity tests (Stage 3, section 3.5), on a small synthetic dataset."""
import json

import cv2
import numpy as np
import pandas as pd
import pytest
import yaml

from coop_eval import dataset
from coop_eval.evaluate import evaluate
from coop_task.start_poses import DISTANCES
from coop_vision.interfaces import Measurement, VisionPipeline
from coop_vision.oracle import OraclePipeline

RECT = {"blue": (400, 300, 120, 60), "red": (700, 200, 40, 40)}   # x, y, w, h
COLOUR = {"blue": (180, 80, 30), "red": (30, 60, 190)}   # red at hue 6: camera noise must not push it below 0


class Nothing(VisionPipeline):
    def process(self, bgr, cue, stamp):
        return Measurement(False)


class Shifted(OraclePipeline):
    def process(self, bgr, cue, stamp):
        m = super().process(bgr, cue, stamp)
        m.cx += 10
        return m


class Always(VisionPipeline):
    def process(self, bgr, cue, stamp):
        return Measurement(True, 5.0, 5.0, 1.0)


class Simple(VisionPipeline):
    """Colour threshold on an image with a known rectangle."""

    def process(self, bgr, cue, stamp):
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (90, 80, 80), (130, 255, 255)) if cue == "blue" else \
            cv2.inRange(hsv, (0, 80, 80), (10, 255, 255))
        ys, xs = np.nonzero(mask)
        return Measurement(len(xs) > 0, float(np.mean(xs)), float(np.mean(ys)), float(len(xs)), mask=mask) \
            if len(xs) else Measurement(False)


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    """Six frames per cue; the cue is absent in the first two of each."""
    root = tmp_path_factory.mktemp("gt")
    (root / "configs").mkdir()
    (root / "configs/conditions.yaml").write_text("nominal: {}\nnoise: {noise: 0.02}\n")
    labels = dataset.load_params()["labels"]
    seq = root / "dev_val" / "X_s0_nominal_r1"
    for d in ("rgb", "seg"):
        (seq / d).mkdir(parents=True)
    rows = []
    for k in range(12):
        cue, shown = ("blue" if k < 6 else "red"), k % 6 >= 2
        img, seg = np.full((720, 1280, 3), 200, np.uint8), np.zeros((720, 1280), np.uint8)
        x, y, w, h = RECT[cue]
        if shown:
            img[y:y + h, x:x + w] = COLOUR[cue]
            seg[y:y + h, x:x + w] = labels[f"{cue}_left"]
        cv2.imwrite(str(seq / "rgb" / f"{k:06d}.png"), img)
        cv2.imwrite(str(seq / "seg" / f"{k:06d}.png"), seg)
        c = (x + (w - 1) / 2, y + (h - 1) / 2) if shown else (np.nan, np.nan)
        rows.append({"frame": k, "stamp": k / 15, "phase": 1 if cue == "blue" else 2, "cue": cue, "visible": int(shown),
                     "true_cx": c[0], "true_cy": c[1], "true_area": w * h * shown, "distance": 0.5,
                     "proj_cx": c[0], "proj_cy": c[1]})
    pd.DataFrame(rows).to_csv(seq / "frames.csv", index=False)
    (seq / "meta.json").write_text(json.dumps({"pose": "X", "seed": 0, "light": "nominal", "robot": "r1", "frames": 12}))
    dataset.build_manifest(root, yaml.safe_load((root / "configs/conditions.yaml").read_text()))
    return root


def run(data, cls, tmp_path, conditions=("nominal",)):
    path = tmp_path / "p.yaml"
    module = "coop_vision.oracle" if cls is OraclePipeline else "test_evaluate"
    path.write_text(f"name: x\npipeline: {{class: {module}.{cls.__name__}}}\n"
                    "controller: {class: coop_vision.baseline_controller.BaselineController}\n")
    m, df = evaluate(path, "dev_val", list(conditions), tmp_path / "out", root=data, repo=data, workers=1)
    return m[m.cue == "both"].set_index("condition"), df


def test_oracle_is_perfect(data, tmp_path):
    m = run(data, OraclePipeline, tmp_path)[0].loc["nominal"]
    assert (m.detection_rate, m.false_positive_rate, m.iou_mean, m.centroid_error_p95) == (1, 0, 1, 0)
    assert m.distance_error_cm_median == 0


def test_nothing_detected(data, tmp_path):
    m = run(data, Nothing, tmp_path)[0].loc["nominal"]
    assert (m.detection_rate, m.false_positive_rate, m.iou_mean) == (0, 0, 0)


def test_shift_of_10_px(data, tmp_path):
    m = run(data, Shifted, tmp_path)[0].loc["nominal"]
    assert m.centroid_error_median == pytest.approx(10) and m.centroid_error_p95 == pytest.approx(10)


def test_rectangle_area_and_centroid(data, tmp_path):
    m, df = run(data, Simple, tmp_path, ("nominal", "noise"))
    assert (m.detection_rate == 1).all() and (m.false_positive_rate == 0).all()
    for cue, (x, y, w, h) in RECT.items():
        d = df[(df.cue == cue) & (df.visible == 1) & (df.condition == "nominal")]
        assert (d.area == w * h).all()
        assert np.allclose(d.cx, x + (w - 1) / 2) and np.allclose(d.cy, y + (h - 1) / 2)


def test_false_positives_are_counted(data, tmp_path):
    m = run(data, Always, tmp_path)[0].loc["nominal"]
    assert (m.detection_rate, m.false_positive_rate) == (0, 1)


def test_split_keeps_every_drive_together():
    poses = list(DISTANCES["dev"])
    val = [(p, s) for s in (0, 1, dataset.DETOUR_SEED) for p in poses if dataset.dev_split(p, s, poses) == "dev_val"]
    assert len(val) == 7 and len({p for p, _ in val}) == 7   # 29 % of 24 drives, 7 different poses
