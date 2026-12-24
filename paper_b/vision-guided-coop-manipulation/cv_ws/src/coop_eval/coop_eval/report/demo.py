"""Demo video (plan 12.3): baseline and improved side by side, same start and seed.

    python3 -m coop_eval.report.demo [--demo results/12_demo] [--bags data/bags]   # -> results/12_demo/demo.mp4

Needs the bags of four trials, recorded with
    ros2 run coop_task run_experiment --launch --bag --final --pipeline configs/pipelines/<p>.yaml \\
        --poses T6 --conditions nominal --seeds 0 --out results/12_demo/<p>_T6_nominal
    ... --poses fixed --conditions dim_2 ... --out results/12_demo/<p>_fixed_dim_2
for <p> = baseline and improved. Each panel shows both robots' camera views with the pipeline's mask, contour,
centroid and the +-30 px band (debug_view.draw), a top view of the scene drawn from the true poses, the phase and
the sim time. The mask is recomputed from the recorded image with the trial's own pipeline config; the phase comes
from the trial's frame log. Uses only recorded data: nothing here can change a result.
"""
import argparse
import csv
import math
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
import rosbag2_py
from cv_bridge import CvBridge
from rclpy.serialization import deserialize_message
from geometry_msgs.msg import Twist
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Image
from tf2_msgs.msg import TFMessage

from coop_vision.debug_view import draw
from coop_vision.loader import load_pipeline

FPS = 15                        # camera rate; the video plays at 2x (30 fps)
HOLD = 6.0                      # s of sim time the results stay on screen (3 s of video)
W, H = 960, 1080                # one panel
CAM_W, CAM_H = 480, 270
HEAD = 70
TOP_H = 500
SCENES = [("T6_nominal", "Unequal start T6, clean images"),
          ("fixed_dim_2", "Fixed start, dark light (dim_2)")]
PIPES = [("baseline", "Baseline (paper's vision)"), ("improved", "Our vision (median + wider HSV)")]
PHASES = {1: "Phase 1: align with the blue band", 2: "Phase 2: approach the red rim"}
ROBOTS = ("r1", "r2")
MODELS = ("r1", "r2", "cylinder")
WHITE, BLACK, GREY = (255, 255, 255), (30, 30, 30), (120, 120, 120)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def open_bag(path, topics):
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(path), storage_id="mcap"),
                rosbag2_py.ConverterOptions("cdr", "cdr"))
    reader.set_filter(rosbag2_py.StorageFilter(topics=topics))
    return reader


def secs(stamp):
    return stamp.sec + stamp.nanosec * 1e-9


def decode(topic, data):
    """-> (key, stamp, value) or None. Images stay messages; poses become (x, y, z, yaw)."""
    if topic.endswith("camera/image"):
        msg = deserialize_message(data, Image)
        return topic.split("/")[1], secs(msg.header.stamp), msg
    model = topic.split("/")[2]
    for tf in deserialize_message(data, TFMessage).transforms:
        if tf.child_frame_id.split("/")[-1] == model:
            p, q = tf.transform.translation, tf.transform.rotation
            yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2))
            return "pose_" + model, secs(tf.header.stamp), (p.x, p.y, p.z, yaw)
    return None


class BagStream:
    """Reads a bag in order and keeps only the latest image of each robot and pose of each model
    (a bag holds several GB of images)."""

    def __init__(self, path):
        self.reader = open_bag(path, [f"/{r}/camera/image" for r in ROBOTS] + [f"/model/{m}/pose" for m in MODELS])
        self.latest, self.pending = {}, None

    def advance(self, t):
        """Take in every message stamped <= t (and at least one of each kind)."""
        while True:
            if self.pending is None:
                if not self.reader.has_next():
                    return
                self.pending = decode(*self.reader.read_next()[:2])
                if self.pending is None:
                    continue
            key, ts, value = self.pending
            if ts > t and len(self.latest) == len(ROBOTS) + len(MODELS):
                return
            self.latest[key] = (ts, value)
            self.pending = None


def commands(folder, bag):
    """Velocity commands of the bag with the sim time of the last /clock tick before each, cached in
    <folder>/bag_commands.csv (the bag's own timestamps are wall clock)."""
    cache = folder / "bag_commands.csv"
    if not cache.exists():
        reader = open_bag(bag, ["/clock"] + [f"/{r}/cmd_vel" for r in ROBOTS])
        sim, rows = None, []
        while reader.has_next():
            topic, data, _ = reader.read_next()
            if topic == "/clock":
                sim = secs(deserialize_message(data, Clock).clock)
            elif sim is not None:
                m = deserialize_message(data, Twist)
                rows.append([topic, sim, m.linear.x, m.linear.y, m.angular.z])
        with open(cache, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["topic", "sim", "vx", "vy", "wz"])
            w.writerows(rows)
    return [(r["topic"], float(r["sim"]), float(r["vx"]), float(r["vy"]), float(r["wz"]))
            for r in csv.DictReader(open(cache))]


