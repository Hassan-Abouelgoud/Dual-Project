"""Records the ground-truth dataset. The oracle drives Phases 1 and 2; every camera frame is saved.

    ros2 run coop_eval record_gt --set dev            # everything still missing
    ros2 run coop_eval record_gt --set test           # recorded now, used only in Stage 11 (rule R2)
    ros2 run coop_eval record_gt --set dev --worker 0/2   # one of two side by side

Can be stopped and started again at any time: finished drives are skipped.
"""
import argparse
import csv
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from image_geometry import PinholeCameraModel
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import CameraInfo

from coop_eval.dataset import DETOUR_SEED, SIDE, VISIBLE, build_manifest, jobs, sequence_id
from coop_task.conditions import load_conditions, set_lights
from coop_task.logger import git, versions
from coop_task.run_experiment import clean_shared_memory
from coop_task.sim_control import ROBOTS
from coop_task.start_poses import jittered
from coop_task.trial import TaskNode, Trial
from coop_vision.baseline_controller import BaselineController
from coop_vision.interfaces import VisionPipeline
from coop_vision.oracle import OraclePipeline

RESTART_EVERY = 12
COLUMNS = ["frame", "stamp", "phase", "cue", "visible", "true_cx", "true_cy", "true_area", "distance",
           "proj_cx", "proj_cy", "cam_x", "cam_y", "cam_z", "cam_yaw", "cyl_x", "cyl_y", "cyl_z",
           "cyl_ax", "cyl_ay", "cyl_az"]
# Raw, noise-free images: the degrader is applied when reading (see dataset.py)
REMAP = [x for r in ROBOTS for x in ("-r", f"/{r}/camera/image:=/{r}/camera/image_raw")]


class Detour(BaselineController):
    """Off the normal path: weaves, starts by backing off, ends closer than normal, then backs away."""

    def reset(self):
        super().reset()
        self.t0 = self.t2 = self.back = None

    def _weave(self, cmd, stamp):
        self.t0 = stamp if self.t0 is None else self.t0
        cmd.angular.z += 0.3 * math.cos(2 * math.pi * (stamp - self.t0) / 4)   # about +-11 deg
        return cmd

    def phase1(self, m, stamp):
        cmd, done = super().phase1(m, stamp)
        return (cmd if done else self._weave(cmd, stamp)), done

    def phase2(self, m, stamp):
        self.t2 = stamp if self.t2 is None else self.t2
        cmd, close = super().phase2(m, stamp)
        if close and self.back is None:
            self.back = stamp
        if self.back is not None:
            cmd.linear.x, cmd.angular.z = -0.05, 0.0
            return self._weave(cmd, stamp), stamp - self.back > 4
        if stamp - self.t2 < 3:
            cmd.linear.x = -0.05
        return self._weave(cmd, stamp), False


class Recorder(VisionPipeline):
    """The oracle, which also saves every frame it gets."""

    needs_truth = True

    def __init__(self, robot, node, camera, pool):
        super().__init__({}, SIDE[robot])
        self.r, self.n, self.camera, self.pool = robot, node, camera, pool
        self.oracle = OraclePipeline({"min_pixels": 5}, self.side)

    def begin(self, folder, t0):
        self.dir, self.t0, self.rows, self.writes = folder, t0, [], []
        for d in ("rgb", "seg"):
            (folder / d).mkdir(parents=True)

    def process(self, bgr, cue, stamp):
        self.oracle.truth = self.truth
        m = self.oracle.process(bgr, cue, stamp)
        n, frame = self.n, max(0, round((stamp - self.t0) * self.n.p["camera"]["rate"]))
        key = next(k for k in reversed(n.segs[self.r]) if abs(k[0] + k[1] * 1e-9 - stamp) < 1e-6)
        seg = n.labels_at(self.r, key)
        mask = seg == n.p["labels"][f"{cue}_{self.side}"]
        area = int(np.count_nonzero(mask))
        (p, fwd), (c, axis) = n.true_at(self.r, stamp), n.true_at("cylinder", stamp)
        cam = p + n.p["camera"]["x"] * fwd + np.array([0, 0, n.p["camera"]["z"]])
        u, v = self.project(cue, cam, fwd, c, axis)
        self.rows.append([frame, round(stamp - self.t0, 4), 1 if cue == "blue" else 2, cue, int(area >= VISIBLE),
                          m.cx, m.cy, area, round(n.rim_distance(self.r, stamp), 5), round(u, 2), round(v, 2),
                          *np.round(cam, 5), round(math.atan2(fwd[1], fwd[0]), 6), *np.round(c, 5), *np.round(axis, 6)])
        name = f"{frame:06d}.png"
        for sub, img in (("rgb", bgr), ("seg", seg)):
            self.writes.append(self.pool.submit(cv2.imwrite, str(self.dir / sub / name), img.copy(),
                                                [cv2.IMWRITE_PNG_COMPRESSION, 6]))
        if len(self.writes) > 40:
            self.writes[-40].result()
        return m

    def project(self, cue, cam, fwd, c, axis):
        """Pixel of the cue's 3D centre: the pipe's end (red) or the middle of the band (blue)."""
        cyl, sign = self.n.p["cylinder"], -1 if self.r == "r1" else 1
        along = cyl["length"] / 2 - (cyl["rim_length"] + cyl["band_length"] / 2 if cue == "blue" else 0)
        d = c + sign * along * axis - cam
        forward, left = float(d @ fwd), float(d @ np.array([-fwd[1], fwd[0], 0]))
        if forward <= 0.01:
            return float("nan"), float("nan")
        return self.camera.project3dToPixel((-left, -float(d[2]), forward))

    def finish(self):
        if not all(w.result() for w in self.writes):
            raise RuntimeError("could not write an image")
        with (self.dir / "frames.csv").open("w", newline="") as f:
            csv.writer(f).writerows([COLUMNS, *self.rows])


