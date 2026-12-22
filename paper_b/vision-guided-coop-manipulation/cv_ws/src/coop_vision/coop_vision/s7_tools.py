"""Stage 7 analysis tools. Run from the repository's root folder.

    python3 -m coop_vision.s7_tools calibrate --pipeline configs/pipelines/s7_area_model.yaml --write
    python3 -m coop_vision.s7_tools stop-area --pipeline configs/pipelines/s7_subpixel.yaml --write
    python3 -m coop_vision.s7_tools lag --frames results/7_kalman_offline/frames.csv.gz --split dev_val
    python3 -m coop_vision.s7_tools tune --pipeline configs/pipelines/s7_kalman.yaml \
        --settings '[{"r.0": 4}, {"r.0": 16}]' --conditions nominal noise_2 --out results/7_tune/kalman.csv
    python3 -m coop_vision.s7_tools report --runs results/5_baseline_offline results/7_kalman_offline \
        --conditions nominal dim_1 --out results/7_compare.csv

tune and report give, per condition: detection, false positives, centroid error, jitter, lag, distance error
and the stop replay. Stop replay: on every normal (non-detour) drive, the first red frame where the
pipeline's own stop rule (`controller.params.stop`) fires; the true distance there is the stop distance.
The robot coasts about 5 mm after the trigger (D42), so a trigger at 0.1453 +- 5 mm leaves it inside the
grasp window of 0.135 to 0.145 m ("in_window"); earlier is "early", later or never is "late" (the
recorded drives end at about 0.138 m, where the oracle stopped).
"""
import argparse
import re
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HIT = 20
LAG_GATE = 100       # px: detections further from the truth are wrong blobs, not lag, and are left out of the lag
STOP_AT, STOP_TOL = 0.1453, 0.005
FRAME_MS = 1000 / 15
BINS = [0.10, 0.15, 0.20, 0.30, 0.50, 1.00, 3.00]


def fit_constant(true_distance, raw, low, high):
    """k with true_distance = k * raw (median ratio) on the true distances in [low, high], and the error per distance bin."""
    d, r = np.asarray(true_distance, float), np.asarray(raw, float)
    keep = np.isfinite(d) & np.isfinite(r) & (r > 0) & (d >= low) & (d <= high)
    if not keep.any():
        raise ValueError("no usable frames in that range")
    k = float(np.median(d[keep] / r[keep]))
    rel = np.abs(k * r[keep] - d[keep]) / d[keep]
    rows = []
    for lo, hi in zip(BINS[:-1], BINS[1:]):
        sel = (d[keep] >= lo) & (d[keep] < hi)
        if sel.any():
            rows.append({"from_m": lo, "to_m": hi, "frames": int(sel.sum()),
                         "median_error_pct": 100 * float(np.median(rel[sel])),
                         "p95_error_pct": 100 * float(np.percentile(rel[sel], 95))})
    return k, pd.DataFrame(rows)


def write_constant(path, key, value):
    """Replace `key: ...` in a pipeline YAML, keeping everything else."""
    text = Path(path).read_text()
    new, n = re.subn(rf"^(\s+){key}:\s*[^\s#]+", rf"\g<1>{key}: {value:.6g}", text, count=1, flags=re.M)
    if n != 1:
        raise ValueError(f"{path} has no `{key}:` line")
    Path(path).write_text(new)


def write_stop_area(path, value):
    """Set the area of `stop: {area: ...}` in a pipeline YAML."""
    text = Path(path).read_text()
    new, n = re.subn(r"^(\s+stop:\s*\{area:\s*)[^\s,}#]+", rf"\g<1>{value:.0f}", text, count=1, flags=re.M)
    if n != 1:
        raise ValueError(f"{path} has no `stop: {{area: ...}}` line")
    Path(path).write_text(new)


def build_pipeline(path, raw):
    cfg = yaml.safe_load(Path(path).read_text())
    module, name = cfg["pipeline"]["class"].rsplit(".", 1)
    cls = getattr(import_module(module), name)
    return cls, {**(cfg["pipeline"].get("params") or {}), **({"raw": True} if raw else {})}


