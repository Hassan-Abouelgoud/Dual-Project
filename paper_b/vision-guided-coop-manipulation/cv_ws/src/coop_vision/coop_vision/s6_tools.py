"""Stage 6 tools. Tuning uses dev_tune only (rule R2); decisions use evaluate on dev_val.

    python3 -m coop_vision.s6_tools tune --pipeline configs/pipelines/s6_x.yaml \\
        --grid '{"open": [3, 5]}' --conditions nominal noise_2 --stride 3 --out results/6_tune/x.csv
    python3 -m coop_vision.s6_tools calibrate --pipeline configs/pipelines/s6_x.yaml
    python3 -m coop_vision.s6_tools learn_hist --out configs/pipelines/s6_backproj_hist.npz

tune: every combination in --grid (keys of pipeline.params; dotted keys for nested ones, e.g.
"pre.ksize") is scored per condition with evaluate's own frame scoring, on every --stride-th frame
(use 1 for pipelines with memory). --settings gives a list of parameter sets instead. calibrate: the stop area the way D43 found the baseline's: the
median red area the pipeline measures at 0.1453 m (+-5 mm), nominal dev_tune drives, correct detections.
"""
import argparse
import copy
import itertools
import json
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[4]
STOP_AT, STOP_TOL = 0.1453, 0.005      # m, the oracle's trigger distance (D42) and the window around it


def _sequences(split, conditions):
    from coop_eval.dataset import Sequence  # noqa: F401  (import check)
    man = pd.read_csv(REPO / "data/gt/manifest.csv")
    man = man[man.split == split]
    return [(str(REPO / "data/gt" / split / r.sequence_id), c) for c in conditions for r in man.itertuples()
            if c in r.conditions.split()]


def _score(job):
    folder, condition, pipeline_yaml, stride, nominal_only_drives = job
    from coop_eval.dataset import Sequence
    from coop_eval.evaluate import run_pipeline, score
    from coop_task.conditions import load_conditions
    from coop_vision.loader import load_pipeline
    cv2.setNumThreads(1)
    seq = Sequence(folder, condition, load_conditions(REPO / "configs/conditions.yaml"))
    if nominal_only_drives and seq.meta.get("detour"):
        return pd.DataFrame()
    pipe = load_pipeline(pipeline_yaml, seq.side)[1]
    pipe.reset()
    rows = []
    for i in range(0, len(seq), stride):
        f, _, truth, m = run_pipeline(pipe, seq, i)
        rows.append({**score(f, truth, m), "condition": condition, "ms": m.proc_ms})
    return pd.DataFrame(rows)


def _frames(pipeline_yaml, split, conditions, stride, workers, skip_detours=False):
    jobs = [(f, c, str(pipeline_yaml), stride, skip_detours) for f, c in _sequences(split, conditions)]
    with ProcessPoolExecutor(workers, get_context("forkserver")) as pool:
        return pd.concat(list(pool.map(_score, jobs)), ignore_index=True)


def summary(df):
    vis, absent = df[df.visible == 1], df[df.true_area == 0]
    hit = vis[vis.hit == 1]
    return {"detection_rate": vis.hit.mean(), "false_positive_rate": absent.detected.mean() if len(absent) else np.nan,
            "centroid_error_median": hit.centroid_error.median(), "iou_mean": vis.iou.mean(),
            "ms_median": df.ms.median()}


def _set(params, key, value):
    *path, last = key.split(".")
    for p in path:
        params = params[p]
    params[last] = value


