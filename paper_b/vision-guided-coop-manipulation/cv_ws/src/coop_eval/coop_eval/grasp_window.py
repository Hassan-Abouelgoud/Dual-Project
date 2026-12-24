"""At which stop distances does the grasp work? Places both robots where the recorded dev drives ended,
moved along their heading to a given distance, then runs the grip and the lift.

    ros2 run coop_eval grasp_window --out results/4_grasp_window [--worker 0/2]
"""
import argparse
import csv
import itertools
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from rclpy.signals import SignalHandlerOptions

from coop_task.run_experiment import clean_shared_memory
from coop_task.sim_control import ROBOTS, load_params
from coop_task.trial import TaskNode, Trial, TrialFailed

DISTANCES = (0.125, 0.130, 0.135, 0.140, 0.145, 0.150, 0.155, 0.160, 0.165, 0.170)
MAX_DELAY = 3.0   # s, the second robot arrives this much later at most


class Grasp(Trial):
    """Phases 3A and 3B only. `late` = robot -> seconds."""

    def _approach(self, r):
        self.n.sleep(0.1 + self.late[r])
        self.row[f"stop_distance_{r}"] = round(self.n.rim_distance(r), 4)

    def _transport(self, r):
        self.lifted = getattr(self, "lifted", set()) | {r}
        raise TrialFailed("lifted")


def end_pose(seq, distance, params):
    """Robot pose on the last heading of a recorded drive, at this camera-to-rim distance."""
    f = pd.read_csv(seq / "frames.csv").iloc[-1]
    sign = -1 if seq.name.endswith("r1") else 1
    end = np.array([f.cyl_x, f.cyl_y]) + sign * params["cylinder"]["length"] / 2 * np.array([f.cyl_ax, f.cyl_ay])
    fwd, cam = np.array([np.cos(f.cam_yaw), np.sin(f.cam_yaw)]), np.array([f.cam_x, f.cam_y])
    d = end - cam
    along, side = d @ fwd, d @ np.array([-fwd[1], fwd[0]])
    cam = cam + (along - np.sqrt(distance**2 - side**2)) * fwd
    p = cam - params["camera"]["x"] * fwd
    return {"x": float(p[0]), "y": float(p[1]), "yaw": float(f.cam_yaw)}, float(f.stamp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--worker", default="0/1")
    ap.add_argument("--root", default="data/gt")
    ap.add_argument("--distances", type=float, nargs="+", default=DISTANCES)
    a = ap.parse_args()
    k, n = map(int, a.worker.split("/"))
    os.environ["ROS_DOMAIN_ID"], os.environ["GZ_PARTITION"] = str(50 + k), f"grasp{k}"
    os.environ["FASTRTPS_DEFAULT_PROFILES_FILE"] = os.path.join(
        get_package_share_directory("coop_sim"), "config", "fastdds.xml")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))   # so that `finally` stops the simulation
    params = load_params()
    man = pd.read_csv(Path(a.root) / "manifest.csv")
    man = man[man.split.str.startswith("dev") & (man.light == "nominal") & (man.detour == 0) & (man.robot == "r1")]
    drives = [Path(a.root) / m.split / m.sequence_id for m in man.itertuples()]
    jobs = list(itertools.product(a.distances, drives))[k::n]
    Path(a.out).mkdir(parents=True, exist_ok=True)
    path = Path(a.out) / f"grasps_{k}.csv"
    done = {(r["drive"], float(r["distance"])) for r in csv.DictReader(path.open())} if path.exists() else set()
    jobs = [(d, s) for d, s in jobs if (s.name[:5], d) not in done]
    for i in range(0, len(jobs), 20):
        clean_shared_memory()
        sim = subprocess.Popen(["ros2", "launch", "coop_sim", "sim.launch.py", "gui:=false"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
        node = TaskNode(use_seg=False)
        try:
            node.wait_ready()
            node.reset_trial()
            for d, s in jobs[i:i + 20]:
                (p1, t1), (p2, t2) = (end_pose(s.parent / (s.name[:-2] + r), d, params) for r in ROBOTS)
                # reset_trial places the robots next to the pipe with the arms stowed, as after Phase 2
                node.reset_trial({"r1": p1, "r2": p2})
                node.begin_lockstep()
                t = Grasp(node, {}, yaml.safe_load(Path("configs/limits.yaml").read_text()))
                first = min(t1, t2)
                t.late = {"r1": min(t1 - first, MAX_DELAY), "r2": min(t2 - first, MAX_DELAY)}
                try:
                    row = t.run()
                finally:
                    node.end_lockstep()
                ok = bool(getattr(t, "lifted", set()))
                reason = "" if ok else row["failure_reason"]
                new = not path.exists()
                with path.open("a", newline="") as f:
                    w = csv.writer(f)
                    if new:
                        w.writerow(["drive", "distance", "ok", "reason", "overlap_r1", "overlap_r2", "late_r1", "late_r2"])
                    w.writerow([s.name[:5], d, int(ok), reason, row.get("grip_overlap_r1"), row.get("grip_overlap_r2"),
                                round(t.late["r1"], 2), round(t.late["r2"], 2)])
                print(d, s.name[:5], "ok" if ok else reason, row.get("grip_overlap_r1"), row.get("grip_overlap_r2"), flush=True)
        finally:
            node.close()
            rclpy.try_shutdown()
            for sig in (signal.SIGINT, signal.SIGKILL):
                try:
                    os.killpg(sim.pid, sig)
                    sim.wait(timeout=15)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    pass
            time.sleep(2)


if __name__ == "__main__":
    sys.exit(main())
