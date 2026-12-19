"""ROS 2 and Gazebo CLI helpers for the Stage 0 checks."""
import math
import re
import subprocess
import time

import rclpy
from cv_bridge import CvBridge
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import CameraInfo, Image
from std_msgs.msg import Empty
from tf2_msgs.msg import TFMessage

from vision import yaw_from_quat


# --------------------------------------------------------------- gz CLI
def gz(args, timeout=10):
    """Run a gz command, return stdout (raises on non-zero exit)."""
    r = subprocess.run(["gz"] + args, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"gz {' '.join(args[:3])} failed: {r.stderr.strip()[:300]}")
    return r.stdout


def gz_service(service, reqtype, reptype, req, timeout_ms=3000):
    out = gz(["service", "-s", service, "--reqtype", reqtype, "--reptype", reptype,
              "--timeout", str(timeout_ms), "--req", req], timeout=timeout_ms / 1000 + 5)
    return "data: true" in out, out.strip()


def gz_rtf(world, samples=5):
    """Real-time factor from the world statistics topic (mean of a few samples)."""
    vals = []
    for topic in (f"/world/{world}/stats", "/stats"):
        for _ in range(samples):
            try:
                out = gz(["topic", "-e", "-n", "1", "-t", topic], timeout=8)
            except Exception:
                break
            m = re.search(r"real_time_factor:\s*([0-9.eE+-]+)", out)
            if m:
                vals.append(float(m.group(1)))
            time.sleep(0.5)
        if vals:
            return sum(vals) / len(vals), vals
    return None, []


def _field(block, name):
    m = re.search(rf"\b{name}:\s*([0-9.eE+-]+)", block)
    return float(m.group(1)) if m else 0.0  # protobuf text omits zero fields


def gz_poses(world):
    """Fallback pose source: parse one /world/<w>/pose/info message from the gz CLI."""
    out = gz(["topic", "-e", "-n", "1", "-t", f"/world/{world}/pose/info"], timeout=8)
    poses = {}
    for blk in re.split(r"\bpose\s*\{", out)[1:]:
        nm = re.search(r'name:\s*"([^"]+)"', blk)
        if not nm:
            continue
        pos = re.search(r"position\s*\{([^}]*)\}", blk)
        ori = re.search(r"orientation\s*\{([^}]*)\}", blk)
        p = pos.group(1) if pos else ""
        o = ori.group(1) if ori else "w: 1"
        x, y, z = _field(p, "x"), _field(p, "y"), _field(p, "z")
        q = (_field(o, "x"), _field(o, "y"), _field(o, "z"), _field(o, "w") or 1.0)
        poses.setdefault(nm.group(1), (x, y, z, yaw_from_quat(*q), None))
    return poses


def quat_from_yaw(yaw):
    return 0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2)


def gz_set_pose(world, name, x, y, z, yaw):
    qx, qy, qz, qw = quat_from_yaw(yaw)
    req = (f'name: "{name}", position: {{x: {x}, y: {y}, z: {z}}}, '
           f"orientation: {{x: {qx}, y: {qy}, z: {qz}, w: {qw}}}")
    return gz_service(f"/world/{world}/set_pose", "gz.msgs.Pose", "gz.msgs.Boolean", req)


def gz_light(world, name, diffuse, specular, intensity, direction=(-0.5, 0.1, -0.9)):
    """Send a full light description (missing fields would be reset to defaults)."""
    d, s = diffuse, specular
    req = (f'name: "{name}", type: DIRECTIONAL, cast_shadows: true, '
           f"pose: {{position: {{x: 0, y: 0, z: 10}}}}, "
           f"diffuse: {{r: {d}, g: {d}, b: {d}, a: 1}}, "
           f"specular: {{r: {s}, g: {s}, b: {s}, a: 1}}, "
           f"intensity: {intensity}, "
           f"direction: {{x: {direction[0]}, y: {direction[1]}, z: {direction[2]}}}")
    return gz_service(f"/world/{world}/light_config", "gz.msgs.Light", "gz.msgs.Boolean", req)


