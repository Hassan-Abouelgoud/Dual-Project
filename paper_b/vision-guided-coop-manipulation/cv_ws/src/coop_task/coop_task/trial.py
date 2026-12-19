"""One trial of the seven-phase task: one thread per robot, three barriers (paper, section 3.2).

The simulation runs in lockstep with the task (D27): it is paused whenever a robot still has work to
do at the current time, so a slow or busy computer makes a trial take longer but never changes it.

The vision pipeline only sees camera images. True poses are used by the oracle, by the grip check
(the simulator's stand-in for "the pipe would fall") and for logging.
"""
import math
import threading
import time
from bisect import bisect_left
from collections import OrderedDict, deque

import numpy as np
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_msgs.msg import Empty

from coop_task.sim_control import ROBOTS, SimControl, arm_fk

PHASES = ("1", "2", "3A", "3B", "4", "5A", "5B")
SIDE = {"r1": "left", "r2": "right"}
BARRIER_TIMEOUT = {"grip": 300.0, "lift": 300.0, "placement": 180.0}   # s, paper
APPROACH_TIMEOUT = 180.0   # s for Phases 1 and 2 together (D25)
MAX_RANGE = 5.0            # m from the pipe's start position (D25)
TRANSPORT_DISTANCE, TRANSPORT_SPEED = 1.0, 0.1   # paper
MIN_OVERLAP = 0.010        # m of pipe between the finger pads for a valid grip (D26)
LOST_AFTER, MAX_LOST = 8.0, 5   # s of wall time without an image; lost frames in a row that end the trial
CLOSED_MARGIN = 0.001      # m the fingers must stay open beyond the command (D26)


class TrialFailed(Exception):
    pass


class FrameLost(Exception):
    """An image never arrived. Rare transport problem; the robot keeps its last command for that frame."""


