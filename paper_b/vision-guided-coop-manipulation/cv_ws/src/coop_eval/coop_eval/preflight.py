"""Run this before every long batch (a few minutes). Exit code 0 = safe to start.

    ros2 run coop_eval preflight [--allow-untagged]

1 repository   the frozen environment equals its tag, the vision is committed
2 computer     free disk space and memory
3 unit tests   of all packages
4 noise        false alarms in an empty scene must not depend on the seed
5 live image   the simulation delivers exactly the image that the offline evaluation uses
6 trials       oracle and baseline complete a short trial
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import Image

from coop_task.conditions import image_effects, load_conditions
from coop_task.image_degrader import Degrader, noise_seed
from coop_task.logger import versions
from coop_task.run_experiment import Runner, clean_shared_memory
from coop_task.sim_control import load_params
from coop_vision.loader import load_pipeline

LIVE = ("nominal", "dim_1", "noise_2", "blur_3", "hue_+10", "jpeg_10")


def repository(a):
    env, vision = versions(Path("."))
    bad = [x for x in (env, vision) if "modified" in x] + ([env] if "untagged" in env else [])
    return not bad or a.allow_untagged, f"environment {env}, vision {vision}"


def computer(a):
    disk = shutil.disk_usage("/mnt/c" if os.path.ismount("/mnt/c") else ".").free / 1e9
    mem = next(int(x.split()[1]) for x in open("/proc/meminfo") if x.startswith("MemAvailable")) / 1e6
    clean_shared_memory()
    shm = shutil.disk_usage("/dev/shm").free / 1e9
    left = subprocess.run(["pgrep", "-fc", "gz sim"], capture_output=True, text=True).stdout.strip()
    return disk > 5 and mem > 4 and shm > 2 and left == "0", f"{disk:.0f} GB disk, {mem:.1f} GB memory, {shm:.1f} GB shared memory free, {left} simulations running"


def unit_tests(a):
    ok, out = True, []
    for p in ("coop_task", "coop_vision", "coop_eval"):
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "."], cwd=f"cv_ws/src/{p}/test", capture_output=True, text=True)
        ok &= r.returncode == 0
        out.append(f"{p}: {r.stdout.strip().splitlines()[-1]}")
    return ok, "; ".join(out)


def noise(a):
    cam, conds = load_params()["camera"], load_conditions("configs/conditions.yaml")
    img = np.full((cam["height"], cam["width"], 3), 225, np.uint8)
    img[cam["height"] // 2:] = 200
    pipe, rates = load_pipeline("configs/pipelines/baseline.yaml")[1], []
    for pose in ("D1", "D2"):
        for seed in range(3):
            for r in ("/r1", "/r2"):
                d = Degrader(cam, image_effects(conds["noise_2"]), noise_seed(pose, seed), r)
                rates.append(np.mean([pipe.process(d.apply(img, k), "blue", 0).detected for k in range(60)]))
    return max(rates) - min(rates) < 0.35, f"baseline's false alarms in noise_2: {min(rates):.2f} to {max(rates):.2f} over 12 trials"


def live_image(a):
    """Needs its own simulation."""
    with tempfile.TemporaryDirectory() as tmp:
        sim = subprocess.Popen(["ros2", "launch", "coop_sim", "sim.launch.py", "gui:=false"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
        runner, worst = None, {}
        try:
            runner = Runner(argparse.Namespace(out=tmp, pipeline="configs/pipelines/baseline.yaml"), Path("."))
            n, got = runner.node, {"image_raw": {}, "image": {}}
            for k in got:
                n.create_subscription(Image, f"/r1/camera/{k}", lambda m, k=k: got[k].update(
                    {m.header.stamp.sec + m.header.stamp.nanosec * 1e-9: m}), 10)
            n.wait_ready()
            n.reset_trial()
            conds, cam = load_conditions("configs/conditions.yaml"), n.p["camera"]
            for name in LIVE:
                runner.set_condition(conds[name])
                t0, seed = n.now(), noise_seed("D1", 0)
                runner.set_degrader(seed=seed, effects=json.dumps(image_effects(conds[name])), t0=t0)
                n.sleep(0.3)
                for g in got.values():
                    g.clear()
                n.sleep(0.6)
                time.sleep(0.3)
                offline = Degrader(cam, image_effects(conds[name]), seed, "/r1")
                both = sorted(set(got["image"]) & set(got["image_raw"]))[-4:]
                diff = [np.abs(offline.apply(n.bridge.imgmsg_to_cv2(got["image_raw"][t], "bgr8"),
                                             max(0, round((t - t0) * cam["rate"]))).astype(int)
                               - n.bridge.imgmsg_to_cv2(got["image"][t], "bgr8")).max() for t in both]
                worst[name] = int(max(diff)) if len(diff) >= 3 else "too few images"
        finally:
            if runner:
                runner.node.close()
            rclpy.try_shutdown()
            for sig in (signal.SIGINT, signal.SIGKILL):
                try:
                    os.killpg(sim.pid, sig)
                    sim.wait(timeout=15)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    pass
            time.sleep(2)
    return all(v == 0 for v in worst.values()), f"largest pixel difference {worst}"


def trials(a):
    with tempfile.TemporaryDirectory() as tmp:
        for p in ("oracle", "baseline"):
            subprocess.run(["ros2", "run", "coop_task", "run_experiment", "--launch", "--pipeline", f"configs/pipelines/{p}.yaml",
                            "--poses", "D1", "--seeds", "0", "--out", f"{tmp}/{p}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t = pd.concat([pd.read_csv(f) for f in Path(tmp).glob("*/trials.csv")])
    return len(t) == 2 and t.success.all() and t.safety_ok.all(), ", ".join(f"{r.pipeline} {r.total_time} s" for r in t.itertuples())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--allow-untagged", action="store_true", help="only to try out a planned environment change")
    a = ap.parse_args()
    yaml.safe_load(Path("configs/limits.yaml").read_text())   # fails early outside the repository's root
    os.environ["ROS_DOMAIN_ID"], os.environ["GZ_PARTITION"] = "60", "preflight"
    os.environ["FASTRTPS_DEFAULT_PROFILES_FILE"] = os.path.join(get_package_share_directory("coop_sim"), "config", "fastdds.xml")
    good = True
    for check in (repository, computer, unit_tests, noise, live_image, trials):
        try:
            ok, text = check(a)
        except Exception as e:  # noqa: BLE001  a crash is a failed check, the others still run
            ok, text = False, f"{type(e).__name__}: {e}"
        good &= bool(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {check.__name__}: {text}", flush=True)
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()