def tune(args):
    base = yaml.safe_load(Path(args.pipeline).read_text())
    grid = json.loads(args.grid)
    keys = list(grid)
    settings = json.loads(args.settings) if args.settings else \
        [dict(zip(keys, v)) for v in itertools.product(*(grid[k] for k in keys))]
    out, rows = Path(args.out), []
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for chosen in settings:
            cfg = copy.deepcopy(base)
            for k, v in chosen.items():
                _set(cfg["pipeline"]["params"], k, v)
            path = Path(tmp) / "p.yaml"
            path.write_text(yaml.safe_dump(cfg))
            t = time.time()
            df = _frames(path, "dev_tune", args.conditions, args.stride, args.workers)
            setting = json.dumps(chosen)
            for c, part in [*df.groupby("condition", sort=False), ("ALL", df)]:
                for cue, p in (("both", part), ("blue", part[part.cue == "blue"]), ("red", part[part.cue == "red"])):
                    rows.append({"setting": setting, "condition": c, "cue": cue, **summary(p)})
            pd.DataFrame(rows).round(4).to_csv(out, index=False)
            s = pd.DataFrame(rows)
            s = s[(s.setting == setting) & (s.cue == "both")]
            print(f"{setting} ({time.time() - t:.0f} s)\n" +
                  s[["condition", "detection_rate", "false_positive_rate", "centroid_error_median", "ms_median"]]
                  .to_string(index=False, float_format=lambda x: f"{x:.4f}"), flush=True)


def calibrate(args):
    df = _frames(args.pipeline, "dev_tune", ["nominal"], 1, args.workers, skip_detours=True)
    near = df[(df.cue == "red") & (df.hit == 1) & ((df.true_distance - STOP_AT).abs() <= STOP_TOL)]
    print(f"{len(near)} frames at {STOP_AT} +- {STOP_TOL} m: median area {near.area.median():.0f} px^2 "
          f"(p25 {near.area.quantile(.25):.0f}, p75 {near.area.quantile(.75):.0f})")


def learn_hist(args):
    """Hue-saturation histograms of cue pixels divided by those of all pixels (Swain's ratio
    histogram), scaled to 0..255, from every lighting of dev_tune (every --stride-th frame)."""
    from coop_eval.dataset import Sequence
    from coop_task.conditions import load_conditions
    conds = load_conditions(REPO / "configs/conditions.yaml")
    bins = [args.hue_bins, args.sat_bins]
    acc = {"blue": np.zeros(bins), "red": np.zeros(bins), "all": np.zeros(bins)}
    man = pd.read_csv(REPO / "data/gt/manifest.csv")
    for r in man[man.split == "dev_tune"].itertuples():
        seq = Sequence(REPO / "data/gt/dev_tune" / r.sequence_id, r.light, conds)
        for i in range(0, len(seq), args.stride):
            f, img, truth = seq.read(i)
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            h = cv2.calcHist([hsv], [0, 1], None, bins, [0, 180, 0, 256])
            acc["all"] += h
            if truth.any():
                acc[f.cue] += cv2.calcHist([hsv], [0, 1], truth.astype(np.uint8), bins, [0, 180, 0, 256])
    out = {"bins": np.array(bins)}
    for cue in ("blue", "red"):
        ratio = acc[cue] / np.maximum(acc["all"], 1)
        out[cue] = (255 * ratio / ratio.max()).astype(np.float32)
    np.savez(args.out, **out)
    print("wrote", args.out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tune")
    t.add_argument("--pipeline", required=True)
    t.add_argument("--grid", default="{}", help="all combinations of these values")
    t.add_argument("--settings", help="instead of --grid: a JSON list of parameter dicts, tried in turn")
    t.add_argument("--conditions", nargs="+", default=["nominal"])
    t.add_argument("--stride", type=int, default=3)
    t.add_argument("--workers", type=int, default=8)
    t.add_argument("--out", required=True)
    c = sub.add_parser("calibrate")
    c.add_argument("--pipeline", required=True)
    c.add_argument("--workers", type=int, default=8)
    h = sub.add_parser("learn_hist")
    h.add_argument("--out", required=True)
    h.add_argument("--stride", type=int, default=10)
    h.add_argument("--hue_bins", type=int, default=45)
    h.add_argument("--sat_bins", type=int, default=32)
    a = ap.parse_args()
    {"tune": tune, "calibrate": calibrate, "learn_hist": learn_hist}[a.cmd](a)


if __name__ == "__main__":
    main()