def trial_start(folder, bag):
    """Sim time at which the trial started (frame-log stamps count from it). The first non-zero command
    equals the first non-zero command of the frame log; a robot that never moves gives its first command."""
    cmds = commands(folder, bag)
    log = [r for r in csv.DictReader(open(folder / "frames.csv"))
           if any(float(r[k]) for k in ("cmd_vx", "cmd_vy", "cmd_wz"))]
    moving = [c for c in cmds if any(c[2:])]
    if log and moving:
        return moving[0][1] - float(log[0]["stamp"])
    return cmds[0][1]


def load_log(folder):
    trial = next(csv.DictReader(open(folder / "trials.csv")))
    frames = {r: [] for r in ROBOTS}
    for row in csv.DictReader(open(folder / "frames.csv")):
        frames[row["robot"]].append((float(row["stamp"]), int(row["phase"])))
    return trial, frames


def phase_at(fr, t):
    """Vision phase of a robot at t from its frame log: 1 before the log, 2 after it (rim reached)."""
    if not fr or t < fr[0][0]:
        return 1
    if t > fr[-1][0]:
        return None
    i = np.searchsorted([f[0] for f in fr], t, side="right") - 1
    return fr[i][1]


def top_view(latest):
    """Scene seen from above: pipe on the box, both robots with their heading."""
    img = np.full((TOP_H, W, 3), 245, np.uint8)
    x0, x1, y0, y1 = -1.3, 1.3, -1.6, 0.35
    s = min(W / (x1 - x0), TOP_H / (y1 - y0))
    ox = (W - (x1 - x0) * s) / 2

    def px(x, y):
        return int(ox + (x - x0) * s), int((y1 - y) * s)

    cv2.rectangle(img, px(-0.2, 0.125), px(0.2, -0.125), (190, 170, 150), -1)              # box
    cx, cy, _, cyaw = latest["pose_cylinder"][1]
    c, sn = math.cos(cyaw), math.sin(cyaw)
    cv2.line(img, px(cx - 0.6 * c, cy - 0.6 * sn), px(cx + 0.6 * c, cy + 0.6 * sn), (200, 200, 200), 9)
    for sgn in (-1, 1):
        cv2.line(img, px(cx + sgn * 0.48 * c, cy + sgn * 0.48 * sn), px(cx + sgn * 0.6 * c, cy + sgn * 0.6 * sn),
                 (200, 120, 0), 9)                                                              # blue band
        cv2.circle(img, px(cx + sgn * 0.6 * c, cy + sgn * 0.6 * sn), 6, (0, 0, 220), -1)       # red rim
    for r in ROBOTS:
        x, y, _, yaw = latest["pose_" + r][1]
        c, sn = math.cos(yaw), math.sin(yaw)
        corners = [(x + c * a - sn * b, y + sn * a + c * b) for a, b in
                   ((0.16, 0.12), (0.16, -0.12), (-0.16, -0.12), (-0.16, 0.12))]
        cv2.fillPoly(img, [np.array([px(*p) for p in corners])], (70, 70, 70))
        cv2.arrowedLine(img, px(x, y), px(x + 0.25 * c, y + 0.25 * sn), (0, 200, 255), 3, tipLength=0.3)
        cv2.putText(img, r, px(x - 0.06, y - 0.22), FONT, 0.8, BLACK, 2)
    cv2.putText(img, "top view (true poses)", (10, TOP_H - 12), FONT, 0.7, GREY, 2)
    return img


def trial_end(folder):
    """Seconds from the trial start to its end: total time, or the last logged frame if it failed."""
    trial, frames = load_log(folder)
    if trial["success"] == "1":
        return float(trial["total_time"])
    return max(f[-1][0] for f in frames.values() if f)


