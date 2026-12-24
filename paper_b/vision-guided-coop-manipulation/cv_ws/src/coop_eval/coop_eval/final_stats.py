"""Stage 11.3 statistics: paired comparisons of two pipelines (plan stage_11_final_evaluation.md).

    python3 -m coop_eval.final_stats trials --runs results/11_final/E2_* ... --a baseline --b improved --out <csv>
    python3 -m coop_eval.final_stats trend  --runs ... --poses configs/start_poses.yaml --out <csv>
    python3 -m coop_eval.final_stats perception --a <evaluate folder> --b <evaluate folder> --out <csv>

Pairs are matched by (condition, pose_id, seed) for trials and by sequence for frames (R3, never by frame).
Times: Wilcoxon signed-rank on the paired differences of trials both pipelines finished, median difference (b - a)
with a 95 % bootstrap interval. Success: exact McNemar test (binomial on the discordant pairs).
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import stats

TIMES = ["total_time", "grip_latency", "t_phase1_r1", "t_phase1_r2", "t_phase2_r1", "t_phase2_r2"]
KEY = ["condition", "pose_id", "seed"]


def bootstrap_ci(x, stat=np.median, n=10000, seed=0):
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    s = stat(x[rng.integers(0, len(x), (n, len(x)))], axis=1)
    return float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))


def mcnemar(a_ok, b_ok):
    """-> (only a succeeded, only b succeeded, exact two-sided p)."""
    a_ok, b_ok = np.asarray(a_ok, bool), np.asarray(b_ok, bool)
    n01, n10 = int((~a_ok & b_ok).sum()), int((a_ok & ~b_ok).sum())
    p = 1.0 if n01 + n10 == 0 else stats.binomtest(n01, n01 + n10, 0.5).pvalue
    return n10, n01, float(p)


def load_trials(runs):
    t = pd.concat([pd.read_csv(Path(r) / "trials.csv") for r in runs], ignore_index=True)
    return t.drop_duplicates(["pipeline", *KEY], keep="last")


def paired(trials, a, b):
    x = trials[trials.pipeline == a].set_index(KEY)
    y = trials[trials.pipeline == b].set_index(KEY)
    both = x.index.intersection(y.index)
    return x.loc[both], y.loc[both]


def compare_trials(trials, a, b, group="condition"):
    rows = []
    x_all, y_all = paired(trials, a, b)
    groups = [("ALL", slice(None))] + [(g, g) for g in sorted(x_all.index.get_level_values(group).unique())]
    for name, sel in groups:
        x = x_all if name == "ALL" else x_all.xs(sel, level=group, drop_level=False)
        y = y_all.loc[x.index]
        ok_a, ok_b = x.success.astype(bool).values, y.success.astype(bool).values
        only_a, only_b, p_s = mcnemar(ok_a, ok_b)
        row = {group: name, "pairs": len(x), f"success_{a}": int(ok_a.sum()), f"success_{b}": int(ok_b.sum()),
               f"only_{a}": only_a, f"only_{b}": only_b, "mcnemar_p": p_s}
        both = ok_a & ok_b
        for m in TIMES:
            d = (y[m].values - x[m].values)[both]
            d = d[np.isfinite(d)]
            row[f"{m}_{a}_median"] = float(np.median(x[m].values[both])) if both.any() else np.nan
            row[f"{m}_{b}_median"] = float(np.median(y[m].values[both])) if both.any() else np.nan
            row[f"{m}_diff_median"] = float(np.median(d)) if len(d) else np.nan
            row[f"{m}_diff_ci_low"], row[f"{m}_diff_ci_high"] = bootstrap_ci(d)
            row[f"{m}_wilcoxon_p"] = (float(stats.wilcoxon(d).pvalue) if len(d) >= 2 and np.any(d != 0) else np.nan)
        rows.append(row)
    return pd.DataFrame(rows)


def trend(trials, poses_file, pose_set="test"):
    """Grip latency against |d_r1 - d_r2| per pipeline (paper Figure 8): least-squares slope with bootstrap CI."""
    poses = yaml.safe_load(Path(poses_file).read_text())[pose_set]
    asym = {p: abs(v["r1"]["d"] - v["r2"]["d"]) for p, v in poses.items() if "d" in v.get("r1", {})}
    t = trials[trials.success.astype(bool) & trials.pose_id.isin(asym)].copy()
    t["asymmetry"] = t.pose_id.map(asym)
    rows = []
    for name, g in t.groupby("pipeline"):
        x, y = g.asymmetry.values, g.grip_latency.values
        if len(set(x)) < 2:
            continue
        fit = stats.linregress(x, y)
        rng = np.random.default_rng(0)
        slopes = []
        for _ in range(5000):
            i = rng.integers(0, len(x), len(x))
            if len(set(x[i])) > 1:
                slopes.append(stats.linregress(x[i], y[i]).slope)
        rows.append({"pipeline": name, "trials": len(g), "slope_s_per_m": fit.slope, "intercept_s": fit.intercept,
                     "r": fit.rvalue, "slope_ci_low": np.percentile(slopes, 2.5), "slope_ci_high": np.percentile(slopes, 97.5)})
    return pd.DataFrame(rows), t[["pipeline", "pose_id", "seed", "asymmetry", "grip_latency"]]


def per_sequence(frames):
    f = frames
    rows = []
    for (sid, cond), g in f.groupby(["sequence_id", "condition"]):
        # the definitions of coop_eval.evaluate.summarise: a detection is a hit within 20 px, a false positive
        # is a detection while the cue is truly absent (0 px); cues of 1 to 49 px count as neither
        vis, absent = g[g.visible == 1], g[g.true_area == 0]
        hit = vis[vis.hit == 1]
        rows.append({"sequence_id": sid, "condition": cond,
                     "detection_rate": vis.hit.mean() if len(vis) else np.nan,
                     "false_positive_rate": absent.detected.mean() if len(absent) else np.nan,
                     "centroid_error_median": hit.centroid_error.median() if len(hit) else np.nan,
                     "iou_mean": vis.iou.mean() if len(vis) else np.nan})
    return pd.DataFrame(rows)


def compare_perception(a_dir, b_dir, a="a", b="b"):
    sa = per_sequence(pd.read_csv(Path(a_dir) / "frames.csv.gz")).set_index(["sequence_id", "condition"])
    sb = per_sequence(pd.read_csv(Path(b_dir) / "frames.csv.gz")).set_index(["sequence_id", "condition"])
    both = sa.index.intersection(sb.index)
    sa, sb = sa.loc[both], sb.loc[both]
    rows = []
    for cond in sorted(both.get_level_values("condition").unique()):
        x, y = sa.xs(cond, level="condition"), sb.xs(cond, level="condition")
        row = {"condition": cond, "sequences": len(x)}
        for m in sa.columns:
            d = (y[m] - x[m]).dropna().values
            row[f"{m}_{a}"], row[f"{m}_{b}"] = x[m].mean(), y[m].mean()
            row[f"{m}_diff_mean"] = float(d.mean()) if len(d) else np.nan
            row[f"{m}_diff_ci_low"], row[f"{m}_diff_ci_high"] = bootstrap_ci(d, np.mean)
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("trials")
    t.add_argument("--runs", nargs="+", required=True)
    t.add_argument("--a", required=True)
    t.add_argument("--b", required=True)
    t.add_argument("--group", default="condition")
    t.add_argument("--out", required=True)
    r = sub.add_parser("trend")
    r.add_argument("--runs", nargs="+", required=True)
    r.add_argument("--poses", default="configs/start_poses.yaml")
    r.add_argument("--out", required=True)
    p = sub.add_parser("perception")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--names", nargs=2, default=["a", "b"])
    p.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.cmd == "trials":
        res = compare_trials(load_trials(args.runs), args.a, args.b, args.group)
    elif args.cmd == "trend":
        res, points = trend(load_trials(args.runs), args.poses)
        points.to_csv(Path(args.out).with_name(Path(args.out).stem + "_points.csv"), index=False)
    else:
        res = compare_perception(args.a, args.b, *args.names)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    res.round(4).to_csv(args.out, index=False)
    print(res.round(3).T.to_string() if args.cmd == "trials" else res.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
