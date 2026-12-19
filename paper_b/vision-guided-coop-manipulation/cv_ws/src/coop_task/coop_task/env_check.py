"""Stage 1 acceptance checks ("Done when" list). Start the simulation first, then:

    ros2 run coop_task env_check --out <folder>       # all checks
    ros2 run coop_task env_check --only drift reset

Saves camera frames and results.json in the output folder.
"""
import argparse
import json
import math
import time
import traceback
from pathlib import Path

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from sensor_msgs.msg import CameraInfo, Image

from coop_task.sim_control import ROBOTS, SimControl


class Checker(SimControl):
    def __init__(self, out):
        super().__init__("env_check")
        self.out, self.bridge, self.msgs, self.stamps = out, CvBridge(), {}, {}
        for r in ROBOTS:
            for t, typ in (("camera/image", Image), ("seg/labels_map", Image), ("camera/camera_info", CameraInfo)):
                topic = f"/{r}/{t}"
                self.stamps[topic] = []
                self.create_subscription(typ, topic, lambda m, t=topic: self._on(t, m), 10)  # reliable (D5)

    def _on(self, topic, msg):
        s = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        self.msgs[topic] = (s, msg)
        self.stamps[topic].append((time.monotonic(), s))

    def frame(self, topic, encoding="bgr8"):
        """First frame rendered after this call."""
        t0, end = self.now(), time.monotonic() + 20
        while time.monotonic() < end:
            got = self.msgs.get(topic)
            if got and got[0] > t0:
                return self.bridge.imgmsg_to_cv2(got[1], encoding)
            time.sleep(0.005)
        raise TimeoutError(f"no new image on {topic}")

    def views(self, robot, tag):
        rgb = self.frame(f"/{robot}/camera/image")
        lab = self.frame(f"/{robot}/seg/labels_map", "passthrough")[:, :, 0]
        cv2.imwrite(str(self.out / f"{tag}_{robot}_rgb.png"), rgb)
        cv2.imwrite(str(self.out / f"{tag}_{robot}_labels.png"), (lab * 40).astype(np.uint8))
        return rgb, lab


def cue(rgb, lab, value):
    m = lab == value
    if not m.any():
        return {"px": 0}
    ys, xs = np.nonzero(m)
    h, s, v = np.median(cv2.cvtColor(rgb, cv2.COLOR_BGR2HSV)[m], axis=0)
    return {"px": int(m.sum()), "cx": round(float(xs.mean()), 1), "cy": round(float(ys.mean()), 1),
            "hsv": [float(h), float(s), float(v)]}


def check_topics(c):
    """Cameras run at 15 Hz (sim time) without losses; real-time factor holds."""
    for v in c.stamps.values():
        v.clear()
    c.sleep(8)
    res, ok = {}, True
    for t, v in c.stamps.items():
        hz = (len(v) - 1) / (v[-1][1] - v[0][1])
        rtf = (v[-1][1] - v[0][1]) / (v[-1][0] - v[0][0])
        res[t] = {"hz_sim": round(hz, 2), "rtf": round(rtf, 2)}
        ok &= abs(hz - 15) < 0.3
    return ok, res


def check_views(c):
    """Blue band visible from the start pose, red rim during the approach, labels present (Fig. 4)."""
    L, out = c.p["labels"], {}
    c.reset_trial()
    for r, side in (("r1", "left"), ("r2", "right")):
        out[f"start_{r}_blue"] = cue(*c.views(r, "start"), L[f"blue_{side}"])
    # camera noise: difference of two frames of a still scene (mid-grey pixels, no clipping)
    f1, f2 = (c.frame("/r1/camera/image").astype(float) for _ in range(2))
    mid = (f1 > 40) & (f1 < 215)
    noise = float((f1 - f2)[mid].std() / math.sqrt(2))
    # Outside the pipe's end, after the blue band left the image (start of Phase 2, Fig. 4c)
    side_shift = {"r1": -0.83, "r2": 0.83}
    pose = {r: dict(c.p["start_pose"][r]) for r in ROBOTS}
    for r in ROBOTS:
        pose[r]["x"] += side_shift[r]
    c.reset_trial(pose)
    for r, side in (("r1", "left"), ("r2", "right")):
        out[f"phase2_{r}_red"] = cue(*c.views(r, "phase2"), L[f"red_{side}"])
    # turned towards the rim (Fig. 4d)
    for r, sign in (("r1", 1), ("r2", -1)):
        pose[r]["yaw"] = math.atan2(-pose[r]["y"], sign * -0.6 - pose[r]["x"])
    c.reset_trial(pose)
    for r, side in (("r1", "left"), ("r2", "right")):
        out[f"turned_{r}_red"] = cue(*c.views(r, "turned"), L[f"red_{side}"])
    ok = (all(v["px"] > 200 for v in out.values())
          and all(100 <= out[f"start_{r}_blue"]["hsv"][0] <= 125 for r in ROBOTS)
          and all((h := out[f"{p}_{r}_red"]["hsv"])[0] <= 10 or h[0] >= 170
                  for p in ("phase2", "turned") for r in ROBOTS)
          and all(v["hsv"][1] >= 80 and v["hsv"][2] >= 80 for v in out.values()))
    want = 255 * c.p["camera"]["noise_std"]
    out["noise_std"] = {"measured": round(noise, 2), "expected": round(want, 2)}
    return ok and abs(noise - want) < 0.4, out


