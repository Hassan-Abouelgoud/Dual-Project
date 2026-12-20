"""Scores a vision pipeline on the recorded dataset. Metrics: plan README section 4.

    ros2 run coop_eval evaluate --pipeline configs/pipelines/baseline.yaml \\
        --split dev_val --conditions all --out results/3_eval_<name>

Writes metrics.csv, frames.csv.gz (one row per frame), area_vs_distance.png and worst_frames/.
--split test is refused without --final (Stage 11 only, rule R2).
"""
import argparse
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import cv2
import matplotlib
import numpy as np
import pandas as pd

from coop_eval.dataset import VISIBLE, Sequence
from coop_task.conditions import load_conditions
from coop_task.logger import git, versions
from coop_vision.loader import load_pipeline

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HIT = 20            # px: detected centroid this close to the true one = correctly detected
TIMED = 120         # frames per condition for the speed measurement
WORST = 20


def run_pipeline(pipe, seq, i):
    """-> (frame row, image, true mask, Measurement with proc_ms)"""
    f, img, truth = seq.read(i)
    if pipe.needs_truth:
        pipe.truth = lambda cue, stamp: (truth, f.distance)
    t = time.perf_counter()
    m = pipe.process(img, f.cue, float(f.stamp))
    m.proc_ms = 1000 * (time.perf_counter() - t)
    return f, img, truth, m


def score(f, truth, m):
    """One frame -> dict. Positions and IoU only where the cue is visible."""
    err = float(np.hypot(m.cx - f.true_cx, m.cy - f.true_cy)) if m.detected and f.visible else np.nan
    iou = np.nan
    if f.visible:
        iou = 0.0
        if m.detected:
            got = m.mask > 0 if m.mask is not None else None
            iou = np.nan if got is None else float((got & truth).sum() / max((got | truth).sum(), 1))
    return {"frame": int(f.frame), "cue": f.cue, "visible": int(f.visible), "true_area": int(f.true_area),
            "true_distance": f.distance, "detected": int(m.detected), "cx": m.cx, "cy": m.cy, "area": m.area,
            "distance": m.distance, "centroid_error": err, "hit": int(f.visible and m.detected and err <= HIT),
            "centroid_error_projected": float(np.hypot(m.cx - f.proj_cx, m.cy - f.proj_cy))
            if m.detected and f.visible else np.nan, "iou": iou}


def score_sequence(job):
    folder, condition, pipeline, conds = job
    cv2.setNumThreads(1)
    seq = Sequence(folder, condition, conds)
    pipe = load_pipeline(pipeline, seq.side)[1]
    pipe.reset()
    rows = []
    for i in range(len(seq)):
        f, _, truth, m = run_pipeline(pipe, seq, i)
        rows.append(score(f, truth, m))
    df = pd.DataFrame(rows)
    # off-path drives exist in nominal light only: own row, so that all conditions have the same drives
    df.insert(0, "condition", condition + ("_detour" if seq.meta.get("detour") else ""))
    df.insert(0, "sequence_id", seq.dir.name)
    return df


def summarise(df):
    """Frames -> one row of metrics. Cues of 1 to 49 pixels count neither as visible nor as absent."""
    vis, absent = df[df.visible == 1], df[df.true_area == 0]
    hit = vis[vis.hit == 1]
    dist = (hit.distance - hit.true_distance).abs() * 100

    def q(x, p):
        return float(np.nanpercentile(x, p)) if x.notna().any() else np.nan
    return {"frames": len(df), "visible": len(vis), "absent": len(absent), "too_small": len(df) - len(vis) - len(absent),
            "detection_rate": vis.hit.mean() if len(vis) else np.nan,
            "false_positive_rate": absent.detected.mean() if len(absent) else np.nan,
            "missed_rate": 1 - vis.detected.mean() if len(vis) else np.nan,
            "centroid_error_median": q(hit.centroid_error, 50), "centroid_error_p95": q(hit.centroid_error, 95),
            "centroid_error_all_p95": q(vis.centroid_error, 95),
            "projected_error_median": q(hit.centroid_error_projected, 50),
            "iou_mean": vis.iou.mean(), "distance_error_cm_median": q(dist, 50), "distance_error_cm_p95": q(dist, 95)}


def table(df):
    rows = []
    for name, part in (*df.groupby("condition", sort=False), ("ALL", df)):
        for cue in ("both", "blue", "red"):
            rows.append({"condition": name, "cue": cue, **summarise(part if cue == "both" else part[part.cue == cue])})
    return pd.DataFrame(rows)


