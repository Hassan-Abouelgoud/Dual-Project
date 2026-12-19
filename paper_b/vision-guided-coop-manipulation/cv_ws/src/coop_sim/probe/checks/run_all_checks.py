#!/usr/bin/env python3
"""Stage 0, task 0.5: run the suitability checks C1-C10 against the probe world.

Start the probe world first (other terminal):
    ros2 launch <repo>/cv_ws/src/coop_sim/probe/probe.launch.py

Then:
    python3 run_all_checks.py --member "Member 1 (Mohamed)"
    python3 run_all_checks.py --only C1 C2        # just some checks

Writes probe/out/<host>_<time>/ with results.json, frames and report_section.md,
and appends the section to docs/suitability_report.md (unless --no-append).
Checks C8-C10 move the robots and the pipe; restart the world to repeat C1-C7.
"""
import argparse
import datetime as dt
import json
import math
import socket
import subprocess
import sys
import time
import traceback
from pathlib import Path

import cv2
import numpy as np
import rclpy
import yaml

import vision as V
from ros_io import CameraInfo, Image, ProbeNode, gz_light, gz_rtf, gz_set_pose

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent
REPO = PROBE.parents[3]
P = yaml.safe_load((PROBE / "probe_params.yaml").read_text())
W = P["world"]
R1_IMG, R2_IMG = "/robot1/camera/image", "/robot2/camera/image"
R1_SEG, R2_SEG = "/robot1/seg/labels_map", "/robot2/seg/labels_map"
R1_INFO = "/robot1/camera/camera_info"

PASS, FAIL, MANUAL, ERROR = "PASS", "FAIL", "CHECK BY EYE", "ERROR"
BLOCKERS = ("C1", "C3", "C4")  # decision gate in stage_00


class Ctx:
    """State shared between checks (frames grabbed once, reused)."""
    def __init__(self, node, out):
        self.node, self.out = node, out
        self.rgb = self.labels = None

    def save(self, name, img):
        cv2.imwrite(str(self.out / name), img)
        return name

    def grab_r1(self):
        if self.rgb is None:
            self.rgb, _ = self.node.image(R1_IMG, timeout=15)
            lab, _ = self.node.image(R1_SEG, timeout=10, encoding="passthrough")
            if lab is not None:
                self.labels, self.label_note = V.labels_to_2d(lab)
        return self.rgb, self.labels


def res(status, measured, notes=""):
    return {"status": status, "measured": measured, "notes": notes}


# ------------------------------------------------------------------ checks
def c1_colors(c):
    rgb, labels = c.grab_r1()
    if rgb is None:
        return res(FAIL, "no image on " + R1_IMG)
    c.save("c1_rgb.png", rgb)
    L = P["labels"]
    if labels is not None and (labels == L["stripe"]).any() and (labels == L["rim"]).any():
        blue_mask, red_mask, src = labels == L["stripe"], labels == L["rim"], "segmentation mask"
    else:
        bm, rm = V.paper_masks(rgb)
        blue_mask, red_mask, src = V.largest_blob(bm), V.largest_blob(rm), "paper HSV mask (no segmentation)"
    b, r = V.hsv_in_mask(rgb, blue_mask), V.hsv_in_mask(rgb, red_mask)
    if b["n"] == 0 or r["n"] == 0:
        return res(FAIL, f"blue px={b['n']}, red px={r['n']}", "cue not visible; check camera pose")
    ok = V.blue_ok(b["h"]) and V.red_ok(r["h"])
    sv = all(d["s"] >= V.PAPER_S_MIN and d["v"] >= V.PAPER_V_MIN for d in (b, r))
    m = (f"blue H={b['h']} S={b['s']:.0f} V={b['v']:.0f} ({b['n']} px); "
         f"red H={r['h']} S={r['s']:.0f} V={r['v']:.0f} ({r['n']} px)")
    notes = f"pixels from {src}; paper's S,V>=80 {'met' if sv else 'NOT met'}"
    return res(PASS if ok else FAIL, m, notes)