def red_frames(cls, params, split, root, low, high, step):
    """Correctly detected red rims of the nominal, non-detour drives with true distance in [low, high] -> (frame row, Measurement)."""
    from coop_eval.dataset import DETOUR_SEED, Sequence
    from coop_task.conditions import load_conditions
    conds = load_conditions(Path("configs/conditions.yaml"))
    man = pd.read_csv(Path(root) / "manifest.csv")
    man = man[(man.split == split) & (man.seed != DETOUR_SEED) & man.conditions.str.split().apply(lambda c: "nominal" in c)]
    for r in man.itertuples():
        seq = Sequence(Path(root) / r.split / r.sequence_id, "nominal", conds)
        pipe = cls(params, seq.side)
        pipe.reset()
        used = 0
        for i in range(len(seq)):
            # every frame goes through the pipeline, so that filters have their history (Kalman, smoothing)
            f, img, _ = seq.read(i)
            m = pipe.process(img, f.cue, float(f.stamp))
            if f.cue != "red" or not f.visible or not low <= f.distance <= high:
                continue
            used += 1
            if (used - 1) % step == 0 and m.detected and np.hypot(m.cx - f.true_cx, m.cy - f.true_cy) <= HIT:
                yield f, m


def calibrate(pipeline, split, root, low, high, step, write, also):
    cls, params = build_pipeline(pipeline, raw=True)
    pairs = [(f.distance, m.distance) for f, m in red_frames(cls, params, split, root, low, high, step)
             if np.isfinite(m.distance)]
    k, table = fit_constant(*zip(*pairs), low, high)
    key = cls.constant_key
    print(f"{cls.__name__}: {key} = {k:.6g} from {len(pairs)} frames of {split} with true distance {low} to {high} m")
    print(table.round(2).to_string(index=False))
    if write:
        for target in [pipeline, *also]:
            write_constant(target, key, k)
            print(f"wrote {key} to {target}")
    return k, table


def stop_area(pipeline, split, root, target, band, step, write):
    """Median detected area at the stop distance (the method of D43): the stop threshold for a pipeline whose area differs."""
    cls, params = build_pipeline(pipeline, raw=False)
    areas = [m.area for f, m in red_frames(cls, params, split, root, target - band, target + band, step)]
    if not areas:
        raise ValueError("no frames within the band")
    area = float(np.median(areas))
    print(f"{cls.__name__}: median area {area:.0f} px^2 at {target} m +- {band} m, {len(areas)} frames "
          f"(quartiles {np.percentile(areas, 25):.0f} to {np.percentile(areas, 75):.0f})")
    if write:
        write_stop_area(pipeline, area)
        print(f"wrote stop area to {pipeline}")
    return area


def lag_and_jitter(df, max_lag=8, min_motion=1.0):
    """df: frames of `evaluate` joined with true_cx. -> one row per condition: lag in frames, jitter in px.

    Lag: the shift L (frames) at which the detected cx[t] is closest to the true cx[t - L], on frames where the
    true centroid moves by at least `min_motion` px per frame. All detections within LAG_GATE px count, not only
    hits (<= 20 px): a filter lagging by more than 20 px would otherwise drop out and hide its own lag.
    Jitter: standard deviation of the frame-to-frame change of the centroid error on consecutive correctly
    detected frames.
    """
    rows = []
    for cond, part in df.groupby("condition", sort=False):
        total, count, steps = np.zeros(max_lag + 1), np.zeros(max_lag + 1), []
        for _, g in part.groupby(["sequence_id", "cue"]):
            n = int(g.frame.max()) + 1
            est, tru = np.full(n, np.nan), np.full(n, np.nan)
            fr = g.frame.to_numpy()
            vis = (g.visible == 1).to_numpy()
            near = vis & (g.detected == 1).to_numpy() & (np.abs(g.cx - g.true_cx) <= LAG_GATE).to_numpy()
            hit = (g.hit == 1).to_numpy()
            est, est_hit = np.full(n, np.nan), np.full(n, np.nan)
            est[fr[near]] = g.cx.to_numpy()[near]
            est_hit[fr[hit]] = g.cx.to_numpy()[hit]
            tru[fr[vis]] = g.true_cx.to_numpy()[vis]
            motion = np.abs(np.diff(tru, prepend=np.nan)) >= min_motion
            for lag in range(max_lag + 1):
                a, b = est[lag:], tru[:n - lag]
                sel = np.isfinite(a) & np.isfinite(b) & motion[:n - lag]
                total[lag] += np.abs(a[sel] - b[sel]).sum()
                count[lag] += sel.sum()
            err = est_hit - tru
            both = np.isfinite(err[1:]) & np.isfinite(err[:-1])
            steps.extend((err[1:] - err[:-1])[both])
        mean = np.where(count > 0, total / np.maximum(count, 1), np.nan)
        best = int(np.nanargmin(mean)) if np.isfinite(mean).any() else -1
        rows.append({"condition": cond, "moving_frames": int(count[0]),
                     "lag_frames": best, "lag_ms": best * FRAME_MS if best >= 0 else np.nan,
                     "error_at_lag0_px": mean[0], "error_at_best_lag_px": mean[best] if best >= 0 else np.nan,
                     "jitter_px": float(np.std(steps)) if steps else np.nan, "jitter_frames": len(steps)})
    return pd.DataFrame(rows)