def check_separate(c):
    """Commanding one robot (base, arm, gripper) never moves the other."""
    c.reset_trial()
    out, ok = {}, True
    for r, o in (("r1", "r2"), ("r2", "r1")):
        p0, q0, g0 = c.pose(o), c.arm_angles(o), c.finger_gap(o)
        a0 = c.pose(r)
        c.drive(r, vx=0.0, vy=0.1)
        c.sleep(2)
        c.stop(r)
        c.sleep(0.3)
        a1 = c.pose(r)
        c.drive(r, wz=0.3)
        c.sleep(2)
        c.stop(r)
        c.sleep(0.3)
        a2 = c.pose(r)
        c.move_arm("above", (r,))
        c.gripper("grip", (r,))
        gap = c.finger_gap(r)
        c.gripper("open", (r,))
        moved = math.dist(a0[:2], a1[:2])
        turned = a2[3] - a1[3]
        other = max(math.dist(p0[:2], c.pose(o)[:2]), abs(p0[3] - c.pose(o)[3]),
                    *(abs(a - b) for a, b in zip(q0, c.arm_angles(o))), abs(g0 - c.finger_gap(o)))
        want_gap = c.p["robot"]["max_gap"] * 0.4
        out[r] = {"sideways_m": round(moved, 3), "yaw_during_sideways": round(a1[3] - a0[3], 4),
                  "turned_rad": round(turned, 3), "closed_gap_m": round(gap, 4),
                  "other_robot_max_change": round(other, 5)}
        ok &= (abs(moved - 0.2) < 0.03 and abs(a1[3] - a0[3]) < 0.01 and abs(turned - 0.6) < 0.08
               and abs(gap - want_gap) < 0.003 and other < 0.001)
    return ok, out


def grasp_start(c, stop=0.14, oblique=0.0):
    """Base poses with the camera `stop` metres from the rims, `oblique` rad off the pipe axis."""
    d, pose = stop + c.p["camera"]["x"], {}
    for r, sx in (("r1", -1), ("r2", 1)):
        heading = oblique if sx < 0 else math.pi - oblique
        pose[r] = {"x": sx * 0.6 - d * math.cos(heading), "y": -d * math.sin(heading), "yaw": heading}
    return pose


def check_grasp(c, oblique=0.0):
    """Grip, attach, lift, carry 1 m sideways: no fall, no jitter. Then release."""
    c.reset_trial(grasp_start(c, oblique=oblique))
    z0 = c.pose("cylinder")[2]
    c.move_arm("above")
    c.move_arm_vertical("grasp")
    p_before = c.pose("cylinder")
    c.gripper("grip", wait=2.0)
    p_closed = c.pose("cylinder")
    c.attach()
    c.sleep(0.5)
    p_att = c.pose("cylinder")
    c.move_arm_vertical("lift")
    c.sleep(1.0)
    p_lift = c.pose("cylinder")

    def record(seconds):
        rows, end = [], c.now() + seconds
        while c.now() < end:
            q = c.poses["cylinder"][1].rotation
            pitch = math.asin(max(-1, min(1, 2 * (q.w * q.y - q.z * q.x))))
            rows.append((*c.pose("cylinder")[:3], pitch))
            c.sleep(0.02)
        return np.array(rows)

    hold = record(3)
    for r in ROBOTS:  # same world velocity (0, -0.1) for both, in each robot's own frame
        yaw = c.pose(r)[3]
        c.drive(r, vx=-0.1 * math.sin(yaw), vy=-0.1 * math.cos(yaw))
    carry = record(10)
    c.stop()
    c.sleep(1)
    p_end = c.pose("cylinder")
    c.views("r1", f"lifted_{round(math.degrees(oblique))}deg")
    c.gripper("release")
    c.detach()
    c.sleep(1.5)
    p_rel = c.pose("cylinder")
    out = {"moved_by_arm_mm": round(1000 * math.dist(p_before[:3], (0, 0, z0)), 2),
           "moved_by_closing_mm": round(1000 * math.dist(p_before[:3], p_closed[:3]), 2),
           "jump_at_attach_mm": round(1000 * math.dist(p_att[:3], p_closed[:3]), 2),
           "lift_mm": round(1000 * (p_lift[2] - z0), 1),
           "hold_jitter_mm": round(1000 * float(hold[:, :3].std(0).max()), 3),
           "carry_z_range_mm": round(1000 * float(np.ptp(carry[:, 2])), 2),
           "max_pitch_deg": round(math.degrees(float(np.abs(np.r_[hold[:, 3], carry[:, 3]]).max())), 2),
           "carried_m": round(p_lift[1] - p_end[1], 3), "yaw_change_deg": round(math.degrees(p_end[3] - p_lift[3]), 2),
           "z_after_release_m": round(p_rel[2], 3)}
    ok = (abs(out["lift_mm"] - 100) < 10 and out["hold_jitter_mm"] < 1 and out["carry_z_range_mm"] < 10
          and out["jump_at_attach_mm"] < 3 and abs(out["carried_m"] - 1.0) < 0.05
          and abs(out["yaw_change_deg"]) < 2 and out["z_after_release_m"] < 0.1)
    return ok, out