def c2_rate(c):
    rec = c.node.record([R1_IMG], 10.0)[R1_IMG]
    if len(rec) < 3:
        return res(FAIL, f"{len(rec)} frames in 10 s")
    wall = (len(rec) - 1) / (rec[-1][0] - rec[0][0])
    span = rec[-1][1] - rec[0][1]
    sim = (len(rec) - 1) / span if span > 0 else float("nan")
    expected = span * P["image"]["rate_hz"] + 1
    drop = max(0.0, 1 - len(rec) / expected) if span > 0 else 1.0
    ok = 14.0 <= sim <= 16.0 and drop < 0.05
    return res(PASS if ok else FAIL,
               f"{sim:.2f} Hz sim time, {wall:.2f} Hz wall clock, {drop*100:.1f}% frames dropped",
               "R5: sim-time rate is what counts; wall rate = sim rate x real-time factor")


def c3_two_cameras(c):
    topics = [R1_IMG, R2_IMG, R1_SEG, R2_SEG]
    for t in topics:  # subscribe so all four cameras render and get bridged
        c.node.watch(t, Image)
    c.node.spin_for(3.0)
    secs = 20.0
    rec = c.node.record(topics, secs)
    got = {t: len(v) for t, v in rec.items()}
    frames = ", ".join(f"{t.split('/')[1]}{'/seg' if 'seg' in t else '/rgb'}={n}" for t, n in got.items())
    if min(got.values()) < 3:
        return res(FAIL, f"frames in {secs:.0f} s: {frames}", "a camera delivers (almost) no images")
    # Sustained RTF: sim time passed / wall time passed, from the image stamps while
    # all four streams are received. The gz stats value is a noisy snapshot.
    rtf = min((v[-1][1] - v[0][1]) / (v[-1][0] - v[0][0]) for v in rec.values())
    _, samples = gz_rtf(W)
    return res(PASS if rtf >= 0.5 else FAIL,
               f"sustained RTF {rtf:.2f} over {secs:.0f} s; frames: {frames}",
               "2 RGB + 2 segmentation cameras at 1280x720, 15 Hz, all bridged; gz stats snapshots "
               + ", ".join(f"{s:.2f}" for s in samples))


def c4_true_poses(c):
    found = {}
    for n in ("pipe", "robot1", "robot2"):
        p, src = c.node.pose(n, W)
        found[n] = (p, src)
    missing = [n for n, (p, _) in found.items() if p is None]
    if missing:
        return res(FAIL, f"missing: {missing}")
    srcs = {s for _, s in found.values()}
    stamped = all(p[4] for p, _ in found.values())
    m = "; ".join(f"{n} ({p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f}) yaw {math.degrees(p[3]):.1f} deg"
                  + (f" t={p[4]:.2f}s" if p[4] else "") for n, (p, _) in found.items())
    if srcs == {"ros"} and stamped:
        return res(PASS, m, "PosePublisher system per model, /model/<name>/pose bridged to tf2_msgs/TFMessage, sim-time stamps")
    return res(FAIL, m, f"source: {srcs}; poses readable only through the gz CLI, not in ROS 2 with stamps. "
                        "Check the PosePublisher plugins and the /model/<name>/pose bridge entries")


def c5_true_masks(c):
    rgb, labels = c.grab_r1()
    if labels is None:
        return res(FAIL, "no message on " + R1_SEG,
                   "not a blocker: IoU dropped, centroid error from projected positions")
    counts = V.label_counts(labels)
    L = P["labels"]
    want = {"stripe": L["stripe"], "rim": L["rim"]}
    have = {k: counts.get(v, 0) for k, v in want.items()}
    col, _ = c.node.image("/robot1/seg/colored_map", timeout=5)
    if col is not None:
        c.save("c5_colored_map.png", col)
    vis = cv2.applyColorMap((labels.astype(np.float32) * (255.0 / max(1, labels.max()))).astype(np.uint8),
                            cv2.COLORMAP_JET)
    c.save("c5_labels_scaled.png", vis)
    ok = all(v > 0 for v in have.values())
    return res(PASS if ok else FAIL,
               f"label pixel counts {counts}; stripe={have['stripe']} px, rim={have['rim']} px",
               c.label_note)


