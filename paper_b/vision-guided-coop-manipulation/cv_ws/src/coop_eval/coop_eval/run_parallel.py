"""Runs an experiment batch in several simulations side by side and merges the results.

    ros2 run coop_eval run_parallel --workers 2 --pipeline configs/pipelines/baseline.yaml \\
        --poses D1 D2 D3 D4 --conditions nominal --seeds 0-2 --out results/<name>

Takes the options of coop_task run_experiment, --launch is implied. Trials run in lockstep, so the
load does not change their results. Run the same command again to continue an interrupted batch.
The measured proc_ms are higher than on an idle computer: take vision costs from coop_eval evaluate.
"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

from coop_task.run_experiment import clean_shared_memory


def suspicious(out, stop=False):
    """Signs that the simulation, not the vision, decides the results. With stop: end the batch on the clear ones."""
    files = [f for f in out.glob("**/trials.csv") if f.stat().st_size]
    if not files:
        return
    t = pd.concat([pd.read_csv(f) for f in files])
    clear, odd = [], []
    if (t[t.pipeline == "oracle"].success == 0).any():
        clear.append("the oracle failed a trial")
    if (t.safety_ok == 0).any():
        clear.append("a safety check failed")
    if t.env_version.str.contains("modified").any() or t.env_version.nunique() > 1:
        clear.append(f"environment changed: {list(t.env_version.unique())}")
    if stop:
        if clear:
            raise SystemExit("STOPPED: " + "; ".join(clear))
        return
    for c, d in t.groupby("condition"):
        by_seed = d.groupby("seed").success.agg(["mean", "size"])
        if len(by_seed) > 1 and by_seed["size"].min() >= 4 and by_seed["mean"].max() - by_seed["mean"].min() > 0.6:
            odd.append(f"{c}: success depends on the seed {by_seed['mean'].round(2).to_dict()}")
    if t.frames_lost.sum() > len(t):
        odd.append(f"{t.frames_lost.sum()} camera frames lost")
    print("CHECK: " + ("; ".join(clear + odd) or "nothing suspicious"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--poses", nargs="+", default=["dev"])
    ap.add_argument("--out", required=True)
    a, rest = ap.parse_known_args()
    sets = yaml.safe_load(Path("configs/start_poses.yaml").read_text())
    poses = [p for name in a.poses for p in (sets[name] if name in sets else [name])]
    out, procs = Path(a.out), []
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))
    try:
        for k in range(a.workers):
            env = {**os.environ, "ROS_DOMAIN_ID": str(30 + k), "GZ_PARTITION": f"trial{k}"}
            # snake order, so that far (slow) and near poses are shared fairly
            mine = [p for i, p in enumerate(poses) if min(i % (2 * a.workers), 2 * a.workers - 1 - i % (2 * a.workers)) == k]
            if mine:
                procs.append(subprocess.Popen(["ros2", "run", "coop_task", "run_experiment", "--launch", "--resume",
                                               *rest, "--poses", *mine, "--out", str(out / f"worker{k}")], env=env))
                time.sleep(15)
        while any(p.poll() is None for p in procs):
            time.sleep(20)
            suspicious(out, stop=True)
        codes = [p.wait() for p in procs]
    finally:
        for p in procs:
            if p.poll() is None:
                subprocess.run(["pkill", "-TERM", "-P", str(p.pid)], check=False)
                p.wait()
    clean_shared_memory()
    if any(codes):
        raise SystemExit(f"a worker stopped early (exit codes {codes}): run the same command again to continue")
    parts = sorted(out.glob("worker*"))
    for name in ("trials.csv", "frames.csv"):
        pd.concat([pd.read_csv(p / name) for p in parts]).sort_values("trial_id", kind="stable").to_csv(out / name, index=False)
    shutil.copytree(parts[0] / "config", out / "config", dirs_exist_ok=True)
    (out / "config" / "command.txt").write_text("run_parallel " + " ".join(sys.argv[1:]) + "\n")
    with open(out / "sim_problems.txt", "w") as f:
        f.writelines(p.joinpath("sim_problems.txt").read_text() for p in parts if (p / "sim_problems.txt").exists())
    t = pd.read_csv(out / "trials.csv")
    for p in parts:
        shutil.rmtree(p)
    if not (out / "sim_problems.txt").stat().st_size:
        (out / "sim_problems.txt").unlink()
    suspicious(out)
    print(f"\n{t.success.sum()}/{len(t)} trials succeeded, safety_ok in {t.safety_ok.sum()}/{len(t)}")
    print(t.groupby(["condition", "pose_id"]).agg(ok=("success", "mean"), time=("total_time", "mean")).round(2).unstack(0))


if __name__ == "__main__":
    main()