def check_grasp_oblique(c):
    """Same with the robots 30 and 42 degrees off the pipe axis (Fig. 6; 42 is the nominal layout's)."""
    res = {deg: check_grasp(c, math.radians(deg)) for deg in (30, 42)}
    return all(ok for ok, _ in res.values()), {f"{d}deg": {"ok": bool(ok), **o} for d, (ok, o) in res.items()}


def check_drift(c):
    """The untouched cylinder stays on the box for 20 s."""
    c.reset_trial()
    p0 = c.pose("cylinder")
    c.sleep(20)
    p1 = c.pose("cylinder")
    mm = 1000 * math.dist(p0[:3], p1[:3])
    return mm < 1, {"after_reset": [round(v, 5) for v in p0], "moved_mm_in_20s": round(mm, 3)}


def check_reset(c, n=20):
    """n resets from disturbed states end at the same poses within 1 mm."""
    rows = []
    for i in range(n):
        for k, r in enumerate(ROBOTS):  # leave a different mess every time
            c.drive(r, vx=-0.1, vy=0.05 * (i % 3 - 1), wz=0.2 * (k - 0.5))
        c.gripper("grip" if i % 2 else 0.2, wait=0.5)
        if i % 2 == 0:
            c.attach()
        c.sleep(0.5)
        if i % 4 == 0:
            c.detach()  # drop it while it moves
        c.reset_trial()
        rows.append([c.pose(m) for m in ("cylinder", *ROBOTS)])
    a = np.array(rows)
    s = c.p["start_pose"]
    want = np.array([(0, 0, c.p["cylinder"]["z"], 0)] + [(s[r]["x"], s[r]["y"], 0, s[r]["yaw"]) for r in ROBOTS])
    err = np.linalg.norm(a[:, :, :3] - want[None, :, :3], axis=2).max(0) * 1000
    spread = np.ptp(a[:, :, :3], axis=0).max(1) * 1000
    yaw = np.degrees(np.abs(a[:, :, 3] - want[None, :, 3])).max(0)
    names = ("cylinder", *ROBOTS)
    out = {"resets": n, "max_error_mm": dict(zip(names, err.round(3).tolist())),
           "spread_mm": dict(zip(names, spread.round(3).tolist())),
           "max_yaw_error_deg": dict(zip(names, yaw.round(3).tolist()))}
    return bool(err.max() < 1 and yaw.max() < 0.2), out


CHECKS = {"topics": check_topics, "views": check_views, "separate": check_separate, "drift": check_drift,
          "grasp": check_grasp, "grasp_oblique": check_grasp_oblique, "reset": check_reset}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="env_check_out")
    ap.add_argument("--only", nargs="*", choices=CHECKS)
    a = ap.parse_args()
    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    rclpy.init()
    c, results = Checker(out), {}
    try:
        c.wait_ready()
        for name in a.only or CHECKS:
            try:
                ok, data = CHECKS[name](c)
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                ok, data = False, {"error": repr(e)}
            results[name] = {"pass": bool(ok), **data}
            print(f"{'PASS' if ok else 'FAIL'}  {name}: {json.dumps(data)}", flush=True)
    finally:
        (out / "results.json").write_text(json.dumps(results, indent=2))
        c.close()
        rclpy.shutdown()
    return 0 if results and all(r["pass"] for r in results.values()) else 1
