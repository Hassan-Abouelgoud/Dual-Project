import math
import threading
import time

import numpy as np
import pytest
from geometry_msgs.msg import Twist

from coop_task import start_poses as sp
from coop_task.conditions import light_settings
from coop_task.image_degrader import Degrader
from coop_task.run_experiment import parse_seeds, select_poses
from coop_task.sim_control import load_params
from coop_task.trial import Barrier, TaskNode, TrialFailed, clip

P = load_params()
SETS = sp.make(P)


def test_jitter_is_seeded_and_small():
    pose = SETS["dev"]["D1"]
    a = sp.jittered(pose, "D1", 3)
    assert a == sp.jittered(pose, "D1", 3)
    assert a != sp.jittered(pose, "D1", 4) and a != sp.jittered(pose, "D2", 3)
    for r in a:
        assert abs(a[r]["x"] - pose[r]["x"]) <= 0.02 and abs(a[r]["yaw"] - pose[r]["yaw"]) <= math.radians(2)


def test_start_poses_give_the_wanted_approach_distance_and_dev_differs_from_test():
    for group in SETS.values():
        for name, pose in group.items():
            for r, sign in (("r1", 1), ("r2", -1)):
                if "d" in pose[r]:
                    inward = sign * (math.pi / 2 - pose[r]["yaw"])
                    assert sp.approach_distance(-pose[r]["y"], inward, P) == pytest.approx(pose[r]["d"], abs=2e-3), name
    test = [d for d in sp.DISTANCES["test"].values() if d]
    for d in sp.DISTANCES["dev"].values():
        assert all(math.dist(d, t) > 0.1 for t in test)


def test_own_stripe_starts_on_the_outward_side():
    """Otherwise the paper's 'towards the stripe' rule would send the robot the wrong way."""
    stripe = -(P["cylinder"]["length"] / 2 - P["cylinder"]["rim_length"] - P["cylinder"]["band_length"] / 2)
    for group in SETS.values():
        for name, pose in group.items():
            for seed in range(20):
                s = sp.jittered(pose, name, seed)["r1"]
                cx, cy = (s["x"] + P["camera"]["x"] * math.cos(s["yaw"]), s["y"] + P["camera"]["x"] * math.sin(s["yaw"]))
                bearing = math.atan2(-cy, stripe - cx) - s["yaw"]       # + = left
                assert 0 < bearing < P["camera"]["hfov"] / 2, (name, seed)


def test_test_poses_are_guarded():
    with pytest.raises(SystemExit):
        select_poses(["test"], SETS, final=False)
    with pytest.raises(SystemExit):
        select_poses(["T6"], SETS, final=False)
    assert len(select_poses(["dev"], SETS, False)) == 8
    assert len(select_poses(["test"], SETS, True)) == 7


def test_parse_seeds():
    assert parse_seeds("0-4") == [0, 1, 2, 3, 4] and parse_seeds("1,5-6") == [1, 5, 6]


def test_clip():
    t = Twist()
    t.linear.x, t.linear.y, t.angular.z = 9.0, -9.0, float("nan")
    assert clip(t, {"forward": 0.05, "lateral": 0.07, "yaw": 1.0}) == (0.05, -0.07, 0.0)


class FakeSim(TaskNode):
    """TaskNode's scheduler on a simulated clock, without ROS."""

    def __init__(self):
        self.t, self.frame_ms, self.waits = 0.0, 1000 / 15, {}
        self.sched = threading.Condition()

    def now(self):
        return self.t

    def step(self, ms):
        self.t += ms / 1000


def run_threads(sim, **targets):
    stop, errors = threading.Event(), {}

    def guard(name, f):
        try:
            f()
        except TrialFailed as e:
            errors[name] = str(e)
            stop.set()
    sim.run_lockstep([threading.Thread(target=guard, args=kv, name=kv[0]) for kv in targets.items()], stop)
    return errors


def test_lockstep_time_does_not_depend_on_computing_time():
    ends = []
    for work in (0.0, 0.03):
        sim, log = FakeSim(), []

        def robot(period):
            for _ in range(5):
                time.sleep(work)
                sim.wait_until(sim.now() + period)
            log.append(round(sim.now(), 3))
        assert not run_threads(sim, r1=lambda: robot(0.067), r2=lambda: robot(0.1))
        ends.append(log)
    assert ends[0] == ends[1] == [0.335, 0.5]


def test_frame_times_match_gazebo():
    sim, times = FakeSim(), []
    for _ in range(4):
        sim.t = sim.next_frame_time()
        times.append(round(sim.t, 3))
    assert times == [0.067, 0.134, 0.2, 0.267]


def test_barrier_waits_for_partner_and_times_out():
    sim, passed = FakeSim(), {}
    b = Barrier("grip", sim, 5)

    def robot(r, delay):
        sim.wait_until(delay)
        b.reach(r)
        passed[r] = round(sim.now(), 3)
    assert not run_threads(sim, r1=lambda: robot("r1", 1.0), r2=lambda: robot("r2", 3.0))
    assert passed == {"r1": 3.0, "r2": 3.0}
    sim = FakeSim()
    b = Barrier("grip", sim, 5)
    errors = run_threads(sim, r1=lambda: b.reach("r1"), r2=lambda: sim.wait_until(99))
    assert errors["r1"] == "grip_barrier_timeout" and 5 <= sim.now() < 5.1


def test_degrader():
    img = np.zeros((720, 1280, 3), np.uint8)
    img[200:400, 300:600] = (200, 60, 20)
    cam = P["camera"]
    nominal = Degrader(cam).apply(img, 1)
    assert np.abs(nominal.astype(int) - img).max() < 12            # only the camera's own noise
    for fx in ({"gain": 0.6}, {"noise": 0.08}, {"blur": 21}, {"hue": 10}, {"jpeg": 10}):
        out = Degrader(cam, fx).apply(img, 1)
        assert np.abs(out.astype(int) - nominal).mean() > 0.1, fx
        assert np.array_equal(out, Degrader(cam, fx).apply(img, 1)), fx
    with pytest.raises(ValueError):
        Degrader(cam, {"nosie": 1})


def test_nominal_lights_equal_the_world_file():
    s = light_settings({}, P["world"])
    assert s["sun"][0] == [P["world"]["sun"]["diffuse"]] * 3 and s["fill_left"][0] == [P["world"]["fill"]["diffuse"]] * 3
    dim = light_settings({"light": 0.2}, P["world"])
    assert all(dim[k][1] == 0.2 and s[k][1] == 1.0 for k in s)
    bright = light_settings({"light": 3.0}, P["world"])
    assert all(max(v[0]) <= 1 for v in bright.values())     # Gazebo turns colours above 1 into 0