def c6_intrinsics(c):
    from image_geometry import PinholeCameraModel
    info = c.node.wait_msg(R1_INFO, CameraInfo, timeout=10)
    if info is None:
        return res(FAIL, "no camera_info on " + R1_INFO)
    cam = PinholeCameraModel()
    cam.from_camera_info(info) if hasattr(cam, "from_camera_info") else cam.fromCameraInfo(info)
    K = np.array(info.k).reshape(3, 3)
    fx_exp = V.expected_fx(P["image"]["width"], P["image"]["hfov"])
    p, _ = c.node.pose("robot1", W)
    if p is None:
        return res(FAIL, f"K ok? fx={K[0,0]:.1f} (expected {fx_exp:.1f}); no robot1 pose to project with")
    t, R = V.camera_pose_world((p[0], p[1], p[3]), P["camera_in_robot"])
    pipe, _ = c.node.pose("pipe", W)
    px_, py_, pz_ = (pipe[0], pipe[1], pipe[2]) if pipe else (0.0, 0.0, P["pipe"]["z"])
    near_end = py_ - (P["pipe"]["length"] / 2 + P["pipe"]["rim_thickness"] / 2)  # robot1 sees the -y end
    p_opt = V.world_to_optical((px_, near_end, pz_), t, R)
    project = getattr(cam, "project_3d_to_pixel", None) or cam.project3dToPixel
    proj = project(tuple(p_opt))
    u, v = int(round(proj[0])), int(round(proj[1]))
    rgb, labels = c.grab_r1()
    if labels is not None and (labels == P["labels"]["rim"]).any():
        target = cv2.dilate((labels == P["labels"]["rim"]).astype(np.uint8), np.ones((11, 11), np.uint8))
        tsrc = "rim label mask (+5 px)"
    else:
        _, red = V.paper_masks(rgb)
        target = cv2.dilate(V.largest_blob(red), np.ones((11, 11), np.uint8))
        tsrc = "red HSV mask (+5 px)"
    inside = 0 <= u < target.shape[1] and 0 <= v < target.shape[0] and target[v, u] > 0
    if rgb is not None:
        vis = rgb.copy()
        cv2.drawMarker(vis, (u, v), (0, 255, 0), cv2.MARKER_CROSS, 40, 2)
        c.save("c6_projection.png", vis)
    fx_ok = abs(K[0, 0] - fx_exp) / fx_exp < 0.02
    return res(PASS if inside and fx_ok else FAIL,
               f"fx={K[0,0]:.1f} (expected {fx_exp:.1f} from HFOV), cx={K[0,2]:.1f}, cy={K[1,2]:.1f}; "
               f"rim centre projects to ({u}, {v}), {'on' if inside else 'NOT on'} the {tsrc}",
               "image_geometry.PinholeCameraModel; see c6_projection.png")