# --------------------------------------------------------------- ROS node
class ProbeNode(Node):
    def __init__(self):
        super().__init__("stage0_checks")
        self.bridge = CvBridge()
        self.latest = {}       # topic -> (wall_time, msg)
        self.stamps = {}       # topic -> list of (wall_time, stamp_sec) while recording
        self.recording = set()
        self.poses = {}        # name -> (x, y, z, yaw, stamp_sec)
        for model in ("pipe", "robot1", "robot2"):
            self.create_subscription(TFMessage, f"/model/{model}/pose", self._on_tf, 10)
        self.pubs = {}
        self._watched = set()

    # subscriptions -------------------------------------------------------
    def watch(self, topic, msg_type):
        if topic in self._watched:
            return
        self._watched.add(topic)
        # Reliable (the default for an int depth). Best-effort lost 30-50% of the
        # 1280x720 frames between the bridge and the subscriber (decision D5).
        self.create_subscription(msg_type, topic, lambda m, t=topic: self._on_msg(t, m), 10)

    def _on_msg(self, topic, msg):
        now = time.monotonic()
        self.latest[topic] = (now, msg)
        if topic in self.recording and hasattr(msg, "header"):
            st = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            self.stamps.setdefault(topic, []).append((now, st))

    def _on_tf(self, msg):
        for tr in msg.transforms:
            full = tr.child_frame_id.replace("::", "/")
            if not full:
                continue
            name = full.split("/")[-1]
            if "/" in full and name in self.poses:
                continue  # a link called like a model must not overwrite the model
            q = tr.transform.rotation
            v = tr.transform.translation
            st = tr.header.stamp.sec + tr.header.stamp.nanosec * 1e-9
            self.poses[name] = (v.x, v.y, v.z, yaw_from_quat(q.x, q.y, q.z, q.w), st)

    # waiting -------------------------------------------------------------
    def spin_for(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.05)

    def wait_msg(self, topic, msg_type, timeout=10.0, newer_than=None):
        self.watch(topic, msg_type)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.05)
            got = self.latest.get(topic)
            if got and (newer_than is None or got[0] > newer_than):
                return got[1]
        return None

    def image(self, topic, timeout=10.0, newer_than=None, encoding="bgr8"):
        msg = self.wait_msg(topic, Image, timeout, newer_than)
        if msg is None:
            return None, None
        return self.bridge.imgmsg_to_cv2(msg, desired_encoding=encoding), msg

    def record(self, topics, seconds):
        for t in topics:
            self.watch(t, Image)
            self.stamps[t] = []
            self.recording.add(t)
        self.spin_for(seconds)
        self.recording.difference_update(topics)
        return {t: list(self.stamps.get(t, [])) for t in topics}

    def pose(self, name, world="probe", timeout=5.0):
        """True pose from the bridged PosePublisher topics, else from the gz CLI."""
        self.spin_for(0.2)
        end = time.monotonic() + timeout
        while name not in self.poses and time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.05)
        if name in self.poses:
            return self.poses[name], "ros"
        p = gz_poses(world).get(name)
        return (p, "gz-cli") if p else (None, "none")

    # publishing ----------------------------------------------------------
    def pub(self, topic, msg_type):
        if topic not in self.pubs:
            self.pubs[topic] = self.create_publisher(msg_type, topic, 10)
            self.spin_for(0.5)  # let the bridge discover the publisher
        return self.pubs[topic]

    def empty(self, topic, repeat=3):
        p = self.pub(topic, Empty)
        for _ in range(repeat):
            p.publish(Empty())
            self.spin_for(0.1)

    def drive(self, robot, vx=0.0, vy=0.0, wz=0.0, until=None, timeout=30.0):
        """Publish a body-frame twist at 20 Hz until until() is true or timeout; then stop."""
        p = self.pub(f"/model/{robot}/cmd_vel", Twist)
        t = Twist()
        t.linear.x, t.linear.y, t.angular.z = vx, vy, wz
        end = time.monotonic() + timeout
        reached = False
        while time.monotonic() < end:
            p.publish(t)
            self.spin_for(0.05)
            if until and until():
                reached = True
                break
        stop = Twist()
        for _ in range(5):
            p.publish(stop)
            self.spin_for(0.05)
        return reached


__all__ = ["ProbeNode", "CameraInfo", "Image", "gz", "gz_service", "gz_rtf", "gz_poses",
           "gz_set_pose", "gz_light"]
