"""Camera noise and degraded image conditions: /<ns>/camera/image_raw -> /<ns>/camera/image.

Every vision pipeline gets its images through this node. It always adds the camera's own noise
(D11; Gazebo's is unusable), plus the effects of the current condition. Order: gain, motion blur,
hue shift, noise, JPEG. The noise of a frame depends only on (seed, robot, frame number since `t0`),
so the same trial gets the same noise again.

Parameters, set by the experiment runner before each trial:
  seed     int
  t0       trial start in sim time (s)
  effects  JSON with any of gain, blur, hue, noise, jpeg (see configs/conditions.yaml)
"""
import json
import math
import zlib

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rcl_interfaces.msg import SetParametersResult
from rclpy.node import Node
from sensor_msgs.msg import Image

from coop_task.sim_control import load_params

SHIFT = 256  # the noise field is this much larger than the image, in both directions
EFFECTS = {"gain", "blur", "hue", "noise", "jpeg"}


class NoiseModel:
    """Crops a fixed noise field at a random offset per frame (about 10x faster than new noise)."""

    def __init__(self, width, height, std, seed=0, stream=""):
        self.key = (int(seed), zlib.crc32(stream.encode()))
        rng = np.random.default_rng(self.key)
        self.w, self.h = width, height
        self.field = np.clip(np.rint(rng.normal(0, 255 * std, (height + SHIFT, width + SHIFT, 3))),
                             -127, 127).astype(np.int8)

    def apply(self, img, frame):
        dy, dx = np.random.default_rng((*self.key, int(frame))).integers(0, SHIFT + 1, 2)
        return cv2.add(img, self.field[dy:dy + self.h, dx:dx + self.w], dtype=cv2.CV_8U)


class Degrader:
    def __init__(self, camera, effects=None, seed=0, stream=""):
        self.fx = effects or {}
        if unknown := set(self.fx) - EFFECTS:
            raise ValueError(f"unknown image effects: {sorted(unknown)}")
        std = math.hypot(camera["noise_std"], self.fx.get("noise", 0))
        self.noise = NoiseModel(camera["width"], camera["height"], std, seed, stream)

    def apply(self, img, frame):
        fx = self.fx
        if g := fx.get("gain"):
            img = cv2.LUT(img, np.clip(np.rint(np.arange(256) * g), 0, 255).astype(np.uint8))
        if n := fx.get("blur"):
            img = cv2.blur(img, (int(n), 1), borderType=cv2.BORDER_REPLICATE)
        if fx.get("hue"):
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            lut = ((np.arange(256) + int(fx["hue"])) % 180).astype(np.uint8)
            hsv[:, :, 0] = cv2.LUT(hsv[:, :, 0], lut)
            img = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        img = self.noise.apply(img, frame)
        if q := fx.get("jpeg"):
            img = cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(q)])[1], cv2.IMREAD_COLOR)
        return img


class ImageDegrader(Node):
    def __init__(self):
        super().__init__("image_degrader")
        self.cam = load_params()["camera"]
        self.conf = {"seed": self.declare_parameter("seed", 0).value,
                     "t0": self.declare_parameter("t0", 0.0).value,
                     "effects": self.declare_parameter("effects", "{}").value}
        self._build()
        self.add_on_set_parameters_callback(self.on_params)
        self.bridge = CvBridge()
        self.pub = self.create_publisher(Image, "camera/image", 10)
        self.create_subscription(Image, "camera/image_raw", self.on_image, 10)  # reliable (D5)

    def _build(self):
        c = self.conf
        key = (c["seed"], c["effects"])
        if key != getattr(self, "built", None):   # building the noise field takes about 0.1 s
            self.model = Degrader(self.cam, json.loads(c["effects"]), c["seed"], self.get_namespace())
            self.built = key

    def on_params(self, params):
        old = dict(self.conf)
        self.conf.update({p.name: p.value for p in params if p.name in self.conf})
        try:
            self._build()
        except ValueError as e:
            self.conf = old
            return SetParametersResult(successful=False, reason=str(e))
        return SetParametersResult(successful=True)

    def on_image(self, msg):
        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        frame = max(0, round((t - self.conf["t0"]) * self.cam["rate"]))
        out = self.bridge.cv2_to_imgmsg(self.model.apply(self.bridge.imgmsg_to_cv2(msg, "bgr8"), frame), "bgr8")
        out.header = msg.header
        self.pub.publish(out)


def main():
    rclpy.init()
    try:
        rclpy.spin(ImageDegrader())
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
