"""Runs a batch of trials unattended.

    ros2 run coop_task run_experiment --launch --pipeline configs/pipelines/oracle.yaml \\
        --poses dev --conditions nominal --seeds 0-4 --out results/2_oracle_check

--poses       dev, test (Stage 11 only, needs --final), or pose names such as D1 D7
--conditions  names from conditions.yaml, or all
--launch      start the simulation itself (no window), restart it every 8 trials, stop it at the end
--resume      continue an interrupted batch: trials already in trials.csv are skipped
--bag         also record every trial to data/bags/ (large)
"""
import argparse
import csv
import itertools
import json
import os
import shutil
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from rcl_interfaces.srv import SetParameters
from rclpy.parameter import Parameter
from rclpy.signals import SignalHandlerOptions

from coop_task.conditions import image_effects, load_conditions, set_lights
from coop_task.image_degrader import noise_seed
from coop_task.logger import ExperimentLog, git, versions
from coop_task.sim_control import ROBOTS
from coop_task.start_poses import jittered
from coop_task.trial import SIDE, TaskNode, Trial
from coop_vision.loader import load_pipeline

BAG_TOPICS = ["/clock", "/tf_static", *(f"/model/{m}/pose" for m in ("cylinder", *ROBOTS)),
              *(f"/{r}/{t}" for r in ROBOTS for t in
                ("camera/image", "camera/camera_info", "seg/labels_map", "cmd_vel", "joint_states"))]


RESTART_EVERY = 8   # trials per simulation; a long-running one gets slower and slower


class SimProblem(Exception):
    """The simulation, not the vision, broke down. Such trials are repeated, not logged."""