def stop_replay(df, stop):
    """Frames of `evaluate` (one pipeline) and its stop rule -> one row per normal drive and condition."""
    rows = []
    red = df[(df.cue == "red") & ~df.condition.str.endswith("_detour")]
    for (sid, cond), g in red.groupby(["sequence_id", "condition"], sort=False):
        g = g.sort_values("frame")
        fire = g.detected == 1
        rule = pd.Series(False, index=g.index)
        if stop.get("distance") is not None:
            rule |= g.distance <= stop["distance"]
        if stop.get("area") is not None:
            rule |= g.area >= stop["area"]
        fired = g[fire & rule]
        d = float(fired.true_distance.iloc[0]) if len(fired) else np.nan
        verdict = "late" if not len(fired) or d < STOP_AT - STOP_TOL else "early" if d > STOP_AT + STOP_TOL else "in_window"
        rows.append({"sequence_id": sid, "condition": cond, "stop_distance": d, "verdict": verdict})
    return pd.DataFrame(rows)


def stop_summary(replay):
    rows = []
    for cond, g in replay.groupby("condition", sort=False):
        err = (g.stop_distance - STOP_AT) * 1000
        rows.append({"condition": cond, "drives": len(g), "stop_in_window": (g.verdict == "in_window").mean(),
                     "stop_early": (g.verdict == "early").mean(), "stop_late": (g.verdict == "late").mean(),
                     "stop_error_mm_median": float(err.median()) if err.notna().any() else np.nan,
                     "stop_error_mm_max_abs": float(err.abs().max()) if err.notna().any() else np.nan})
    return pd.DataFrame(rows)


def summarise(df, stop):
    """evaluate's per-frame table (with true_cx) -> one row per condition with every Stage 7 measure."""
    from coop_eval.evaluate import table
    m = table(df)
    m = m[m.cue == "both"].drop(columns="cue")
    keep = ["condition", "detection_rate", "false_positive_rate", "centroid_error_median", "centroid_error_p95"]
    out = m[keep].merge(lag_and_jitter(df)[["condition", "lag_frames", "error_at_lag0_px", "jitter_px"]],
                        on="condition", how="left")
    red = table(df)
    red = red[red.cue == "red"][["condition", "distance_error_cm_median", "distance_error_cm_p95"]]
    out = out.merge(red, on="condition", how="left")
    out = out.merge(stop_summary(stop_replay(df, stop)), on="condition", how="left")
    if "ms" in df:
        out = out.merge(df.groupby("condition").ms.median().rename("ms_median").reset_index(), on="condition", how="left")
    return out