class TaskNode(SimControl):
    """SimControl plus camera images, segmentation images and interpolated true poses."""

    def __init__(self, use_seg):
        self.history = {m: deque(maxlen=200) for m in ("cylinder", *ROBOTS)}
        super().__init__("task")
        self.bridge = CvBridge()
        self.images = {}
        self.segs = {r: OrderedDict() for r in ROBOTS}
        self.new = threading.Condition()
        self.sched = threading.Condition()
        self.waits = None      # robot -> (wake time, event) while a trial runs in lockstep
        self.stop_event = None
        self.frame_ms = 1000 / self.p["camera"]["rate"]
        for r in ROBOTS:
            self.create_subscription(Image, f"/{r}/camera/image", lambda m, r=r: self._on_image(r, m), 10)
            if use_seg:
                self.create_subscription(Image, f"/{r}/seg/labels_map", lambda m, r=r: self._on_seg(r, m), 10)

    def _on_pose(self, model, msg):
        super()._on_pose(model, msg)
        if model in self.poses:
            t, tf = self.poses[model]
            q, p = tf.rotation, tf.translation
            axis = np.array([1 - 2 * (q.y**2 + q.z**2), 2 * (q.x * q.y + q.w * q.z), 2 * (q.x * q.z - q.w * q.y)])
            self.history[model].append((t, np.array([p.x, p.y, p.z]), axis))

    def _on_image(self, r, msg):
        with self.new:
            self.images[r] = msg
            self.new.notify_all()

    def _on_seg(self, r, msg):
        with self.new:
            s = self.segs[r]
            s[(msg.header.stamp.sec, msg.header.stamp.nanosec)] = msg
            while len(s) > 30:
                s.popitem(last=False)
            self.new.notify_all()

    # ---- lockstep --------------------------------------------------------
    def next_frame_time(self):
        """Gazebo renders frame k at the first millisecond after k / rate."""
        ms = round(self.now() * 1000)
        k = int(ms // self.frame_ms)
        while math.ceil(k * self.frame_ms - 1e-6) <= ms:
            k += 1
        return math.ceil(k * self.frame_ms - 1e-6) / 1000

    def begin_lockstep(self):
        """Pause at a frame boundary, so that every trial starts in the same phase of the camera."""
        self.pause(True)
        time.sleep(0.1)
        self.step(round(1000 * (self.next_frame_time() - self.now())))
        self.waits = {}
        return self.now()

    def end_lockstep(self):
        self.waits = None
        self.pause(False)

    def wait_until(self, t, event=None):
        """Called by a robot's thread: give time away until t, or until the event is set."""
        me = threading.current_thread().name
        with self.sched:
            self.waits[me] = (t, event)
            self.sched.notify_all()
            while me in self.waits and not self.stop_event.is_set():
                self.sched.wait(0.1)
            self.waits.pop(me, None)
        if self.stop_event.is_set():
            raise TrialFailed("partner failed")

    def run_lockstep(self, threads, stop):
        """Advance the simulation only while every robot's thread waits for a later time."""
        self.stop_event = stop
        for t in threads:
            t.start()
        try:
            while any(t.is_alive() for t in threads):
                with self.sched:
                    if stop.is_set() or not all(t.name in self.waits for t in threads if t.is_alive()):
                        self.sched.wait(0.02)
                        continue
                    now = self.now() + 1e-6
                    ready = [r for r, (t, e) in self.waits.items() if t <= now or (e and e.is_set())]
                    for r in ready:
                        del self.waits[r]
                    self.sched.notify_all()
                    wake = min((t for t, _ in self.waits.values()), default=None)
                if not ready and wake is not None:
                    self.step(max(1, round(1000 * (wake - self.now()))))
        except BaseException:
            stop.set()
            raise
        finally:
            for t in threads:
                t.join()

    def in_lockstep(self):
        return self.waits is not None and threading.current_thread().name in ROBOTS

    def sleep(self, seconds, wall_timeout=60.0):
        if self.in_lockstep():
            self.wait_until(self.now() + seconds)
        else:
            super().sleep(seconds, wall_timeout)

    def _switch(self, pub, want, wall_timeout=10.0):
        if not self.in_lockstep():
            return super()._switch(pub, want, wall_timeout)
        for _ in range(200):
            if self.attach_state == want:
                return
            pub.publish(Empty())
            time.sleep(0.01)      # wall time for the message to arrive
            self.sleep(0.005)
            time.sleep(0.01)
        raise TimeoutError(f"cylinder did not become '{want}'")

    def next_image(self, r):
        """Wait (sim time) for the next camera frame: (image, stamp, stamp key)."""
        want = self.next_frame_time()
        self.wait_until(want)
        end = time.monotonic() + LOST_AFTER
        with self.new:
            while True:
                m = self.images.get(r)
                if m:
                    s = m.header.stamp
                    t = s.sec + s.nanosec * 1e-9
                    if t > want - 1e-6:
                        break
                if time.monotonic() > end:
                    raise FrameLost(f"camera image of {r} at {want:.3f}")
                self.new.wait(0.1)
        return self.bridge.imgmsg_to_cv2(m, "bgr8"), t, (s.sec, s.nanosec)

    def labels_at(self, r, key):
        end = time.monotonic() + LOST_AFTER
        with self.new:
            while key not in self.segs[r]:
                if time.monotonic() > end:
                    raise FrameLost(f"segmentation image of {r} at {key}")
                self.new.wait(0.1)
            m = self.segs[r][key]
        return self.bridge.imgmsg_to_cv2(m, "passthrough")[:, :, 0]

    def true_at(self, model, t):
        """(position, x axis) at sim time t, inter- or extrapolated from the 50 Hz true poses."""
        end = time.monotonic() + 2
        while self.history[model][-1][0] < t - 0.0201 and time.monotonic() < end:
            time.sleep(0.002)
        h = list(self.history[model])
        i = min(max(bisect_left([e[0] for e in h], t), 1), len(h) - 1)
        (t0, p0, a0), (t1, p1, a1) = h[i - 1], h[i]
        k = min(max((t - t0) / max(t1 - t0, 1e-9), 0), 2)
        return p0 + k * (p1 - p0), a0 + k * (a1 - a0)

    def rim_distance(self, r, t=None):
        """True horizontal distance from the camera to the centre of the robot's pipe end."""
        t = self.history[r][-1][0] if t is None else t
        (p, fwd), (c, axis) = self.true_at(r, t), self.true_at("cylinder", t)
        end = c + (-1 if r == "r1" else 1) * self.p["cylinder"]["length"] / 2 * axis
        return float(np.linalg.norm((end - p - self.p["camera"]["x"] * fwd)[:2]))

    def grip_overlap(self, r):
        """Length of pipe (m) between this robot's finger pads, from the true poses."""
        rob, cyl = self.p["robot"], self.p["cylinder"]
        (_, p, fwd), (_, c, axis) = self.history[r][-1], self.history["cylinder"][-1]
        sign = -1 if r == "r1" else 1
        s = np.arange(0, 0.15, 0.001)
        pts = c + np.outer(sign * (cyl["length"] / 2 - s), axis) - p
        x = pts @ fwd
        y = pts @ np.array([-fwd[1], fwd[0], 0])
        q = self.arm_angles(r)
        wx, wz = arm_fk(q, self.p)
        mid, half = wx + rob["finger"]["centre"], rob["finger"]["length"] / 2
        inside = (np.abs(x - mid) <= half) & (np.abs(y) <= rob["max_gap"] / 2) & (np.abs(pts[:, 2] - wz) < 0.03)
        return float(np.ptp(x[inside])) if inside.any() else 0.0

    def grip_ok(self, r):
        """Right after closing: pipe between the pads, and it stopped the fingers."""
        commanded = self.p["robot"]["max_gap"] * (1 - self.p["gripper_closed"]["grip"])
        return self.grip_overlap(r) >= MIN_OVERLAP and self.finger_gap(r) > commanded + CLOSED_MARGIN


def clip(cmd, limits):
    """Rule R4: same speed limits for every pipeline."""
    def c(v, m):
        return min(max(v, -m), m) if math.isfinite(v) else 0.0
    return c(cmd.linear.x, limits["forward"]), c(cmd.linear.y, limits["lateral"]), c(cmd.angular.z, limits["yaw"])


class Barrier:
    """Two flags. Each robot sets its own first, then waits for the partner's (paper, section 3.2)."""

    def __init__(self, name, node, timeout):
        self.name, self.node, self.timeout = name, node, timeout
        self.flags = {r: threading.Event() for r in ROBOTS}

    def reach(self, r):
        self.flags[r].set()
        partner = self.flags[ROBOTS[1 - ROBOTS.index(r)]]
        end = self.node.now() + self.timeout
        self.node.wait_until(end, partner)
        if not partner.is_set():
            raise TrialFailed(f"{self.name}_barrier_timeout")


class Trial:
    """Runs Phases 1 to 5B from the current start pose. Results in `row`, per-frame data in `frames`."""

    def __init__(self, node, vision, limits, trial_id=""):
        self.n, self.vision, self.limits, self.id = node, vision, limits, trial_id
        self.stop = threading.Event()
        self.barriers = {k: Barrier(k, node, t) for k, t in BARRIER_TIMEOUT.items()}
        self.start = {r: {} for r in ROBOTS}      # phase -> sim time
        self.gripped, self.lift_start, self.released = {}, {}, {}
        self.frames, self.row, self.errors = [], {"frames_lost": 0}, []
        self.lock = threading.Lock()

    def run(self):
        """Call between begin_lockstep() and end_lockstep()."""
        self.t0 = self.n.now()
        self.n.run_lockstep([threading.Thread(target=self._guard, args=(r,), name=r) for r in ROBOTS], self.stop)
        self.n.stop()
        return self._summary()

    def _guard(self, r):
        try:
            self._robot(r)
        except Exception as e:  # noqa: BLE001  any problem ends the trial, not the batch
            reason = str(e) if isinstance(e, TrialFailed) else f"{type(e).__name__}: {e}"
            with self.lock:
                if reason != "partner failed":
                    self.errors.append((self.n.now(), f"{r}:{reason}", e))
            self.stop.set()
            self.n.stop(r)

    def _phase(self, r, name):
        if self.stop.is_set():
            raise TrialFailed("partner failed")
        self.start[r][name] = self.n.now()

    def _robot(self, r):
        n, only = self.n, (r,)
        self._approach(r)

        self._phase(r, "3A")
        n.move_arm("above", only)
        n.move_arm_vertical("grasp", only)
        n.gripper("grip", only, wait=2.0)
        with self.lock:
            self.row[f"grip_overlap_{r}"] = round(n.grip_overlap(r), 4)
        if not n.grip_ok(r):
            raise TrialFailed("missed_grasp")
        n.gripper_hold(r)
        if r == "r1":
            n.attach()
        self.gripped[r] = n.now()
        self.barriers["grip"].reach(r)

        self._phase(r, "3B")
        self.lift_start[r] = n.now()
        if not all(b.is_set() for b in self.barriers["grip"].flags.values()):
            raise TrialFailed("safety_lift_before_grip")
        n.move_arm_vertical("lift", only)
        n.sleep(0.5)
        self._check_held(r, "lift")
        self.barriers["lift"].reach(r)

        self._phase(r, "4")
        self._transport(r)
        self._check_held(r, "transport")

        self._phase(r, "5A")
        n.move_arm_vertical("place", only, duration=3.0)
        n.sleep(1.5)
        self.barriers["placement"].reach(r)

        self._phase(r, "5B")
        if r == "r1":
            n.detach()
        n.gripper("release", only, wait=1.0)
        self.released[r] = n.now()

    def _approach(self, r):
        """Phases 1 and 2: image -> pipeline -> controller -> clipped command."""
        n, (pipe, ctrl) = self.n, self.vision[r]
        key, cmd = None, (0.0, 0.0, 0.0)
        pipe.truth = lambda cue, t: (
            n.labels_at(r, key) == n.p["labels"][f"{cue}_{SIDE[r]}"], n.rim_distance(r, t))
        for phase, cue, step in (("1", "blue", ctrl.phase1), ("2", "red", ctrl.phase2)):
            self._phase(r, phase)
            finished, start, lost = False, n.pose(r), 0
            while not finished:
                try:
                    img, stamp, key = n.next_image(r)
                    n.drive(r, *cmd)   # from the previous frame: the vision has one frame time (D27)
                    t = time.perf_counter()
                    m = pipe.process(img, cue, stamp)
                    m.proc_ms = 1000 * (time.perf_counter() - t)
                    lost = 0
                except FrameLost as e:
                    lost += 1
                    with self.lock:
                        self.row["frames_lost"] += 1
                    if lost == MAX_LOST:
                        raise TimeoutError(f"{lost} frames in a row lost, last: {e}") from e
                    continue
                twist, finished = step(m, stamp)
                cmd = (0.0, 0.0, 0.0) if finished else clip(twist, self.limits)
                self.frames.append((self.id, r, phase, round(stamp - self.t0, 4), int(m.detected), m.cx, m.cy,
                                    m.area, m.distance, m.cx - n.p["camera"]["width"] / 2, *cmd, m.proc_ms))
                if n.now() - self.t0 > APPROACH_TIMEOUT:
                    raise TrialFailed(f"phase{phase}_timeout")
                if math.hypot(*n.pose(r)[:2]) > MAX_RANGE:
                    raise TrialFailed(f"phase{phase}_left_area")
        n.wait_until(n.next_frame_time())
        n.drive(r, *cmd)
        n.sleep(0.1)
        with self.lock:
            self.row[f"stop_distance_{r}"] = round(n.rim_distance(r), 4)
            self.row[f"approach_{r}"] = round(math.dist(start[:2], n.pose(r)[:2]), 3)

    def _transport(self, r):
        """1.0 m sideways (world -y, away from the box) at 0.1 m/s, same velocity for both robots."""
        n = self.n
        x0, y0, _, yaw = n.pose(r)
        v = TRANSPORT_SPEED
        n.drive(r, vx=-v * math.sin(yaw), vy=-v * math.cos(yaw))
        end = n.now() + 3 * TRANSPORT_DISTANCE / v
        while math.dist((x0, y0), n.pose(r)[:2]) < TRANSPORT_DISTANCE:
            if n.now() > end:
                raise TrialFailed("phase4_timeout")
            n.sleep(0.01)
        n.stop(r)
        n.sleep(0.3)

    def _check_held(self, r, when):
        if self.n.grip_overlap(r) < MIN_OVERLAP:
            raise TrialFailed(f"dropped_at_{when}")

    def _summary(self):
        n, row = self.n, self.row
        done = len(self.released) == 2 and not self.errors
        reason = min(self.errors, key=lambda e: e[0])[1] if self.errors else ""
        if done:
            row["carried"] = round(-n.pose("cylinder")[1], 3)
            if abs(row["carried"] - TRANSPORT_DISTANCE) > 0.1:
                done, reason = False, "pipe_not_at_goal"
        # independent of the barrier code: compare the times themselves
        safety = not self.lift_start or (len(self.gripped) == 2 and
                                         min(self.lift_start.values()) >= max(self.gripped.values()))
        if not safety:
            done, reason = False, reason or "safety_lift_before_grip"
        row.update(success=int(done), failure_reason=reason, safety_ok=int(safety))
        for r in ROBOTS:
            times = [self.start[r].get(p) for p in PHASES] + [self.released.get(r)]
            for p, a, b in zip(PHASES, times, times[1:]):
                row[f"t_phase{p}_{r}"] = round(b - a, 3) if a is not None and b is not None else ""
        if len(self.gripped) == 2:
            row["grip_latency"] = round(abs(self.gripped["r1"] - self.gripped["r2"]), 3)
            row["t_both_gripped"] = round(max(self.gripped.values()) - self.t0, 3)
        if done:
            row["total_time"] = round(max(self.released.values()) - self.t0, 3)
        return row

