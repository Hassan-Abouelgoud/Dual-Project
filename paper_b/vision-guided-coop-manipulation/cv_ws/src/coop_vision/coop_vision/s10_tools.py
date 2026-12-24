"""Stage 10 tools: the in-loop ablation table and figure (plan 10.3) from the runner's trials.csv files.

    python3 -m coop_vision.s10_tools ablation --runs baseline=results/5_baseline_degraded improved=results/10_improved_in_loop ...
        --seed 0 --out results/10_ablation/in_loop.csv

Several folders may share one version name (e.g. the baseline's runs per condition); rows are matched by condition.
"""
import argparse
from pathlib import Path

import pandas as pd

GRASP_WINDOW = (0.135, 0.145)      # m, D42
ORDER = ["baseline", "improved", "no_pre", "no_seg", "no_est", "oracle"]


def load(runs, seed=None, conditions=None, poses=None):
    frames = []
    for spec in runs:
        name, folder = spec.split("=", 1)
        t = pd.read_csv(Path(folder) / "trials.csv")
        t = t[t.pose_set == "dev"]
        if seed is not None:
            t = t[t.seed == seed]
        if conditions:
            t = t[t.condition.isin(conditions)]
        if poses:
            t = t[t.pose_id.isin(poses)]
        frames.append(t.assign(version=name))
    return pd.concat(frames, ignore_index=True).drop_duplicates(["version", "condition", "pose_id", "seed"], keep="last")


def table(trials):
    rows = []
    for (version, condition), t in trials.groupby(["version", "condition"]):
        stops = pd.concat([t.stop_distance_r1, t.stop_distance_r2]).dropna()
        ok = t[t.success.astype(bool)]
        rows.append({
            "version": version, "condition": condition, "trials": len(t),
            "success": int(t.success.astype(bool).sum()),
            "time_s_mean": ok.total_time.mean(),
            "grip_latency_s_mean": ok.grip_latency.mean(),
            "stops": len(stops),
            "stops_in_window": int(stops.between(*GRASP_WINDOW).sum()),
            "stop_m_min": stops.min(), "stop_m_max": stops.max(),
            "failures": "; ".join(f"{p}:{r}" for p, r in zip(t.pose_id[~t.success.astype(bool)],
                                                           t.failure_reason[~t.success.astype(bool)])),
        })
    out = pd.DataFrame(rows)
    out["order"] = out.version.map({v: i for i, v in enumerate(ORDER)}).fillna(len(ORDER))
    return out.sort_values(["condition", "order"]).drop(columns="order")


def common_time(trials, a, b):
    """Mean total time of a and b on the (condition, pose) pairs that both finished."""
    ok = trials[trials.success.astype(bool)]
    x = ok[ok.version == a].set_index(["condition", "pose_id"]).total_time
    y = ok[ok.version == b].set_index(["condition", "pose_id"]).total_time
    both = x.index.intersection(y.index)
    return pd.DataFrame({a: x[both], b: y[both]}).groupby(level=0).agg(["mean", "count"])


def figure(tab, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    conds = list(dict.fromkeys(tab.condition))
    versions = [v for v in ORDER if v in set(tab.version)] + sorted(set(tab.version) - set(ORDER))
    fig, ax = plt.subplots(figsize=(1.6 * len(conds) + 2, 3.6))
    w = 0.8 / len(versions)
    for i, v in enumerate(versions):
        t = tab[tab.version == v].set_index("condition")
        xs = [c for c in conds if c in t.index]
        ax.bar([conds.index(c) + i * w for c in xs], [t.success[c] / t.trials[c] for c in xs], w, label=v)
    ax.set_xticks([k + 0.4 - w / 2 for k in range(len(conds))], conds)
    ax.set_ylabel("success rate (seed 0, dev poses)")
    ax.set_ylim(0, 1.05)
    ax.legend(ncol=3, fontsize=8, loc="lower left")
    fig.tight_layout()
    fig.savefig(out, dpi=120)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ablation")
    a.add_argument("--runs", nargs="+", required=True, help="version=folder (folder with trials.csv)")
    a.add_argument("--seed", type=int, default=0)
    a.add_argument("--conditions", nargs="*")
    a.add_argument("--out", required=True)
    a.add_argument("--figure")
    args = ap.parse_args()
    trials = load(args.runs, args.seed, args.conditions)
    if (trials.pose_set != "dev").any():
        raise SystemExit("only dev poses (R2)")
    tab = table(trials)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    tab.round(4).to_csv(args.out, index=False)
    print(tab.round(3).to_string(index=False))
    if args.figure:
        figure(tab, args.figure)


if __name__ == "__main__":
    main()