def _score_job(job):
    """One sequence and condition through a pipeline -> evaluate's frame rows plus true_cx and ms."""
    folder, condition, pipeline_yaml = job
    import cv2
    from coop_eval.dataset import Sequence
    from coop_eval.evaluate import run_pipeline, score
    from coop_task.conditions import load_conditions
    from coop_vision.loader import load_pipeline
    cv2.setNumThreads(1)
    seq = Sequence(folder, condition, load_conditions(Path("configs/conditions.yaml")))
    pipe = load_pipeline(pipeline_yaml, seq.side)[1]
    pipe.reset()
    rows = []
    for i in range(len(seq)):
        f, _, truth, m = run_pipeline(pipe, seq, i)
        rows.append({**score(f, truth, m), "true_cx": f.true_cx, "ms": m.proc_ms})
    df = pd.DataFrame(rows)
    df.insert(0, "condition", condition + ("_detour" if seq.meta.get("detour") else ""))
    df.insert(0, "sequence_id", seq.dir.name)
    return df


def score_split(pipeline_yaml, split, conditions, root, workers, sequences=None):
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context
    man = pd.read_csv(Path(root) / "manifest.csv")
    man = man[man.split == split]
    if sequences:
        man = man[man.sequence_id.str.contains("|".join(sequences))]
    jobs = [(str(Path(root) / split / r.sequence_id), c, str(pipeline_yaml)) for c in conditions
            for r in man.itertuples() if c in r.conditions.split()]
    with ProcessPoolExecutor(workers, get_context("forkserver")) as pool:
        return pd.concat(pool.map(_score_job, jobs), ignore_index=True)


def _set(tree, key, value):
    """Dotted key into nested dicts and lists: "r.0", "min_area.red", "stop.area" (controller)."""
    *path, last = key.split(".")
    for p in path:
        tree = tree[int(p)] if isinstance(tree, list) else tree[p]
    if isinstance(tree, list):
        tree[int(last)] = value
    else:
        tree[last] = value


def tune(pipeline, settings, conditions, root, workers, out, sequences=None):
    """Every setting on dev_tune (every frame: filters need consecutive frames). Keys starting with
    "stop." go to the controller's stop rule, all others to pipeline.params."""
    import copy
    import json
    import tempfile
    import time
    base = yaml.safe_load(Path(pipeline).read_text())
    out, rows = Path(out), []
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for chosen in settings:
            cfg = copy.deepcopy(base)
            for k, v in chosen.items():
                _set(cfg["controller"]["params"] if k.startswith("stop.") else cfg["pipeline"]["params"], k, v)
            path = Path(tmp) / "p.yaml"
            path.write_text(yaml.safe_dump(cfg))
            t = time.time()
            df = score_split(path, "dev_tune", conditions, root, workers, sequences)
            s = summarise(df, cfg["controller"]["params"]["stop"]).assign(setting=json.dumps(chosen))
            rows.append(s)
            pd.concat(rows).round(4).to_csv(out, index=False)
            print(f"{json.dumps(chosen)} ({time.time() - t:.0f} s)")
            print(s.drop(columns="setting").round(3).to_string(index=False), flush=True)


def report(runs, conditions, root, split, out):
    """Evaluate's output folders (dev_val) -> one table: pipeline x condition, every Stage 7 measure."""
    tables = []
    for run in runs:
        run = Path(run)
        cfg = yaml.safe_load(next((run / "config").glob("*.yaml")).read_text())
        df = pd.read_csv(run / "frames.csv.gz")
        if conditions:
            df = df[df.condition.isin(conditions)]
        truth = [pd.read_csv(Path(root) / split / sid / "frames.csv", usecols=["frame", "true_cx"]).assign(sequence_id=sid)
                 for sid in df.sequence_id.unique()]
        df = df.merge(pd.concat(truth), on=["sequence_id", "frame"], how="left")
        s = summarise(df, cfg["controller"]["params"]["stop"])
        metrics = pd.read_csv(run / "metrics.csv")
        ms = metrics[metrics.cue == "both"][["condition", "ms_median", "ms_p95"]]
        tables.append(s.merge(ms, on="condition", how="left").assign(pipeline=run.name.removesuffix("_offline")))
    t = pd.concat(tables)
    t = t[["pipeline", *[c for c in t.columns if c != "pipeline"]]]
    t.round(4).to_csv(out, index=False)
    print(t.round(3).to_string(index=False))
    return t