def c7_lighting(c):
    before, _ = c.node.image(R1_IMG, timeout=10)
    if before is None:
        return res(FAIL, "no image")
    v0 = V.mean_v(before)
    ok_call, out = gz_light(W, "sun", diffuse=0.15, specular=0.05, intensity=0.2)
    t_call = time.monotonic()
    c.node.spin_for(2.0)
    after, _ = c.node.image(R1_IMG, timeout=10, newer_than=t_call + 1.0)
    gz_light(W, "sun", diffuse=0.8, specular=0.2, intensity=1.0)  # restore
    c.node.spin_for(2.0)
    restored, _ = c.node.image(R1_IMG, timeout=10, newer_than=time.monotonic())
    if after is None:
        return res(FAIL, f"service ok={ok_call}; no image after the change")
    v1 = V.mean_v(after)
    v2 = V.mean_v(restored) if restored is not None else float("nan")
    c.save("c7_before.png", before)
    c.save("c7_dimmed.png", after)
    ok = ok_call and (v0 - v1) >= 10
    return res(PASS if ok else FAIL,
               f"mean V {v0:.1f} -> {v1:.1f} (dimmed) -> {v2:.1f} (restored); service ok={ok_call}",
               "the scene's ambient light stays on, so the image never goes fully dark")


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def c8_attach(c):
    n = c.node
    n.empty("/robot1/detach")
    n.spin_for(1.5)
    r0, _ = n.pose("robot1", W)
    p0, _ = n.pose("pipe", W)
    n.empty("/robot1/attach")
    n.spin_for(1.0)
    n.drive("robot1", vx=-0.1, until=lambda: _dist(n.pose("robot1", W)[0], r0) >= 0.2, timeout=40)
    n.spin_for(1.0)
    r1, _ = n.pose("robot1", W)
    p1, _ = n.pose("pipe", W)
    d_robot_a, d_pipe_a = _dist(r1, r0), _dist(p1, p0)
    n.empty("/robot1/detach")
    n.spin_for(1.5)
    p1b, _ = n.pose("pipe", W)
    n.drive("robot1", vx=-0.1, until=lambda: _dist(n.pose("robot1", W)[0], r1) >= 0.2, timeout=40)
    n.spin_for(1.0)
    r2, _ = n.pose("robot1", W)
    p2, _ = n.pose("pipe", W)
    d_robot_d, d_pipe_d = _dist(r2, r1), _dist(p2, p1b)
    follows = d_robot_a > 0.15 and abs(d_pipe_a - d_robot_a) < 0.03
    stays = d_robot_d > 0.15 and d_pipe_d < 0.02
    return res(PASS if follows and stays else FAIL,
               f"attached: robot moved {d_robot_a*100:.1f} cm, pipe {d_pipe_a*100:.1f} cm; "
               f"detached: robot moved {d_robot_d*100:.1f} cm, pipe {d_pipe_d*100:.1f} cm",
               "pipe rests on the support box, so 'drops' shows as 'stays behind'. "
               "Only robot1 has the joint (two joints on one pipe = closed chain, README risk table)")


def c9_sideways(c):
    n = c.node
    r0, _ = n.pose("robot2", W)
    yaw0 = r0[3]

    def lateral(p):
        dx, dy = p[0] - r0[0], p[1] - r0[1]
        return -math.sin(yaw0) * dx + math.cos(yaw0) * dy, math.cos(yaw0) * dx + math.sin(yaw0) * dy

    n.drive("robot2", vy=0.1, until=lambda: abs(lateral(n.pose("robot2", W)[0])[0]) >= 0.3, timeout=40)
    n.spin_for(1.0)
    r1, _ = n.pose("robot2", W)
    lat, fwd = lateral(r1)
    dyaw = math.degrees(math.atan2(math.sin(r1[3] - yaw0), math.cos(r1[3] - yaw0)))
    ok = lat >= 0.25 and abs(fwd) < 0.02 and abs(dyaw) < 1.0
    return res(PASS if ok else FAIL,
               f"sideways {lat*100:.1f} cm, forward drift {fwd*100:.1f} cm, yaw change {dyaw:.2f} deg",
               "VelocityControl, linear.y = 0.1 m/s in the robot frame")


def c10_reset(c):
    n = c.node
    targets = {k: (v["x"], v["y"], P["robot_base_z"], v["yaw"]) for k, v in P["robots"].items()}
    targets["pipe"] = (0.0, 0.0, P["pipe"]["z"], 0.0)
    calls = {k: gz_set_pose(W, k, *t)[0] for k, t in targets.items()}
    n.spin_for(2.0)
    errs = {}
    for k, t in targets.items():
        p, _ = n.pose(k, W)
        errs[k] = (_dist(p, t), abs(math.degrees(math.atan2(math.sin(p[3] - t[3]), math.cos(p[3] - t[3])))))
    ok = all(calls.values()) and all(e[0] < 0.02 and e[1] < 2.0 for e in errs.values())
    return res(PASS if ok else FAIL,
               "; ".join(f"{k}: {e[0]*100:.1f} cm, {e[1]:.1f} deg off" for k, e in errs.items())
               + f"; service ok={calls}",
               "/world/probe/set_pose (UserCommands system)")


