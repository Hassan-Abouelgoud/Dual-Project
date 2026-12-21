"""Stage 8 analysis tools. Run from the repository's root folder.

    python3 -m coop_vision.s8_tools report --runs results/8_ref results/8_speed_sched --asym-threshold 0.2 --out results/8_report.csv
    python3 -m coop_vision.s8_tools caps --runs results/8_ref results/8_speed_sched
    python3 -m coop_vision.s8_tools plot --runs results/8_ref results/8_speed_sched --pose D7 --seed 0 --out results/8_fig2_D7.png
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROBOTS = ("r1", "r2")
DEFAULT_TARGET = 0.1453


def load_run(path):
    path = Path(path)
    frames = path / "frames.csv"
    frames = frames if frames.exists() else path / "frames.csv.gz"
    f = pd.read_csv(frames)
    f["phase"] = f["phase"].astype(str)
    return pd.read_csv(path / "trials.csv"), f


def load_runs(paths):
    pairs = [load_run(p) for p in paths]
    return pd.concat([t for t, _ in pairs], ignore_index=True), pd.concat([f for _, f in pairs], ignore_index=True)


def pose_asymmetry(poses_path):
    dev = yaml.safe_load(Path(poses_path).read_text())["dev"]
    return {k: abs(v["r1"]["d"] - v["r2"]["d"]) for k, v in dev.items()}


def error_metrics(t, e, tol, tail):
    """Settling time, overshoot, steady-state error and jitter of the centering error e (px) at times t (s)."""
    t, e = np.asarray(t, float), np.asarray(e, float)
    ok = np.isfinite(e)
    t, e = t[ok], e[ok]
    if len(e) == 0:
        return dict(settling_s=np.nan, overshoot_px=np.nan, steady_px=np.nan, jitter_px=np.nan)
    inside = np.abs(e) <= tol
    outside = np.flatnonzero(~inside)
    if inside[-1]:
        settle = t[outside[-1] + 1] - t[0] if len(outside) else 0.0
    else:
        settle = np.nan
    first = np.flatnonzero(inside)
    overshoot = float(np.max(np.abs(e[first[0]:]))) - tol if len(first) else np.nan
    return dict(settling_s=float(settle), overshoot_px=max(overshoot, 0.0) if len(first) else np.nan,
                steady_px=float(np.mean(np.abs(e[-tail:]))),
                jitter_px=float(np.std(np.diff(e))) if len(e) > 1 else 0.0)


def per_robot(trials, frames, tol, tail, target):
    rows = []
    phase2 = frames[frames.phase == "2"]
    for (trial, robot), g in phase2.groupby(["trial_id", "robot"]):
        g = g.sort_values("stamp")
        det = g[g.detected.astype(bool)]
        m = error_metrics(det.stamp.values - g.stamp.values[0], det.error_px.values, tol, tail)
        m.update(trial_id=trial, robot=robot, wz_jitter=float(np.std(np.diff(g.cmd_wz.values))) if len(g) > 1 else 0.0)
        rows.append(m)
    out = pd.DataFrame(rows)
    long = []
    for r in ROBOTS:
        sub = trials[["trial_id", f"t_phase1_{r}", f"t_phase2_{r}", f"stop_distance_{r}"]].copy()
        sub.columns = ["trial_id", "phase1_s", "phase2_s", "stop_distance"]
        sub["robot"] = r
        long.append(sub)
    long = pd.concat(long)
    for c in ("phase1_s", "phase2_s", "stop_distance"):
        long[c] = pd.to_numeric(long[c], errors="coerce")
    long["stop_error_m"] = long.stop_distance - target
    return long.merge(out, on=["trial_id", "robot"], how="left")


def report(trials, frames, asym, threshold, tol, tail, target):
    trials = trials.copy()
    delta = trials.pose_id.map(asym)
    if delta.isna().any():
        raise SystemExit("pose_id not found in configs/start_poses.yaml dev: " + ", ".join(sorted(set(trials.pose_id[delta.isna()].astype(str)))))
    trials["group"] = np.where(delta >= threshold, "asymmetric", "symmetric")
    long = per_robot(trials, frames, tol, tail, target).merge(trials[["trial_id", "pipeline", "condition", "group"]], on="trial_id")
    robot_cols = ["phase1_s", "phase2_s", "settling_s", "overshoot_px", "steady_px", "jitter_px", "wz_jitter"]
    mean = long.groupby(["pipeline", "condition", "group", "robot"])[robot_cols].agg(["mean", "std"])
    mean.columns = ["_".join(c) for c in mean.columns]
    stop = long.groupby(["pipeline", "condition", "group"]).stop_error_m.agg(
        stop_error_mean="mean", stop_error_abs_mean=lambda x: float(np.mean(np.abs(x))), stop_error_std="std")
    trials["success"] = trials.success.astype(str).str.lower().isin(["true", "1", "1.0"])
    trials["grip_latency"] = pd.to_numeric(trials.grip_latency, errors="coerce")
    trial_level = trials.groupby(["pipeline", "condition", "group"]).agg(
        trials=("trial_id", "count"), success_rate=("success", "mean"), grip_latency_mean=("grip_latency", "mean"),
        grip_latency_std=("grip_latency", "std"))
    return trial_level.join(stop), mean


def caps(frames, limits):
    return {"cmd_vx": float(frames.cmd_vx.abs().max()), "cmd_vy": float(frames.cmd_vy.abs().max()),
            "cmd_wz": float(frames.cmd_wz.abs().max()),
            "ok": bool(frames.cmd_vx.abs().max() <= limits["forward"] + 1e-9 and frames.cmd_vy.abs().max() <= limits["lateral"] + 1e-9
                       and frames.cmd_wz.abs().max() <= limits["yaw"] + 1e-9)}


def plot(runs, pose, seed, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(runs), 2, figsize=(10, 3 * len(runs)), sharex=True, sharey=True, squeeze=False)
    for row, path in zip(axes, runs):
        trials, frames = load_run(path)
        pick = trials[(trials.pose_id.astype(str) == pose) & (trials.seed == seed)]
        if pick.empty:
            raise SystemExit(f"no trial with pose {pose} and seed {seed} in {path}")
        trial = pick.trial_id.iloc[0]
        for ax, r in zip(row, ROBOTS):
            g = frames[(frames.trial_id == trial) & (frames.robot == r)].sort_values("stamp")
            for phase, style in (("1", ":"), ("2", "-")):
                s = g[(g.phase == phase) & g.detected.astype(bool)]
                ax.plot(s.stamp - g.stamp.min(), s.error_px, style, label=f"phase {phase}")
            ax.axhline(0, color="grey", lw=0.5)
            ax.set_title(f"{pick.pipeline.iloc[0]} {r}")
            ax.set_ylabel("centroid error (px)")
            ax.legend()
    for ax in axes[-1]:
        ax.set_xlabel("time (s)")
    fig.tight_layout()
    fig.savefig(out, dpi=120)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--runs", nargs="+", required=True)
    r.add_argument("--asym-threshold", type=float, required=True, help="|d_r1 - d_r2| in m from which a dev pose counts as asymmetric")
    r.add_argument("--tol-px", type=float, default=30.0)
    r.add_argument("--tail", type=int, default=5)
    r.add_argument("--target", type=float, default=DEFAULT_TARGET)
    r.add_argument("--poses", default="configs/start_poses.yaml")
    r.add_argument("--out", required=True)
    c = sub.add_parser("caps")
    c.add_argument("--runs", nargs="+", required=True)
    c.add_argument("--limits", default="configs/limits.yaml")
    p = sub.add_parser("plot")
    p.add_argument("--runs", nargs="+", required=True)
    p.add_argument("--pose", required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "report":
        trials, frames = load_runs(a.runs)
        if (trials.pose_set != "dev").any():
            raise SystemExit("non-dev trials found: Stage 8 uses dev poses only (rule R2)")
        per_trial, per_robot_table = report(trials, frames, pose_asymmetry(a.poses), a.asym_threshold, a.tol_px, a.tail, a.target)
        out = Path(a.out)
        per_trial.to_csv(out)
        per_robot_table.to_csv(out.with_name(out.stem + "_robots.csv"))
        print(per_trial.round(3).to_string())
        print(per_robot_table.round(3).to_string())
    elif a.cmd == "caps":
        limits = yaml.safe_load(Path(a.limits).read_text())
        for run in a.runs:
            res = caps(load_run(run)[1], limits)
            print(run, res)
            if not res["ok"]:
                raise SystemExit(1)
    else:
        plot(a.runs, a.pose, a.seed, a.out)


if __name__ == "__main__":
    main()