def clean_shared_memory():
    """Remove shared memory that stopped ROS processes left behind (70 MB each, D49). Skips what is in use."""
    subprocess.run(["fastdds", "shm", "clean"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=False)


def parse_seeds(text):
    """'0-4' or '0,3,7' or '0-2,9'"""
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def select_poses(names, sets, final):
    """-> [(set, id, pose)]. Rule R2: test poses only in Stage 11."""
    out = []
    for name in names:
        group = name if name in sets else next((g for g in sets if name in sets[g]), None)
        if group is None:
            raise SystemExit(f"unknown start pose '{name}'")
        if group == "test" and not final:
            raise SystemExit("Test poses are for Stage 11 only (rule R2). Use --final there.")
        ids = sets[group] if name == group else [name]
        out += [(group, i, sets[group][i]) for i in ids]
    return out


class Runner:
    def __init__(self, args, repo):
        self.a, self.repo, self.log = args, repo, ExperimentLog(args.out)
        self.vision = {}
        for r in ROBOTS:
            self.name, *self.vision[r] = load_pipeline(args.pipeline, SIDE[r])
        self.node = TaskNode(use_seg=any(v[0].needs_truth for v in self.vision.values()))
        self.degrader = {r: self.node.create_client(SetParameters, f"/{r}/image_degrader/set_parameters")
                         for r in ROBOTS}
        self.lights = None

    def set_degrader(self, **values):
        req = SetParameters.Request(parameters=[Parameter(k, value=v).to_parameter_msg() for k, v in values.items()])
        for r, cli in self.degrader.items():
            if not cli.wait_for_service(timeout_sec=10):
                raise TimeoutError(f"no image degrader on {r}")
            future, end = cli.call_async(req), time.monotonic() + 10
            while not future.done():
                if time.monotonic() > end:
                    raise TimeoutError(f"image degrader of {r} does not answer")
                time.sleep(0.005)
            if bad := [x.reason for x in future.result().results if not x.successful]:
                raise ValueError(bad[0])

    def set_condition(self, cond):
        lights = {k: v for k, v in cond.items() if k not in image_effects(cond)}
        if lights != self.lights:
            set_lights(cond, self.node.p)
            self.lights = lights

    def trial(self, trial_id, pose_id, pose, cond, seed):
        n = self.node
        n.reset_trial(jittered(pose, pose_id, seed))
        self.set_condition(cond)
        for pipe, ctrl in self.vision.values():
            pipe.reset()
            ctrl.reset()
        bag = None
        if self.a.bag:
            path = self.repo / "data" / "bags" / self.log.out.name / trial_id
            path.parent.mkdir(parents=True, exist_ok=True)
            bag = subprocess.Popen(["ros2", "bag", "record", "-s", "mcap", "-o", str(path), *BAG_TOPICS],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            time.sleep(3)
        try:
            t0 = n.begin_lockstep()
            self.set_degrader(seed=noise_seed(pose_id, seed), effects=json.dumps(image_effects(cond)), t0=t0)
            t = Trial(n, self.vision, self.limits, trial_id)
            return t.run(), t
        finally:
            n.end_lockstep()
            if bag:
                os.killpg(bag.pid, signal.SIGINT)
                bag.wait(timeout=30)

    def run(self):
        a, cfg = self.a, self.repo / "configs"
        self.limits = yaml.safe_load((cfg / "limits.yaml").read_text())
        conds = load_conditions(cfg / "conditions.yaml")
        names = list(conds) if a.conditions == ["all"] else a.conditions
        if unknown := set(names) - set(conds):
            raise SystemExit(f"unknown conditions: {sorted(unknown)}")
        poses = select_poses(a.poses, yaml.safe_load((cfg / "start_poses.yaml").read_text()), a.final)
        done = self.log.done()
        # outer loop = condition, so the lights change as rarely as possible
        jobs = [(f"{self.name}_{c}_{p[1]}_s{s}", c, *p, s) for c, p, s in itertools.product(names, poses, a.seeds)]
        todo = [(i, j) for i, j in enumerate(jobs, 1) if j[0] not in done]
        if not todo:
            return True
        left = 0
        if a.launch:
            left, todo = len(todo[RESTART_EVERY:]), todo[:RESTART_EVERY]
        # the config that produced the results is kept with them
        keep = self.log.out / "config"
        keep.mkdir(exist_ok=True)
        for f in (Path(a.pipeline), *(cfg / f"{x}.yaml" for x in ("limits", "start_poses", "conditions"))):
            shutil.copy(f, keep / f.name)
        (keep / "env_params.yaml").write_text(yaml.safe_dump(self.node.p, sort_keys=False))
        (keep / "command.txt").write_text(" ".join(sys.argv[1:]) + "\n")
        env, vision = versions(self.repo)
        print(f"environment {env}, vision {vision}", flush=True)

        try:
            self.node.wait_ready()
            self.node.reset_trial()   # the first reset after a launch is the least reliable one
        except (TimeoutError, RuntimeError) as e:
            raise SimProblem(f"start: {e}") from e
        for i, (trial_id, c, group, pose_id, pose, seed) in todo:
            try:
                row, t = self.trial(trial_id, pose_id, pose, conds[c], seed)
            except (TimeoutError, RuntimeError) as e:
                raise SimProblem(f"{trial_id}: {e}") from e
            if bad := next((e for _, _, e in t.errors if isinstance(e, (TimeoutError, RuntimeError))), None):
                raise SimProblem(f"{trial_id}: {bad}") from bad
            row.update(trial_id=trial_id, pipeline=self.name, condition=c, pose_set=group, pose_id=pose_id,
                       seed=seed, env_version=env, vision_version=vision)
            self.log.add(row, t.frames)
            print(f"{time.strftime('%T')} [{i}/{len(jobs)}] {trial_id}: " + (f"OK {row['total_time']:.1f} s" if row["success"]
                  else f"FAILED {row['failure_reason']}"), flush=True)
        self.set_condition({})
        self.set_degrader(effects="{}", seed=0, t0=0.0)
        return not left


def summary(path):
    rows = list(csv.DictReader(Path(path).open()))
    ok = [float(r["total_time"]) for r in rows if r["success"] == "1"]
    print(f"\n{len(ok)}/{len(rows)} trials succeeded ({100 * len(ok) / len(rows):.0f} %), "
          f"safety_ok in {sum(r['safety_ok'] == '1' for r in rows)}/{len(rows)}")
    if ok:
        print(f"task time: mean {statistics.mean(ok):.1f} s, min {min(ok):.1f}, max {max(ok):.1f}")
    for r in rows:
        if r["success"] != "1":
            print(f"  {r['trial_id']}: {r['failure_reason']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pipeline", required=True)
    ap.add_argument("--poses", nargs="+", default=["dev"])
    ap.add_argument("--conditions", nargs="+", default=["nominal"])
    ap.add_argument("--seeds", type=parse_seeds, default=[0])
    ap.add_argument("--out", required=True)
    for flag in ("launch", "resume", "bag", "final"):
        ap.add_argument(f"--{flag}", action="store_true")
    a = ap.parse_args()
    repo = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()) or sys.exit("run this inside the repository"))
    log = ExperimentLog(a.out)
    if log.done() and not a.resume:
        raise SystemExit(f"{a.out} already has trials. Use another --out, or --resume.")
    # rclpy's own handlers would stop the clock but not the batch; this way `finally` cleans up
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))
    tries, before = 0, -1
    try:
        while True:
            try:
                if attempt(a, repo):
                    break
            except SimProblem as e:
                tries = tries + 1 if len(log.done()) == before else 1
                before = len(log.done())
                print(f"SIMULATION PROBLEM {e}", flush=True)
                with (log.out / "sim_problems.txt").open("a") as f:
                    f.write(f"{time.strftime('%F %T')} {e}\n")
                if tries == 3:
                    raise SystemExit("3 simulation problems without a finished trial in between: stopping. "
                                     "Continue with --resume.") from e
    finally:
        if (log.out / "trials.csv").exists():
            summary(log.out / "trials.csv")


def attempt(a, repo):
    """Run open trials with one simulation (a new one if --launch). -> True if none are left."""
    sim = runner = None
    # inherited by the simulation too: shared memory large enough for the camera images
    os.environ["FASTRTPS_DEFAULT_PROFILES_FILE"] = os.path.join(
        get_package_share_directory("coop_sim"), "config", "fastdds.xml")
    if a.launch:
        clean_shared_memory()
        with open(Path(a.out) / "sim.log", "w") as f:
            sim = subprocess.Popen(["ros2", "launch", "coop_sim", "sim.launch.py", "gui:=false"],
                                   stdout=f, stderr=f, start_new_session=True)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    try:
        runner = Runner(a, repo)
        return runner.run()
    finally:
        if runner:
            runner.node.close()
        rclpy.try_shutdown()
        if sim:
            os.killpg(sim.pid, signal.SIGINT)
            try:
                sim.wait(timeout=15)
            except subprocess.TimeoutExpired:
                pass
            try:
                os.killpg(sim.pid, signal.SIGKILL)   # whatever is left of the group
            except ProcessLookupError:
                pass
            time.sleep(2)


if __name__ == "__main__":
    main()