def timing(folder, condition, pipeline, conds):
    """Wall-clock ms per frame, alone on the computer, with the same threads as in a trial."""
    seq = Sequence(folder, condition, conds)
    pipe = load_pipeline(pipeline, seq.side)[1]
    pipe.reset()
    n = len(seq)
    return [run_pipeline(pipe, seq, i)[3].proc_ms for i in range(max(0, (n - TIMED) // 2), min(n, (n + TIMED) // 2))][5:]


def worst_frames(df, folders, pipeline, conds, out):
    """The 20 worst frames per metric, drawn: green = truth, yellow = detected."""
    vis = df[df.visible == 1]
    picks = {"centroid": vis[vis.centroid_error.notna()].nlargest(WORST, "centroid_error"),
             "iou": vis[vis.detected == 1].nsmallest(WORST, "iou"),
             "missed": vis[vis.detected == 0].nlargest(WORST, "true_area"),
             "false_positive": df[(df.true_area == 0) & (df.detected == 1)].nlargest(WORST, "area")}
    d = df.assign(distance_error=(df.distance - df.true_distance).abs())
    picks["distance"] = d[(d.visible == 1) & d.distance_error.notna()].nlargest(WORST, "distance_error")
    for metric, rows in picks.items():
        if not len(rows):
            continue
        (out / metric).mkdir(parents=True, exist_ok=True)
        for rank, r in enumerate(rows.itertuples(), 1):
            seq = Sequence(folders[r.sequence_id], r.condition.removesuffix("_detour"), conds)
            pipe = load_pipeline(pipeline, seq.side)[1]
            pipe.reset()
            i = int(np.flatnonzero(seq.frames.frame == r.frame)[0])
            for j in range(max(0, i - 15), i + 1):   # give pipelines with a memory some frames first
                f, img, truth, m = run_pipeline(pipe, seq, j)
            img = img.copy()
            for mask, colour in ((truth, (0, 255, 0)), (m.mask, (0, 255, 255))):
                if mask is not None:
                    cs, _ = cv2.findContours((mask > 0).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
                    cv2.drawContours(img, cs, -1, colour, 2)
            for x, y, colour in ((f.true_cx, f.true_cy, (0, 255, 0)), (m.cx, m.cy, (0, 255, 255))):
                if np.isfinite(x):
                    cv2.drawMarker(img, (int(x), int(y)), colour, cv2.MARKER_CROSS, 40, 3)
            cv2.putText(img, f"{r.sequence_id} {r.condition} frame {r.frame} {f.cue} d={f.distance:.2f} m",
                        (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            cv2.imwrite(str(out / metric / f"{rank:02d}_{r.condition}_{r.sequence_id}_{r.frame}.jpg"),
                        cv2.resize(img, (960, 540)), [cv2.IMWRITE_JPEG_QUALITY, 80])


def plot_area(df, path, title):
    """Detected area over true distance: the basis of the stop threshold (Stage 4)."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, cue, colour in zip(axes, ("blue", "red"), ("tab:blue", "tab:red")):
        d = df[(df.cue == cue) & (df.hit == 1)]
        d = d.sample(min(len(d), 6000), random_state=0)
        ax.scatter(100 * d.true_distance, d.area, s=3, color=colour, alpha=0.3, linewidths=0)
        ax.set(xlabel="true distance camera to rim (cm)", ylabel="detected area (px²)", yscale="log",
               title=f"{cue} cue")
        ax.grid(alpha=0.3)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def evaluate(pipeline, split, conditions, out, root="data/gt", repo=Path("."), workers=8, sequences=None):
    conds = load_conditions(repo / "configs/conditions.yaml")
    names = list(conds) if conditions == ["all"] else conditions
    man = pd.read_csv(Path(root) / "manifest.csv")
    man = man[man.split == split]
    if sequences:
        man = man[man.sequence_id.str.contains("|".join(sequences))]
    folders = {r.sequence_id: str(Path(root) / r.split / r.sequence_id) for r in man.itertuples()}
    todo = [(folders[r.sequence_id], c, str(pipeline), conds) for c in names for r in man.itertuples()
            if c in r.conditions.split()]
    if missing := [c for c in names if not any(j[1] == c for j in todo)]:
        raise SystemExit(f"no {split} sequences for: {missing}")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(workers, get_context("forkserver")) as pool:
        df = pd.concat(pool.map(score_sequence, todo), ignore_index=True)
    metrics = table(df)
    ms = {c: timing(next(j[0] for j in todo if j[1] == c), c, pipeline, conds) for c in names}
    ms["ALL"] = [x for v in list(ms.values()) for x in v]
    for col, p in (("ms_median", 50), ("ms_p95", 95)):
        metrics[col] = [np.percentile(ms[c.removesuffix("_detour")], p) for c in metrics.condition]
    metrics.round(4).to_csv(out / "metrics.csv", index=False)
    df.round(4).to_csv(out / "frames.csv.gz", index=False)
    plot_area(df, out / "area_vs_distance.png", f"{Path(pipeline).stem}, {split}")
    shutil.rmtree(out / "worst_frames", ignore_errors=True)
    worst_frames(df, folders, pipeline, conds, out / "worst_frames")
    return metrics, df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pipeline", required=True)
    ap.add_argument("--split", choices=["dev_tune", "dev_val", "test"], required=True)
    ap.add_argument("--conditions", nargs="+", default=["all"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default="data/gt")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--sequences", nargs="*", help="only sequences whose name contains one of these")
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args()
    if a.split == "test" and not a.final:
        raise SystemExit("The test split is for Stage 11 only (rule R2). Use --final there.")
    repo = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()) or sys.exit("run this inside the repository"))
    t = time.monotonic()
    metrics, df = evaluate(a.pipeline, a.split, a.conditions, a.out, a.root, repo, a.workers, a.sequences)
    out = Path(a.out)
    (out / "config").mkdir(exist_ok=True)
    shutil.copy(a.pipeline, out / "config")
    env, vision = versions(repo)
    (out / "config" / "command.txt").write_text(" ".join(sys.argv[1:]) + f"\nenvironment {env}, vision {vision}\n")
    show = metrics[metrics.cue == "both"].set_index("condition")[
        ["frames", "detection_rate", "false_positive_rate", "centroid_error_median", "centroid_error_p95",
         "iou_mean", "distance_error_cm_median", "ms_median", "ms_p95"]]
    print(show.round(3).to_string())
    print(f"{len(df)} frames in {time.monotonic() - t:.0f} s")


if __name__ == "__main__":
    main()
