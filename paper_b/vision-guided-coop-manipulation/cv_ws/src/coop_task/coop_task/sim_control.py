"""Control of the fixed environment: robots, arms, grippers, attach, trial reset.

All waits and durations are in simulation time (rule R5). Used by the Stage 1
checks and, from Stage 2, by the task state machine and the experiment runner.
"""
import math
import threading
import time
from pathlib import Path

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from ros_gz_interfaces.srv import ControlWorld, SetEntityPose
from sensor_msgs.msg import JointState
from std_msgs.msg import Empty, Float64, String
from tf2_msgs.msg import TFMessage

ROBOTS = ("r1", "r2")
JOINTS = ("arm/shoulder", "arm/elbow", "arm/wrist", "gripper/left", "gripper/right")
ARM_STEP = 0.01  # s of sim time between arm set-points


def load_params():
    share = Path(get_package_share_directory("coop_sim"))
    return yaml.safe_load((share / "config" / "env_params.yaml").read_text())


def arm_ik(x, z, params):
    """Wrist position (robot frame) -> (shoulder, elbow, wrist) angles, elbow up, gripper level."""
    r = params["robot"]
    sx, sz = r["shoulder"]
    l1, l2 = r["upper"], r["fore"]
    dx, dz = x - sx, z - sz
    d = math.hypot(dx, dz)
    if not abs(l1 - l2) < d < l1 + l2:
        raise ValueError(f"wrist target ({x}, {z}) is out of reach")
    e1 = math.atan2(dz, dx) + math.acos((l1**2 + d**2 - l2**2) / (2 * l1 * d))
    e2 = math.atan2(dz - l1 * math.sin(e1), dx - l1 * math.cos(e1))
    return -e1, e1 - e2, e2


def arm_fk(q, params):
    r = params["robot"]
    a, b = -q[0], -(q[0] + q[1])
    return (r["shoulder"][0] + r["upper"] * math.cos(a) + r["fore"] * math.cos(b),
            r["shoulder"][1] + r["upper"] * math.sin(a) + r["fore"] * math.sin(b))


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