def panels(folder, bag, label, times):
    """One panel per entry of times (s from the trial start, rising); after the trial's end the last panel is held."""
    trial, frames = load_log(folder)
    pipe_yaml = folder / "config" / f"{folder.name.split('_')[0]}.yaml"      # baseline.yaml or improved.yaml
    pipes = {r: load_pipeline(str(pipe_yaml), side)[1] for r, side in zip(ROBOTS, ("left", "right"))}
    stream, bridge = BagStream(bag), CvBridge()
    t0, dur = trial_start(folder, bag), trial_end(folder)
    ok = trial["success"] == "1"
    result = f"SUCCESS: {dur:.1f} s" if ok else f"FAILED: {trial['failure_reason'].replace('_', ' ')}"
    shown, cams, cams_det, panel, held, done = {}, {}, {}, None, None, False
    for rel in times:
        if rel > dur and panel is not None and done:
            yield held
            continue
        rel = min(rel, dur)
        done = rel >= dur - 0.5 / FPS
        stream.advance(t0 + rel)
        panel = np.full((H, W, 3), 255, np.uint8)
        cv2.putText(panel, label, (20, 48), FONT, 1.2, BLACK, 3)
        lines = []
        for j, r in enumerate(ROBOTS):
            ts, msg = stream.latest[r]
            ph = phase_at(frames[r], ts - t0)
            lines.append(f"{r}: {PHASES[ph]}" if ph else f"{r}: rim reached, grasp and carry")
            if shown.get(r) != ts:
                shown[r] = ts
                bgr = bridge.imgmsg_to_cv2(msg, "bgr8")
                cue = "blue" if ph == 1 else "red"
                m = pipes[r].process(bgr, cue, ts)
                cams_det[r] = m.detected
                cams[r] = cv2.resize(draw(bgr, m, ph or 2, cue), (CAM_W, CAM_H), interpolation=cv2.INTER_AREA)
            panel[HEAD:HEAD + CAM_H, j * CAM_W:(j + 1) * CAM_W] = cams[r]
            cv2.putText(panel, f"{r} camera", (j * CAM_W + 10, HEAD + CAM_H + 30), FONT, 0.8, GREY, 2)
            seen = "rim/band found" if cams_det[r] else "nothing found"
            cv2.putText(panel, seen, (j * CAM_W + 200, HEAD + CAM_H + 30), FONT, 0.8,
                        (0, 140, 0) if cams_det[r] else (0, 0, 200), 2)
        y = HEAD + CAM_H + 45
        panel[y:y + TOP_H] = top_view(stream.latest)
        y += TOP_H + 45
        cv2.putText(panel, f"sim time {min(rel, dur):5.1f} s", (20, y), FONT, 1.1, BLACK, 2)
        held = panel.copy()
        cv2.putText(held, result, (20, y + 60), FONT, 1.1, (0, 140, 0) if ok else (0, 0, 200), 3)
        for j, s in enumerate(lines):
            cv2.putText(panel, s, (20, y + 50 + 38 * j), FONT, 0.85, BLACK, 2)
        yield held if done else panel


def card(lines, seconds):
    img = np.full((1080, 1920, 3), 30, np.uint8)
    for j, (text, scale) in enumerate(lines):
        (tw, _), _ = cv2.getTextSize(text, FONT, scale, 2)
        cv2.putText(img, text, ((1920 - tw) // 2, 420 + 90 * j), FONT, scale, WHITE, 2)
    return [img] * int(seconds * 2 * FPS)


def bag_of(bags, folder):
    found = [p for p in (bags / folder.name).iterdir() if p.is_dir()]
    if len(found) != 1:
        raise SystemExit(f"expected one bag for {folder.name}, found {len(found)}")
    return found[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", default="results/12_demo")
    ap.add_argument("--bags", default="data/bags")
    a = ap.parse_args()
    demo, bags = Path(a.demo), Path(a.bags)
    out = demo / "demo.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.avi"
        writer = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*"MJPG"), 2 * FPS, (1920, 1080))
        for f in card([("Better eyes for two robots that carry a pipe", 1.6),
                       ("Same start and seed: baseline (left), our vision (right)", 1.1),
                       ("Camera views with mask, centroid and +-30 px band; top view from the simulator", 0.9),
                       ("Played at 2x speed", 0.9)], 4):
            writer.write(f)
        for scene, title in SCENES:
            folders = [demo / f"{p}_{scene}" for p, _ in PIPES]
            ends = sorted(trial_end(f) for f in folders)
            times = list(np.arange(0, ends[1] + HOLD, 1 / FPS))
            skip = None
            if ends[1] - ends[0] > 20:       # fast-forward a long wait after the shorter trial has ended
                skip = ends[0] + HOLD
                times = [t for t in times if t <= skip] + list(ends[1] + np.arange(0, HOLD, 1 / FPS))
            for f in card([(title, 1.6)], 2):
                writer.write(f)
            gens = [panels(f, bag_of(bags, f), label, times) for f, (_, label) in zip(folders, PIPES)]
            for t, left, right in zip(times, *gens):
                frame = np.hstack([left, right])
                cv2.line(frame, (W, 0), (W, 1080), (200, 200, 200), 2)
                if skip is not None and t > skip:
                    text = f"fast-forward to {ends[1]:.0f} s"
                    (tw, _), _ = cv2.getTextSize(text, FONT, 1.2, 3)
                    cv2.rectangle(frame, (960 - tw // 2 - 20, 690), (960 + tw // 2 + 20, 750), BLACK, -1)
                    cv2.putText(frame, text, (960 - tw // 2, 735), FONT, 1.2, WHITE, 3)
                writer.write(frame)
        writer.release()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-crf", "23", str(out)], check=True)
    print(out)


if __name__ == "__main__":
    main()
