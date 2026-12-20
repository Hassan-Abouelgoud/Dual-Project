"""Headroom table (plan: Stage 5, section 5.3): every metric of README section 4, pipeline against oracle.

    ros2 run coop_eval headroom --trials results/4_baseline_check results/5_baseline_* \\
        --oracle results/5_oracle_nominal --offline results/5_baseline_offline \\
        --oracle-offline results/5_oracle_offline --out results/5_headroom

Task and servoing metrics compare the same start poses and seeds (rule R6). Times are compared only over
the trials that both completed, so that failed trials do not make a pipeline look faster.
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TARGET = 0.14       # m, stop distance (D22)
BAND = 30           # px
KEY = ["pose_id", "seed"]


def load(folders):
    """Trials and frames of several result folders. Folders without trials (offline scores) are skipped."""
    folders = [Path(f) for f in folders if (Path(f) / "trials.csv").exists()]
    return (pd.concat([pd.read_csv(f / "trials.csv") for f in folders], ignore_index=True),
            pd.concat([pd.read_csv(f / "frames.csv") for f in folders], ignore_index=True))


def servoing(x):
    """One robot's Phase 2. Uses the error the controller saw; frames without detection count as outside."""
    e, t = x.error_px.to_numpy(float), x.stamp.to_numpy(float)
    outside = np.flatnonzero(~(np.abs(e) <= BAND))
    k = outside[-1] + 1 if len(outside) else 0
    out = {"settled": int(k < len(e)), "settling_time": np.nan, "overshoot": np.nan, "steady_error": np.nan, "jitter": np.nan}
    seen = np.flatnonzero(np.isfinite(e))
    if len(seen):
        first = np.sign(e[seen[0]])
        out["overshoot"] = max(0.0, float(np.nanmax(-first * e)))
    if k < len(e):
        out.update(settling_time=t[k] - t[0], steady_error=float(np.mean(np.abs(e[k:]))),
                   jitter=float(np.std(np.diff(e[k:]))) if len(e) - k > 2 else np.nan)
    return pd.Series(out)


def per_trial(trials, frames):
    f2 = frames[frames.phase.astype(str) == "2"]
    rows = [{"trial_id": t, "robot": r, **servoing(x)} for (t, r), x in f2.groupby(["trial_id", "robot"], sort=False)]
    s = pd.DataFrame(rows).groupby("trial_id").mean(numeric_only=True) if rows else pd.DataFrame()
    d = trials.merge(s, left_on="trial_id", right_index=True, how="left")
    for p in ("1", "2"):
        d[f"phase{p}"] = d[[f"t_phase{p}_r1", f"t_phase{p}_r2"]].apply(pd.to_numeric, errors="coerce").mean(axis=1)
    stop = d[["stop_distance_r1", "stop_distance_r2"]].apply(pd.to_numeric, errors="coerce")
    d["stop_error"] = 100 * (stop - TARGET).abs().mean(axis=1)
    return d


TASK = [("Phase 1 time (s)", "phase1"), ("Phase 2 time (s)", "phase2"), ("Grip latency (s)", "grip_latency"),
        ("Total task time (s)", "total_time"), ("Stop distance error (cm)", "stop_error"),
        ("Settling time (s)", "settling_time"), ("Overshoot (px)", "overshoot"),
        ("Steady-state error (px)", "steady_error"), ("Jitter (px)", "jitter")]
OFFLINE = [("Detection rate", "detection_rate"), ("False positive rate", "false_positive_rate"),
           ("Centroid error, median (px)", "centroid_error_median"), ("Centroid error, p95 (px)", "centroid_error_p95"),
           ("Mask IoU", "iou_mean"), ("Distance estimate error, median (cm)", "distance_error_cm_median"),
           ("Vision time, median (ms)", "ms_median"), ("Vision time, p95 (ms)", "ms_p95")]


