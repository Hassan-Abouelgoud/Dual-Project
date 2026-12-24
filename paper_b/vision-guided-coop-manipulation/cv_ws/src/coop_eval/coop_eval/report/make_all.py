"""Stage 12.1: every report figure and table from the logs, with one command.

    python3 -m coop_eval.report.make_all [--results results] [--out results/12_report] [--data data/gt]

Tables are written as CSV and Markdown, figures as PNG. F2 and F4 need the dataset (`data/gt`, Member 1's laptop);
they are skipped with a message when it is missing. Everything else needs only committed files under results/.
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import yaml

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PIPES = ["baseline", "improved", "oracle"]
COLOURS = {"baseline": "#d95f02", "improved": "#1b9e77", "oracle": "#7570b3"}
GRASP_WINDOW = (0.135, 0.145)
PHASES = ["t_phase1", "t_phase2", "t_phase3A", "t_phase3B", "t_phase4", "t_phase5A", "t_phase5B"]


def trials(results, exp):
    frames = []
    for p in PIPES:
        f = Path(results) / "11_final" / f"{exp}_{p}" / "trials.csv"
        if f.exists():
            frames.append(pd.read_csv(f))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def markdown(df):
    def cell(v):
        if isinstance(v, float):
            return "" if np.isnan(v) else f"{v:.4g}"
        return str(v).replace("|", "/")
    lines = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def write(df, out, name):
    df.to_csv(out / f"{name}.csv", index=False)
    (out / f"{name}.md").write_text(markdown(df))


def mean_sd_cv(x):
    x = pd.Series(x).dropna()
    if not len(x):
        return "-"
    m, s = x.mean(), x.std(ddof=1) if len(x) > 1 else 0.0
    return f"{m:.2f} ± {s:.2f} (CV {100 * s / m:.1f} %)" if m else f"{m:.2f}"


# ---------------------------------------------------------------- tables


def t1_repeatability(results, out):
    t = trials(results, "E2")
    if t.empty:
        return print("T1 skipped: no E2 trials")
    rows = []
    for p, g in t.groupby("pipeline"):
        ok = g[g.success.astype(bool)]
        row = {"pipeline": p, "trials": len(g), "success": f"{int(g.success.sum())}/{len(g)}"}
        for c in ["t_phase1_r1", "t_phase1_r2", "t_phase2_r1", "t_phase2_r2", "grip_latency", "total_time"]:
            row[c] = mean_sd_cv(ok[c])
        row["stop_m"] = f"{pd.concat([ok.stop_distance_r1, ok.stop_distance_r2]).mean():.4f}"
        rows.append(row)
    write(pd.DataFrame(rows), out, "T1_repeatability")


def asymmetry(poses_file="configs/start_poses.yaml"):
    poses = yaml.safe_load(Path(poses_file).read_text())["test"]
    return {p: abs(v["r1"]["d"] - v["r2"]["d"]) for p, v in poses.items() if "d" in v["r1"]}


def t2_generalization(results, out):
    t = trials(results, "E3")
    if t.empty:
        return print("T2 skipped: no E3 trials")
    asym = asymmetry()
    rows = []
    for (pose, p), g in t.groupby(["pose_id", "pipeline"]):
        ok = g[g.success.astype(bool)]
        rows.append({"pose": pose, "asymmetry_m": round(asym.get(pose, np.nan), 3), "pipeline": p,
                     "success": f"{int(g.success.sum())}/{len(g)}",
                     "total_time_s": round(ok.total_time.mean(), 2) if len(ok) else np.nan,
                     "grip_latency_s": round(ok.grip_latency.mean(), 2) if len(ok) else np.nan,
                     "failure": "; ".join(g.failure_reason.dropna().astype(str))})
    df = pd.DataFrame(rows).sort_values(["asymmetry_m", "pipeline"])
    write(df, out, "T2_generalization")


def t3_techniques(results, out):
    t = pd.read_csv(Path(results) / "technique_log.csv")
    write(t[["stage", "name", "change", "decision", "reason"]], out, "T3_techniques")


def t4_ablation(results, out):
    t = pd.read_csv(Path(results) / "10_ablation" / "in_loop_final.csv")
    t["cell"] = t.apply(lambda r: f"{r.success}/{r.trials} ({r.stops_in_window}/{r.stops} stops in window)", axis=1)
    order = ["baseline", "improved", "no_seg", "no_pre", "improved_ellipse", "oracle"]
    p = t.pivot(index="version", columns="condition", values="cell").reindex([v for v in order if v in set(t.version)])
    write(p.reset_index(), out, "T4_ablation")


def t5_cost(results, out):
    rows = []
    for p in PIPES:
        f = Path(results) / "11_final" / f"E1_{p}" / "metrics.csv"
        if not f.exists():
            continue
        m = pd.read_csv(f)
        m = m[m.cue == "both"].set_index("condition")
        worst = m.drop(index="ALL", errors="ignore").ms_p95.idxmax()
        rows.append({"pipeline": p, "laptop": "Member 1 (WSL2)",
                     "ms_median_nominal": round(m.loc["nominal", "ms_median"], 2),
                     "ms_p95_nominal": round(m.loc["nominal", "ms_p95"], 2),
                     "fps_nominal": round(1000 / m.loc["nominal", "ms_median"], 1),
                     "worst_condition": worst, "ms_p95_worst": round(m.loc[worst, "ms_p95"], 2),
                     "budget_ms": 66})
    write(pd.DataFrame(rows), out, "T5_cost")


def e1_table(results, out):
    rows = []
    for p in PIPES:
        f = Path(results) / "11_final" / f"E1_{p}" / "metrics.csv"
        if f.exists():
            m = pd.read_csv(f)
            rows.append(m[m.cue == "both"].assign(pipeline=p))
    if not rows:
        return None
    df = pd.concat(rows)
    cols = ["pipeline", "condition", "detection_rate", "false_positive_rate", "centroid_error_median", "iou_mean",
            "ms_median", "ms_p95"]
    df = df[[c for c in cols if c in df.columns]]
    write(df.round(4), out, "E1_perception")
    return df


# ---------------------------------------------------------------- figures


def f1_overview(out):
    fig, ax = plt.subplots(figsize=(12, 3.2))
    ax.axis("off")
    ax.set_xlim(0, 1)
    boxes = [("Camera\n1280x720, 15 Hz", 0.0, "#dddddd"), ("Preprocessing\nmedian 5x5\n(s6_median)", 0.17, "#b3e2cd"),
             ("Segmentation\nHSV S>=100, V>=20\n(s6_hsv)", 0.34, "#b3e2cd"),
             ("Features\nlargest contour:\ncentroid, area", 0.51, "#fdcdac"),
             ("Control\nbaseline rules\nstop at 12,700 px²", 0.68, "#fdcdac"), ("Robot\n(fixed env.)", 0.85, "#dddddd")]
    for text, x, c in boxes:
        ax.add_patch(plt.Rectangle((x, 0.3), 0.15, 0.45, color=c, ec="k"))
        ax.text(x + 0.075, 0.525, text, ha="center", va="center", fontsize=8)
    for (_, x, _), (_, x2, _) in zip(boxes, boxes[1:]):
        ax.annotate("", (x2, 0.525), (x + 0.15, 0.525), arrowprops={"arrowstyle": "->"})
    ax.text(0.45, 0.12, "vision module (the only part that changes; green = changed from the paper's baseline)",
            ha="center", fontsize=8)
    ax.text(0.45, 0.9, "Fixed environment (env-v1.1): two mobile manipulators, cylinder, Gazebo Harmonic, ROS 2 Jazzy, "
            "task state machine with barriers", ha="center", fontsize=8)
    fig.savefig(out / "F1_overview.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def f2_example_frames(data, out, conditions=("nominal", "dim_2", "noise_3", "blur_3"), seq="fixed_s0_{light}_r1",
                      frame=60):
    import cv2

    from coop_eval.dataset import Sequence, light_of
    from coop_eval.evaluate import run_pipeline
    from coop_task.conditions import load_conditions
    from coop_task.sim_control import load_params
    from coop_vision.loader import load_pipeline

    conds = load_conditions("configs/conditions.yaml")
    params = load_params()
    fig, axes = plt.subplots(len(conditions), 3, figsize=(10, 2 * len(conditions)))
    for row, cond in enumerate(conditions):
        folder = Path(data) / "test" / seq.format(light=light_of(cond, conds))
        s = Sequence(folder, cond, conds, params)
        red = s.frames[(s.frames.cue == "red") & (s.frames.visible == 1) & (s.frames.distance <= 0.35)]
        i = int(red.index[0]) if len(red) else min(frame, len(s) - 1)
        tx, ty = s.frames.true_cx.iloc[i], s.frames.true_cy.iloc[i]
        x0 = int(np.clip(tx - 320, 0, 1280 - 640))
        y0 = int(np.clip(ty - 180, 0, 720 - 360))
        crop = (slice(y0, y0 + 360), slice(x0, x0 + 640))
        for col, name in enumerate(["baseline", "improved"]):
            _, pipe, _ = load_pipeline(f"configs/pipelines/{name}.yaml", s.side)
            pipe.reset()
            for k in range(i + 1):        # filters with memory see the frames before
                f, img, truth, m = run_pipeline(pipe, s, k)
            view = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            if col == 0:
                axes[row, 0].imshow(view[crop])
                axes[row, 0].set_ylabel(cond)
            over = view.copy()
            if m.mask is not None:
                over[m.mask > 0] = (0.5 * over[m.mask > 0] + [0, 127, 0]).astype(np.uint8)
            if m.detected:
                cv2.circle(over, (int(m.cx), int(m.cy)), 12, (255, 255, 0), 3)
            axes[row, col + 1].imshow(over[crop])
            if row == 0:
                axes[row, col + 1].set_title(f"{name} mask (green), centroid")
        axes[row, 0].set_title("camera image (crop), Phase 2" if row == 0 else "")
    for a in axes.ravel():
        a.set_xticks([])
        a.set_yticks([])
    fig.tight_layout()
    fig.savefig(out / "F2_example_frames.png", dpi=110)
    plt.close(fig)


def f3_perception(e1, out):
    if e1 is None:
        return
    e1 = e1[e1.condition != "ALL"]
    conds = list(dict.fromkeys(e1.condition))
    fig, axes = plt.subplots(2, 1, figsize=(max(8, 0.55 * len(conds)), 6), sharex=True)
    w = 0.27
    for k, (metric, label) in enumerate([("detection_rate", "detection rate"), ("false_positive_rate", "false positives")]):
        for i, p in enumerate(PIPES):
            d = e1[e1.pipeline == p].set_index("condition").reindex(conds)
            axes[k].bar(np.arange(len(conds)) + (i - 1) * w, d[metric], w, label=p, color=COLOURS[p])
        axes[k].set_ylabel(label)
        axes[k].set_ylim(0, 1.05)
    axes[0].legend(ncol=3, fontsize=8)
    axes[1].set_xticks(range(len(conds)), conds, rotation=60, ha="right", fontsize=8)
    axes[0].set_title("E1: perception on the test frames")
    fig.tight_layout()
    fig.savefig(out / "F3_perception.png", dpi=130)
    plt.close(fig)


def f4_area(results, out):
    fig, ax = plt.subplots(figsize=(6, 4))
    found = False
    for p in ["baseline", "improved"]:
        f = Path(results) / "11_final" / f"E1_{p}" / "frames.csv.gz"
        if not f.exists():
            continue
        found = True
        d = pd.read_csv(f, usecols=["condition", "cue", "visible", "detected", "area", "true_distance"])
        d = d[(d.condition == "nominal") & (d.cue == "red") & (d.visible == 1) & (d.detected == 1)]
        ax.scatter(d.true_distance, d.area, s=2, alpha=0.3, label=p, color=COLOURS[p])
    if not found:
        plt.close(fig)
        print("F4 skipped: no E1 frames.csv.gz (git-ignored, Member 1's laptop)")
        return
    ax.axhline(12700, color="k", ls="--", lw=1, label="stop area 12,700 px²")
    ax.axvline(0.1453, color="grey", ls=":", lw=1, label="stop signal 0.1453 m")
    ax.set_xlim(0.1, 0.6)
    ax.set_yscale("log")
    ax.set_xlabel("true distance to the rim (m)")
    ax.set_ylabel("measured red area (px²)")
    ax.legend(fontsize=8, markerscale=4)
    ax.set_title("F4: area vs distance, test frames, nominal")
    fig.tight_layout()
    fig.savefig(out / "F4_area_vs_distance.png", dpi=130)
    plt.close(fig)


def f5_centering(results, out, seed=0):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.5), sharey=True)
    for ax, p in zip(axes, ["baseline", "improved"]):
        f = Path(results) / "11_final" / f"E2_{p}" / "frames.csv"
        if not f.exists():
            continue
        d = pd.read_csv(f)
        d = d[d.trial_id.str.endswith(f"_fixed_s{seed}") & (d.phase == 2)]
        for r, ls in (("r1", "-"), ("r2", "--")):
            g = d[d.robot == r]
            ax.plot(g.stamp, g.error_px.where(g.detected == 1), ls, lw=1, label=r)
        ax.axhspan(-30, 30, color="grey", alpha=0.2, label="±30 px")
        ax.set_title(f"{p}, fixed position, seed {seed}")
        ax.set_xlabel("sim time (s)")
    axes[0].set_ylabel("centering error e (px), Phase 2")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "F5_centering_error.png", dpi=130)
    plt.close(fig)


def f6_phases(results, out):
    t = trials(results, "E2")
    if t.empty:
        return
    t = t[t.success.astype(bool)]
    if t.empty:
        return
    fig, ax = plt.subplots(figsize=(7, 3.5))
    labels = []
    for k, (p, r) in enumerate([(p, r) for p in PIPES for r in ("r1", "r2")]):
        g = t[t.pipeline == p]
        bottom = 0
        for i, ph in enumerate(PHASES):
            v = g[f"{ph}_{r}"].mean()
            ax.bar(k, v, bottom=bottom, color=plt.cm.tab10(i), label=ph.removeprefix("t_") if k == 0 else None)
            bottom += v if np.isfinite(v) else 0
        labels.append(f"{p}\n{r}")
    ax.set_xticks(range(len(labels)), labels, fontsize=8)
    ax.set_ylabel("mean duration (s)")
    ax.legend(fontsize=7, ncol=4)
    ax.set_title("F6: phase durations, fixed position (E2)")
    fig.tight_layout()
    fig.savefig(out / "F6_phases.png", dpi=130)
    plt.close(fig)


def f7_latency(results, out):
    t = trials(results, "E3")
    if t.empty:
        return
    asym = asymmetry()
    t = t[t.success.astype(bool)].copy()
    if t.empty:
        return
    t["asym"] = t.pose_id.map(asym)
    fig, ax = plt.subplots(figsize=(6, 4))
    for p, g in t.groupby("pipeline"):
        ax.scatter(g.asym, g.grip_latency, label=p, color=COLOURS[p])
        if g.asym.nunique() > 1:
            k, b = np.polyfit(g.asym, g.grip_latency, 1)
            x = np.linspace(0, t.asym.max(), 10)
            ax.plot(x, k * x + b, color=COLOURS[p], lw=1)
    for pose, a in asym.items():
        ax.annotate(pose, (a, 0), fontsize=7, ha="center", va="bottom")
    ax.set_xlabel("asymmetry |d_r1 - d_r2| (m)")
    ax.set_ylabel("grip latency (s)")
    ax.legend(fontsize=8)
    ax.set_title("F7: grip latency vs asymmetry, T6 to T11 (E3)")
    fig.tight_layout()
    fig.savefig(out / "F7_latency_vs_asymmetry.png", dpi=130)
    plt.close(fig)


def f8_robustness(results, e1, out):
    t = trials(results, "E4")
    nominal = trials(results, "E2")
    nominal = nominal[nominal.seed == 0] if not nominal.empty else nominal
    t = pd.concat([nominal, t])
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    if not t.empty:
        conds = list(dict.fromkeys(["nominal", *t.condition]))
        for i, p in enumerate(["baseline", "improved"]):
            g = t[t.pipeline == p].set_index("condition")
            for c in conds:
                if c not in g.index:
                    axes[0].text(conds.index(c) + (i - 0.5) * 0.35, 0.02, "n/r", ha="center", fontsize=7, rotation=90)
                    continue
                row = g.loc[[c]]
                stops = pd.concat([row.stop_distance_r1, row.stop_distance_r2]).dropna()
                axes[0].bar(conds.index(c) + (i - 0.5) * 0.35, row.success.mean(), 0.35, color=COLOURS[p],
                            label=p if c == conds[0] else None)
                axes[1].scatter([conds.index(c) + (i - 0.5) * 0.2] * len(stops), stops, color=COLOURS[p],
                                label=p if c == conds[0] else None)
        axes[1].axhspan(*GRASP_WINDOW, color="grey", alpha=0.2, label="grasp window")
        for a in axes:
            a.set_xticks(range(len(conds)), conds, rotation=45, ha="right", fontsize=8)
        axes[0].set_ylabel("success (fixed position, seed 0)")
        axes[1].set_ylabel("stop distance (m)")
        axes[0].legend(fontsize=8)
        axes[1].legend(fontsize=8)
    fig.suptitle("F8: robustness, fixed position (E4); n/r = not run (D64)")
    fig.tight_layout()
    fig.savefig(out / "F8_robustness.png", dpi=130)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--out", default="results/12_report")
    ap.add_argument("--data", default="data/gt")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in (t1_repeatability, t2_generalization, t3_techniques, t4_ablation, t5_cost):
        f(a.results, out)
    e1 = e1_table(a.results, out)
    f1_overview(out)
    if Path(a.data, "test").exists():
        f2_example_frames(a.data, out)
    else:
        print("F2 skipped: no dataset at", a.data)
    f3_perception(e1, out)
    f4_area(a.results, out)
    f5_centering(a.results, out)
    f6_phases(a.results, out)
    f7_latency(a.results, out)
    f8_robustness(a.results, e1, out)
    print("written to", out)


if __name__ == "__main__":
    main()