class Drive(Trial):
    """Only the approach. The robot that is done first waits."""

    def _robot(self, r):
        self._approach(r)


def record(node, cams, pool, root, job, conds, limits, controller):
    split, pid, pose, seed, light = job
    node.reset_trial(jittered(pose, pid, seed))
    set_lights(conds[light], node.p)
    kind, stop = (Detour, 0.09) if seed == DETOUR_SEED else (BaselineController, 0.14)
    vision, tmp = {}, {}
    for r in ROBOTS:
        tmp[r] = root / "unfinished" / sequence_id(pid, seed, light, r)
        shutil.rmtree(tmp[r], ignore_errors=True)
        vision[r] = (Recorder(r, node, cams[r], pool), kind({**controller, "stop": {"distance": stop}}))
    t0 = node.begin_lockstep()
    for r in ROBOTS:
        vision[r][0].begin(tmp[r], t0)
    trial = Drive(node, vision, limits)
    try:
        trial.run()
    finally:
        node.end_lockstep()
    if trial.errors or trial.row["frames_lost"]:
        raise RuntimeError(f"{[e[1] for e in trial.errors]}, frames lost {trial.row['frames_lost']}")
    for r in ROBOTS:
        rec = vision[r][0]
        rec.finish()
        meta = {"pose": pid, "seed": seed, "light": light, "robot": r, "detour": int(seed == DETOUR_SEED),
                "frames": len(rec.rows), "env_version": versions(Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd())))[0]}
        (tmp[r] / "meta.json").write_text(json.dumps(meta))
    for r in ROBOTS:
        (root / split).mkdir(exist_ok=True)
        tmp[r].rename(root / split / tmp[r].name)


def get_cameras(node):
    got = {}
    subs = [node.create_subscription(CameraInfo, f"/{r}/camera/camera_info", lambda m, r=r: got.update({r: m}), 10)
            for r in ROBOTS]
    end = time.monotonic() + 30
    while len(got) < 2:
        if time.monotonic() > end:
            raise TimeoutError("no camera_info")
        time.sleep(0.1)
    for s in subs:
        node.destroy_subscription(s)
    out = {}
    for r, m in got.items():
        out[r] = PinholeCameraModel()
        out[r].fromCameraInfo(m)
    return out


def session(todo, root, repo, conds):
    """Record some drives with one fresh simulation."""
    limits = yaml.safe_load((repo / "configs/limits.yaml").read_text())
    controller = yaml.safe_load((repo / "configs/pipelines/oracle.yaml").read_text())["controller"]["params"]
    os.environ["FASTRTPS_DEFAULT_PROFILES_FILE"] = os.path.join(
        get_package_share_directory("coop_sim"), "config", "fastdds.xml")
    clean_shared_memory()
    with open(root / f"sim_{os.environ.get('ROS_DOMAIN_ID', 0)}.log", "w") as f:
        sim = subprocess.Popen(["ros2", "launch", "coop_sim", "sim.launch.py", "gui:=false"],
                               stdout=f, stderr=f, start_new_session=True)
    node = None
    rclpy.init(args=["--ros-args", *REMAP], signal_handler_options=SignalHandlerOptions.NO)
    try:
        node = TaskNode(use_seg=True)
        node.wait_ready()
        node.reset_trial()
        cams = get_cameras(node)
        with ThreadPoolExecutor(3) as pool:
            for job in todo:
                t = time.monotonic()
                record(node, cams, pool, root, job, conds, limits, controller)
                print(f"{time.strftime('%T')} {job[0]} {job[1]} s{job[3]} {job[4]}: {time.monotonic() - t:.0f} s", flush=True)
    finally:
        if node:
            node.close()
        rclpy.try_shutdown()
        for sig, wait in ((signal.SIGINT, 15), (signal.SIGKILL, 5)):
            try:
                os.killpg(sim.pid, sig)
                sim.wait(timeout=wait)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                pass
        time.sleep(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=["dev", "test"], required=True)
    ap.add_argument("--worker", default="0/1")
    ap.add_argument("--only", nargs="*", help="parts of sequence names, for trying out")
    ap.add_argument("--root", default="data/gt")
    a = ap.parse_args()
    repo = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()) or sys.exit("run this inside the repository"))
    root, conds = Path(a.root).resolve(), load_conditions(repo / "configs/conditions.yaml")
    root.mkdir(parents=True, exist_ok=True)
    k, n = map(int, a.worker.split("/"))
    if n > 1:   # separate ROS and Gazebo networks
        os.environ["ROS_DOMAIN_ID"], os.environ["GZ_PARTITION"] = str(20 + k), f"coop{k}"
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))
    mine = jobs(a.set, repo)[k::n]
    fails = 0
    while True:
        todo = [j for j in mine if not (root / j[0] / sequence_id(j[1], j[3], j[4], "r2")).exists()
                and (not a.only or any(o in sequence_id(j[1], j[3], j[4], "") for o in a.only))]
        if not todo:
            break
        if shutil.disk_usage("/mnt/c" if os.path.ismount("/mnt/c") else root).free < 6e9:
            raise SystemExit("less than 6 GB free on the disk: stopping")
        try:
            session(todo[:RESTART_EVERY], root, repo, conds)
            fails = 0
        except (TimeoutError, RuntimeError) as e:
            fails += 1
            print(f"SIMULATION PROBLEM {e}", flush=True)
            if fails == 4:
                raise SystemExit("4 problems in a row: stopping") from e
    print(build_manifest(root, conds).groupby("split").frames.agg(["size", "sum"]))


if __name__ == "__main__":
    main()