def lag_report(frames, split, root, out):
    df = pd.read_csv(frames)
    truth = []
    for sid in df.sequence_id.unique():
        t = pd.read_csv(Path(root) / split / sid / "frames.csv", usecols=["frame", "true_cx"])
        truth.append(t.assign(sequence_id=sid))
    df = df.merge(pd.concat(truth), on=["sequence_id", "frame"], how="left")
    table = lag_and_jitter(df)
    table.round(3).to_csv(out, index=False)
    print(table.round(2).to_string(index=False))
    return table


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calibrate", help="fit k of a distance model on dev_tune (nominal light, correctly detected rims)")
    c.add_argument("--pipeline", required=True)
    c.add_argument("--split", default="dev_tune", choices=["dev_tune"], help="tuning data only (R2)")
    c.add_argument("--root", default="data/gt")
    c.add_argument("--low", type=float, default=0.10, help="smallest true distance used in the fit (m)")
    c.add_argument("--high", type=float, default=0.60, help="largest true distance used in the fit (m)")
    c.add_argument("--step", type=int, default=1, help="use every n-th frame")
    c.add_argument("--write", action="store_true", help="write the constant into the YAML")
    c.add_argument("--also", nargs="*", default=[], help="more YAMLs that get the same constant under the same key")
    t = sub.add_parser("stop-area", help="median area at the stop distance on dev_tune: the stop threshold for this pipeline")
    t.add_argument("--pipeline", required=True)
    t.add_argument("--split", default="dev_tune", choices=["dev_tune"], help="tuning data only (R2)")
    t.add_argument("--root", default="data/gt")
    t.add_argument("--target", type=float, default=0.1453, help="true distance at which the robot must be told to stop (m, D43)")
    t.add_argument("--band", type=float, default=0.003, help="frames within target +- band are used (m)")
    t.add_argument("--step", type=int, default=1)
    t.add_argument("--write", action="store_true")
    g = sub.add_parser("lag", help="lag and jitter of the centroid, from evaluate's frames.csv.gz")
    g.add_argument("--frames", required=True)
    g.add_argument("--split", required=True, choices=["dev_tune", "dev_val"])
    g.add_argument("--root", default="data/gt")
    g.add_argument("--out")
    u = sub.add_parser("tune", help="parameter settings on dev_tune with every Stage 7 measure")
    u.add_argument("--pipeline", required=True)
    u.add_argument("--settings", required=True, help='JSON list of dicts, e.g. \'[{"alpha": 0.5}, {"stop.area": 12000}]\'')
    u.add_argument("--conditions", nargs="+", default=["nominal"])
    u.add_argument("--root", default="data/gt")
    u.add_argument("--workers", type=int, default=8)
    u.add_argument("--out", required=True)
    u.add_argument("--sequences", nargs="*", help="only sequences whose name contains one of these, e.g. _r1")
    r = sub.add_parser("report", help="table of every Stage 7 measure from evaluate output folders")
    r.add_argument("--runs", nargs="+", required=True)
    r.add_argument("--conditions", nargs="*")
    r.add_argument("--split", default="dev_val", choices=["dev_tune", "dev_val"])
    r.add_argument("--root", default="data/gt")
    r.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "tune":
        import json
        tune(a.pipeline, json.loads(a.settings), a.conditions, a.root, a.workers, a.out, a.sequences)
    elif a.cmd == "report":
        report(a.runs, a.conditions, a.root, a.split, a.out)
    elif a.cmd == "calibrate":
        calibrate(a.pipeline, a.split, a.root, a.low, a.high, a.step, a.write, a.also)
    elif a.cmd == "stop-area":
        stop_area(a.pipeline, a.split, a.root, a.target, a.band, a.step, a.write)
    else:
        lag_report(a.frames, a.split, a.root, a.out or str(Path(a.frames).with_name("lag.csv")))


if __name__ == "__main__":
    main()
