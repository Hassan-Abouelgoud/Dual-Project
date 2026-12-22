"""Stage 7 analysis tools. Run from the repository's root folder.

    python3 -m coop_vision.s7_tools calibrate --pipeline configs/pipelines/s7_area_model.yaml --write
    python3 -m coop_vision.s7_tools stop-area --pipeline configs/pipelines/s7_subpixel.yaml --write
    python3 -m coop_vision.s7_tools lag --frames results/7_kalman_offline/frames.csv.gz --split dev_val
"""
import argparse
import re
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HIT = 20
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
        for i in range(0, len(seq), step):
            f, img, _ = seq.read(i)
            if f.cue != "red" or not f.visible or not low <= f.distance <= high:
                continue
            m = pipe.process(img, "red", float(f.stamp))
            if m.detected and np.hypot(m.cx - f.true_cx, m.cy - f.true_cy) <= HIT:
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
    true centroid moves by at least `min_motion` px per frame. Jitter: standard deviation of the frame-to-frame
    change of the centroid error on consecutive correctly detected frames.
    """
    rows = []
    for cond, part in df.groupby("condition", sort=False):
        total, count, steps = np.zeros(max_lag + 1), np.zeros(max_lag + 1), []
        for _, g in part.groupby(["sequence_id", "cue"]):
            n = int(g.frame.max()) + 1
            est, tru = np.full(n, np.nan), np.full(n, np.nan)
            ok = (g.hit == 1).to_numpy()
            est[g.frame.to_numpy()[ok]] = g.cx.to_numpy()[ok]
            vis = (g.visible == 1).to_numpy()
            tru[g.frame.to_numpy()[vis]] = g.true_cx.to_numpy()[vis]
            motion = np.abs(np.diff(tru, prepend=np.nan)) >= min_motion
            for lag in range(max_lag + 1):
                a, b = est[lag:], tru[:n - lag]
                sel = np.isfinite(a) & np.isfinite(b) & motion[lag:]
                total[lag] += np.abs(a[sel] - b[sel]).sum()
                count[lag] += sel.sum()
            err = est - tru
            both = np.isfinite(err[1:]) & np.isfinite(err[:-1])
            steps.extend((err[1:] - err[:-1])[both])
        mean = np.where(count > 0, total / np.maximum(count, 1), np.nan)
        best = int(np.nanargmin(mean)) if np.isfinite(mean).any() else -1
        rows.append({"condition": cond, "moving_frames": int(count[0]),
                     "lag_frames": best, "lag_ms": best * FRAME_MS if best >= 0 else np.nan,
                     "error_at_lag0_px": mean[0], "error_at_best_lag_px": mean[best] if best >= 0 else np.nan,
                     "jitter_px": float(np.std(steps)) if steps else np.nan, "jitter_frames": len(steps)})
    return pd.DataFrame(rows)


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
    c.add_argument("--split", default="dev_tune", choices=["dev_tune", "dev_val"])
    c.add_argument("--root", default="data/gt")
    c.add_argument("--low", type=float, default=0.10, help="smallest true distance used in the fit (m)")
    c.add_argument("--high", type=float, default=0.60, help="largest true distance used in the fit (m)")
    c.add_argument("--step", type=int, default=1, help="use every n-th frame")
    c.add_argument("--write", action="store_true", help="write the constant into the YAML")
    c.add_argument("--also", nargs="*", default=[], help="more YAMLs that get the same constant under the same key")
    t = sub.add_parser("stop-area", help="median area at the stop distance on dev_tune: the stop threshold for this pipeline")
    t.add_argument("--pipeline", required=True)
    t.add_argument("--split", default="dev_tune", choices=["dev_tune", "dev_val"])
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
    a = ap.parse_args()
    if a.cmd == "calibrate":
        calibrate(a.pipeline, a.split, a.root, a.low, a.high, a.step, a.write, a.also)
    elif a.cmd == "stop-area":
        stop_area(a.pipeline, a.split, a.root, a.target, a.band, a.step, a.write)
    else:
        lag_report(a.frames, a.split, a.root, a.out or str(Path(a.frames).with_name("lag.csv")))


if __name__ == "__main__":
    main()