class SimControl(Node):
    """Talks to the bridge. Spins itself in a background thread, so its methods may block."""

    def __init__(self, name="sim_control"):
        super().__init__(name, parameter_overrides=[Parameter("use_sim_time", value=True)])
        self.p = load_params()
        self.poses = {}      # name -> (stamp, Transform)
        self.joints = {r: {} for r in ROBOTS}
        self.attach_state = None
        for m in ("cylinder", *ROBOTS):
            self.create_subscription(TFMessage, f"/model/{m}/pose",
                                     lambda msg, m=m: self._on_pose(m, msg), 10)
        for r in ROBOTS:
            self.create_subscription(JointState, f"/{r}/joint_states",
                                     lambda msg, r=r: self.joints[r].update(zip(msg.name, msg.position)), 10)
        self.create_subscription(String, "/r1/attach_state",
                                 lambda m: setattr(self, "attach_state", m.data), 10)
        self.cmd = {r: self.create_publisher(Twist, f"/{r}/cmd_vel", 10) for r in ROBOTS}
        self.joint_pub = {(r, j): self.create_publisher(Float64, f"/{r}/{j}/cmd", 10)
                          for r in ROBOTS for j in JOINTS}
        self.attach_pub = self.create_publisher(Empty, "/r1/attach", 10)
        self.detach_pub = self.create_publisher(Empty, "/r1/detach", 10)
        w = self.p["world"]["name"]
        self.set_pose_cli = self.create_client(SetEntityPose, f"/world/{w}/set_pose")
        self.control_cli = self.create_client(ControlWorld, f"/world/{w}/control")
        self._exec = MultiThreadedExecutor(2)
        self._exec.add_node(self)
        self._thread = threading.Thread(target=self._exec.spin, daemon=True)
        self._thread.start()

    def close(self):
        self._exec.shutdown()
        self._thread.join(timeout=2)
        self.destroy_node()

    def _on_pose(self, model, msg):
        for t in msg.transforms:
            if t.child_frame_id.split("/")[-1] == model:
                s = t.header.stamp
                self.poses[model] = (s.sec + s.nanosec * 1e-9, t.transform)

    # ---- time and state -------------------------------------------------
    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def sleep(self, seconds, wall_timeout=60.0):
        """Wait in sim time."""
        end, wall = self.now() + seconds, time.monotonic() + wall_timeout
        while self.now() < end:
            if time.monotonic() > wall:
                raise TimeoutError("simulation time does not advance (paused or stopped?)")
            time.sleep(0.001)

    def wait_ready(self, wall_timeout=60.0):
        """Wait until both robots and the cylinder publish poses and the bridge is connected."""
        end = time.monotonic() + wall_timeout
        while time.monotonic() < end:
            if (len(self.poses) == 3 and all(len(j) >= 5 for j in self.joints.values())
                    and self.set_pose_cli.service_is_ready() and self.control_cli.service_is_ready()
                    and all(p.get_subscription_count() for p in
                            (*self.cmd.values(), *self.joint_pub.values(), self.attach_pub, self.detach_pub))):
                return
            time.sleep(0.1)
        raise TimeoutError(f"simulation not ready: poses of {sorted(self.poses)}")

    def pose(self, model):
        """True (x, y, z, yaw)."""
        t = self.poses[model][1]
        return t.translation.x, t.translation.y, t.translation.z, yaw_of(t.rotation)

    def arm_angles(self, robot):
        j = self.joints[robot]
        return tuple(j[f"{robot}_{n}_joint"] for n in ("shoulder", "elbow", "wrist"))

    def finger_gap(self, robot):
        j = self.joints[robot]
        return j[f"{robot}_finger_left_joint"] + j[f"{robot}_finger_right_joint"]

    # ---- motion ---------------------------------------------------------
    def drive(self, robot, vx=0.0, vy=0.0, wz=0.0):
        """Set the base velocity. It holds until changed, so end every motion with stop()."""
        t = Twist()
        t.linear.x, t.linear.y, t.angular.z = float(vx), float(vy), float(wz)
        self.cmd[robot].publish(t)

    def stop(self, *robots):
        for r in robots or ROBOTS:
            self.drive(r)

    def _send_arm(self, robot, q):
        for j, v in zip(JOINTS[:3], q):
            self.joint_pub[robot, j].publish(Float64(data=float(v)))

    def move_arm(self, pose, robots=ROBOTS, duration=1.5):
        """Move the arms together to a named pose or a wrist (x, z), smoothly in joint space."""
        x, z = self.p["arm_poses"][pose] if isinstance(pose, str) else pose
        goal = arm_ik(x, z, self.p)
        start = {r: self.arm_angles(r) for r in robots}
        t0 = self.now()
        while True:
            s = min(1.0, (self.now() - t0) / duration)
            k = s * s * (3 - 2 * s)
            for r in robots:
                self._send_arm(r, [a + k * (b - a) for a, b in zip(start[r], goal)])
            if s >= 1.0:
                return
            self.sleep(ARM_STEP)

    def move_arm_vertical(self, pose, robots=ROBOTS, duration=2.0):
        """Straight-line wrist motion (both grippers stay level and above each other)."""
        x1, z1 = self.p["arm_poses"][pose] if isinstance(pose, str) else pose
        start = {r: arm_fk(self.arm_angles(r), self.p) for r in robots}
        t0 = self.now()
        while True:
            s = min(1.0, (self.now() - t0) / duration)
            k = s * s * (3 - 2 * s)
            for r in robots:
                x0, z0 = start[r]
                self._send_arm(r, arm_ik(x0 + k * (x1 - x0), z0 + k * (z1 - z0), self.p))
            if s >= 1.0:
                return
            self.sleep(ARM_STEP)

    def gripper(self, state, robots=ROBOTS, wait=1.5):
        """state: 'open', 'grip' (60 % closed), 'release' or a closed fraction."""
        closed = self.p["gripper_closed"][state] if isinstance(state, str) else state
        half = self.p["robot"]["max_gap"] / 2 * (1 - closed)
        for r in robots:
            for side in ("left", "right"):
                self.joint_pub[r, f"gripper/{side}"].publish(Float64(data=half))
        self.sleep(wait)

    def gripper_hold(self, robot, squeeze=0.0005):
        """Keep the fingers where they touched the pipe. Squeezing on would push an oblique pipe away."""
        for side in ("left", "right"):
            at = self.joints[robot][f"{robot}_finger_{side}_joint"]
            self.joint_pub[robot, f"gripper/{side}"].publish(Float64(data=at - squeeze))

    def attach(self):
        self._switch(self.attach_pub, "attached")

    def detach(self):
        self._switch(self.detach_pub, "detached")

    def _switch(self, pub, want, wall_timeout=10.0):
        # Gazebo publishes the state only when it changes. Unknown (None) right after this node
        # started: no answer within 2 s then means the cylinder already was in the wanted state.
        if self.attach_state == want:
            return
        unknown = self.attach_state is None
        end = time.monotonic() + (2.0 if unknown else wall_timeout)
        while time.monotonic() < end:
            pub.publish(Empty())
            time.sleep(0.2)
            if self.attach_state == want:
                return
        if not unknown:
            raise TimeoutError(f"cylinder did not become '{want}'")
        self.attach_state = want

    # ---- world ----------------------------------------------------------
    def _call(self, client, request, wall_timeout=10.0):
        future = client.call_async(request)
        end = time.monotonic() + wall_timeout
        while not future.done():
            if time.monotonic() > end:
                raise TimeoutError(f"no answer from {client.srv_name}")
            time.sleep(0.002)
        if not future.result().success:
            raise RuntimeError(f"{client.srv_name} refused the request")

    def pause(self, paused):
        req = ControlWorld.Request()
        req.world_control.pause = paused
        self._call(self.control_cli, req)

    def step(self, milliseconds, wall_timeout=60.0):
        """Advance the paused simulation by exactly this much and wait until it got there."""
        target = self.now() + milliseconds * 0.001
        req = ControlWorld.Request()
        req.world_control.pause = True
        req.world_control.multi_step = int(milliseconds)
        self._call(self.control_cli, req)
        end = time.monotonic() + wall_timeout
        while self.now() < target - 1e-6:
            if time.monotonic() > end:
                raise TimeoutError("simulation did not advance")
            time.sleep(0.0005)

    def set_pose(self, model, x, y, z, yaw):
        req = SetEntityPose.Request()
        req.entity.name = model
        req.entity.type = req.entity.MODEL
        p = req.pose
        p.position.x, p.position.y, p.position.z = float(x), float(y), float(z)
        p.orientation.z, p.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        self._call(self.set_pose_cli, req)

    def reset_trial(self, start_pose=None):
        """Put everything back for a new trial, and check that it worked.

        start_pose: {'r1': {'x', 'y', 'yaw'}, 'r2': {...}}; default is the nominal one.
        """
        start_pose = start_pose or self.p["start_pose"]
        for _ in range(5):
            self._reset(start_pose)
            errors = self.reset_error(start_pose)
            if max(errors.values()) < 0.0002:   # a pipe that still rolls slowly must not pass
                return
            self.get_logger().warn("reset off by (mm) " + ", ".join(f"{m} {1000 * e:.1f}" for m, e in errors.items())
                                   + ": trying again")
        raise TimeoutError("reset_trial: models do not stay at their start poses")

    def reset_error(self, start_pose):
        """Distance (m) of each model from where the reset puts it."""
        want = {r: (start_pose[r]["x"], start_pose[r]["y"], 0.0) for r in ROBOTS}
        want["cylinder"] = (0.0, 0.0, self.p["cylinder"]["z"])
        return {m: math.dist(self.pose(m)[:3], w) for m, w in want.items()}

    def _reset(self, start_pose):
        self.stop()
        # set_pose keeps a model's velocity, so a falling or rolling cylinder would leave its
        # new pose again. Holding it with the standing robot 1 first brings it to rest.
        self.attach()
        self.sleep(0.3)
        self.pause(True)
        try:
            # Detach before moving anything: a still attached cylinder would be flung away. Single
            # steps, so it has no time to fall.
            for _ in range(200):
                self.detach_pub.publish(Empty())
                time.sleep(0.02)
                self.step(1)
                time.sleep(0.02)
                if self.attach_state == "detached":
                    break
            else:
                raise TimeoutError("cylinder did not detach")
            for r in ROBOTS:
                s = start_pose[r]
                self.set_pose(r, s["x"], s["y"], 0.001, s["yaw"])
            self.set_pose("cylinder", 0, 0, self.p["cylinder"]["z"], 0)
        finally:
            self.pause(False)
        self.gripper("open", wait=0.0)
        self.move_arm("stow", duration=1.0)
        self.sleep(1.0)


def main():
    """ros2 run coop_task reset_trial"""
    rclpy.init()
    sim = SimControl()
    try:
        sim.wait_ready()
        sim.reset_trial()
        for m in ("cylinder", *ROBOTS):
            print(m, "x=%.4f y=%.4f z=%.4f yaw=%.4f" % sim.pose(m))
    finally:
        sim.close()
        rclpy.shutdown()