CHECKS = [
    ("C1", "Colors", c1_colors), ("C2", "Camera rate", c2_rate),
    ("C3", "Two cameras at once", c3_two_cameras), ("C4", "True poses", c4_true_poses),
    ("C5", "True masks", c5_true_masks), ("C6", "Camera intrinsics", c6_intrinsics),
    ("C7", "Lighting control", c7_lighting), ("C8", "Attach/detach", c8_attach),
    ("C9", "Sideways motion", c9_sideways), ("C10", "Reset", c10_reset),
]


# ------------------------------------------------------------------ report
def specs():
    try:
        out = subprocess.run(["bash", str(HERE / "collect_specs.sh")], capture_output=True,
                             text=True, timeout=30).stdout
        return dict(line.split(": ", 1) for line in out.strip().splitlines() if ": " in line)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def verdict(results):
    failed = [k for k, r in results.items() if r["status"] != PASS]
    blocking = [k for k in failed if k in BLOCKERS]
    if blocking:
        return "NO-GO", f"{', '.join(blocking)} failed: stop and discuss another simulator with the TA unless a workaround is written below."
    if failed:
        return "GO (with workarounds)", f"{', '.join(failed)} need a written workaround below (not blockers)."
    if len(results) < len(CHECKS):
        return "GO (partial run)", f"{len(results)} of {len(CHECKS)} checks run, all pass; run the rest before signing off."
    return "GO", "all ten capabilities pass on this laptop."


def section(member, sp, results, outdir):
    v, why = verdict(results)
    rows = "\n".join(f"| {k} | {name} | {results[k]['status']} | {results[k]['measured']} | {results[k]['notes']} |"
                     for k, name, _ in CHECKS if k in results)
    spec_lines = "\n".join(f"| {k} | {val} |" for k, val in sp.items())
    return f"""
## Laptop: {member} ({socket.gethostname()}), {dt.datetime.now():%Y-%m-%d %H:%M}

| Item | Value |
|------|-------|
{spec_lines}

| # | Capability | Result | Measured | Notes |
|---|------------|--------|----------|-------|
{rows}

**This laptop: {v}.** {why}

Raw output: `{outdir.relative_to(REPO)}`
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--member", required=True, help='e.g. "Member 1 (Mohamed)"')
    ap.add_argument("--only", nargs="*", help="run only these checks, e.g. C1 C5")
    ap.add_argument("--no-append", action="store_true", help="do not append to docs/suitability_report.md")
    a = ap.parse_args()

    out = PROBE / "out" / f"{socket.gethostname()}_{dt.datetime.now():%Y%m%d_%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    rclpy.init()
    node = ProbeNode()
    ctx = Ctx(node, out)
    print("Waiting for the probe world (robot1 camera)...")
    if node.wait_msg(R1_IMG, Image, timeout=60) is None:
        print("No image on", R1_IMG, "- is probe.launch.py running?")
        return 2

    results = {}
    for key, name, fn in CHECKS:
        if a.only and key not in [o.upper() for o in a.only]:
            continue
        print(f"[{key}] {name} ...", flush=True)
        try:
            results[key] = fn(ctx)
        except Exception as e:  # noqa: BLE001
            results[key] = res(ERROR, f"{type(e).__name__}: {e}", traceback.format_exc(limit=2).replace("\n", " "))
        print(f"    {results[key]['status']}: {results[key]['measured']}")

    sp = specs()
    (out / "results.json").write_text(json.dumps({"member": a.member, "specs": sp, "results": results}, indent=2))
    sec = section(a.member, sp, results, out)
    (out / "report_section.md").write_text(sec)
    if not a.no_append:
        rep = REPO / "docs" / "suitability_report.md"
        with rep.open("a") as f:
            f.write(sec)
        print("Appended to", rep)
    v, why = verdict(results)
    print(f"\n{v}: {why}\nOutput in {out}")
    node.destroy_node()
    rclpy.shutdown()
    return 0 if v != "NO-GO" else 1


if __name__ == "__main__":
    sys.exit(main())