def table(base, oracle, off, oracle_off):
    rows = []

    def add(group, metric, cond, b, o, n=""):
        rows.append({"group": group, "metric": metric, "condition": cond, "baseline": b, "oracle": o,
                     "headroom": b - o, "n": n})
    b_off, o_off = (x[x.cue == "both"].set_index("condition") for x in (off, oracle_off))
    for c in b_off.index.drop("ALL"):
        for name, col in OFFLINE:
            add("perception" if not col.startswith("ms") else "cost", name, c, b_off.loc[c, col], o_off.loc[c, col],
                int(b_off.loc[c, "frames"]))
        add("cost", "Achievable rate at p95 (frames/s)", c, 1000 / b_off.loc[c, "ms_p95"], 1000 / o_off.loc[c, "ms_p95"])
    for c, b in base.groupby("condition", sort=False):
        o = oracle.merge(b[KEY], on=KEY)
        if len(o) != len(b):
            raise SystemExit(f"{c}: the oracle has no trial for some of the baseline's start poses and seeds")
        add("task", "Success rate", c, b.success.mean(), o.success.mean(), len(b))
        both = b[b.success == 1].merge(o[o.success == 1], on=KEY, suffixes=("_b", "_o"))
        for name, col in TASK:
            x, y = both[f"{col}_b"], both[f"{col}_o"]
            add("task", name, c, x.mean(), y.mean(), len(both))
        x, y = both.total_time_b, both.total_time_o
        add("task", "Total task time, SD (s)", c, x.std(), y.std(), len(both))
        add("task", "Total task time, CV", c, x.std() / x.mean(), y.std() / y.mean(), len(both))
    return pd.DataFrame(rows)


def figure(t, path):
    """Detection, false positives and success per condition: baseline as dots, oracle as a line."""
    offline = [c for c in t[t.group == "perception"].condition.unique() if c != "nominal_detour"]
    fig, axes = plt.subplots(1, 3, figsize=(11, 6.2), sharey=True)
    for ax, (metric, best) in zip(axes, (("Detection rate", 1), ("False positive rate", 0), ("Success rate", 1))):
        d = t[t.metric == metric].set_index("condition").baseline.reindex(offline)
        ax.hlines(range(len(offline)), d.fillna(best), best, color="#c9ced6", lw=2, zorder=1)
        ax.scatter(d, range(len(offline)), s=42, color="#2a6fbb", zorder=3, label="baseline")
        ax.axvline(best, color="#3d4451", lw=1.5, zorder=2, label="oracle")
        ax.set(title=metric, xlim=(-0.05, 1.05), xticks=(0, 0.5, 1), xticklabels=("0 %", "50 %", "100 %"))
        ax.grid(axis="x", color="#e6e8ec", lw=0.8)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0)
        if metric == "Success rate":
            for i, c in enumerate(offline):
                if np.isnan(d[c]):
                    ax.text(0.5, i, "not run", ha="center", va="center", fontsize=8, color="#8a919c")
    axes[0].set_yticks(range(len(offline)), offline)
    axes[0].invert_yaxis()
    h, names = axes[0].get_legend_handles_labels()
    fig.legend(h, names, loc="lower center", ncol=2, frameon=False)
    fig.suptitle("Headroom: baseline against perfect vision, development data")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=150)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials", nargs="+", required=True)
    ap.add_argument("--oracle", nargs="+", required=True)
    ap.add_argument("--offline", required=True)
    ap.add_argument("--oracle-offline", required=True)
    ap.add_argument("--out", required=True, help="without extension: writes .csv and .png")
    a = ap.parse_args()
    base, oracle = per_trial(*load(a.trials)), per_trial(*load(a.oracle))
    if (base.pose_set != "dev").any() or (oracle.pose_set != "dev").any():
        raise SystemExit("only development poses here (rule R2)")
    t = table(base, oracle, *(pd.read_csv(Path(p) / "metrics.csv") for p in (a.offline, a.oracle_offline)))
    t.round(4).to_csv(f"{a.out}.csv", index=False)
    figure(t, f"{a.out}.png")
    pd.set_option("display.width", 200)
    print(t[t.group == "task"].pivot_table(index="metric", columns="condition", values=["baseline", "oracle"], sort=False)
          .round(3).to_string())
    print(base[base.success == 0].groupby(["condition", "failure_reason"]).size().to_string())


if __name__ == "__main__":
    main()
