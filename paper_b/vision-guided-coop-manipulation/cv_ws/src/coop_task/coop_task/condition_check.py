"""Stage 2 check: every condition visibly changes the image, `nominal` adds only the camera's own noise.

    ros2 launch coop_sim sim.launch.py gui:=false
    ros2 run coop_task condition_check --out results/2_condition_check

Robot 1 stands at the paper's nominal start (blue stripe) and then close to the red rim.
Writes results.json and one contact sheet per view.
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
import rclpy
from rcl_interfaces.srv import SetParameters
from sensor_msgs.msg import Image

from coop_task.conditions import image_effects, load_conditions
from coop_task.env_check import Checker, cue
from coop_task.logger import git
from coop_task.run_experiment import Runner

RAW = "/r1/camera/image_raw"


class ConditionChecker(Checker):
    """Uses the runner's own condition code, so exactly what a trial does is tested."""
    set_condition, set_degrader = Runner.set_condition, Runner.set_degrader

    def __init__(self, out):
        super().__init__(out)
        self.node, self.lights = self, None
        self.degrader = {r: self.create_client(SetParameters, f"/{r}/image_degrader/set_parameters")
                         for r in ("r1", "r2")}
        self.create_subscription(Image, RAW, self._raw, 10)
        self.raw = {}

    def _raw(self, m):
        self.raw[(m.header.stamp.sec, m.header.stamp.nanosec)] = m
        for k in list(self.raw)[:-30]:
            del self.raw[k]

    def pair(self):
        """Degraded frame and the raw frame with the same stamp."""
        self.frame("/r1/camera/image")
        _, m = self.msgs["/r1/camera/image"]
        raw = self.raw[(m.header.stamp.sec, m.header.stamp.nanosec)]
        return self.bridge.imgmsg_to_cv2(m, "bgr8"), self.bridge.imgmsg_to_cv2(raw, "bgr8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default="configs/conditions.yaml")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    conds = load_conditions(a.config)
    rclpy.init()
    c, results, ok = ConditionChecker(out), {}, True
    try:
        c.wait_ready()
        start = c.p["start_pose"]
        near = {"r1": {"x": -0.95, "y": -0.28, "yaw": math.atan2(0.28, 0.35)}, "r2": start["r2"]}
        for view, pose, value in (("blue", start, c.p["labels"]["blue_left"]), ("red", near, c.p["labels"]["red_left"])):
            c.set_condition({})
            c.reset_trial(pose)
            tiles, base = [], None
            for name, cond in conds.items():
                c.set_condition(cond)
                c.set_degrader(seed=0, t0=c.now(), effects=json.dumps(image_effects(cond)))
                c.sleep(0.5)
                img, raw = c.pair()
                lab = c.frame("/r1/seg/labels_map", "passthrough")[:, :, 0]
                if base is None:
                    base = raw.copy()   # nominal, no noise at all
                q = cue(img, lab, value)
                # change of the image, with the pixel noise averaged out, and of its sharpness/noise
                small = [cv2.resize(i, (160, 90), interpolation=cv2.INTER_AREA).astype(float) for i in (img, base)]
                r = {"mean_change": round(float(np.abs(img.astype(float) - base).mean()), 2),
                     "mean_change_smoothed": round(float(np.abs(small[0] - small[1]).mean()), 2),
                     "cue_hsv": q["hsv"],
                     "cue_passes_paper_SV80": round(float((cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[lab == value][:, 1:] >= 80)
                                                          .all(axis=1).mean()), 3)}
                near = cv2.dilate((lab == value).astype(np.uint8), np.ones((41, 41))) > 0
                r["change_near_cue"] = round(float(np.abs(img.astype(float) - base)[near].mean()), 2)
                want = 255 * c.p["camera"]["noise_std"] * math.sqrt(2 / math.pi)   # mean |noise|
                if name == "nominal":
                    r["ok"] = abs(r["mean_change"] - want) < 0.3 and r["mean_change_smoothed"] < 0.6
                else:
                    r["ok"] = r["change_near_cue"] > 2 * want
                ok &= r["ok"]
                results[f"{view}/{name}"] = r
                print(f"{'PASS' if r['ok'] else 'FAIL'}  {view}/{name}: {json.dumps(r)}", flush=True)
                tile = cv2.resize(img, (427, 240), interpolation=cv2.INTER_AREA)
                cv2.putText(tile, name, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
                cv2.putText(tile, name, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                tiles.append(tile)
            tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 5)
            sheet = np.vstack([np.hstack(tiles[i:i + 5]) for i in range(0, len(tiles), 5)])
            cv2.imwrite(str(out / f"conditions_{view}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
        c.set_condition({})
        c.set_degrader(seed=0, t0=0.0, effects="{}")
    finally:
        (out / "results.json").write_text(json.dumps(results, indent=2))
        (out / "conditions.yaml").write_text(Path(a.config).read_text())
        c.close()
        rclpy.shutdown()
    print("commit", git("rev-parse", "--short", "HEAD", cwd=Path(a.config).resolve().parent))
    return 0 if ok and results else 1
