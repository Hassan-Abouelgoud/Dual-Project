"""Seeded Gaussian camera noise: /<ns>/camera/image_raw -> /<ns>/camera/image.

Gazebo's own camera noise is unusable here (decision D11): its strength is wrong
and it cannot be seeded. The noise of a frame depends only on (seed, robot,
frame time stamp), so the same trial always gets the same noise.
"""
import zlib

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image

from coop_task.sim_control import load_params

SHIFT = 256  # the noise field is this much larger than the image, in both directions


class NoiseModel:
    """Crops a fixed noise field at a random offset per frame (about 10x faster than new noise)."""

    def __init__(self, width, height, std, seed=0, stream=""):
        self.key = (int(seed), zlib.crc32(stream.encode()))
        rng = np.random.default_rng(self.key)
        self.w, self.h = width, height
        self.field = np.clip(np.rint(rng.normal(0, 255 * std, (height + SHIFT, width + SHIFT, 3))),
                             -127, 127).astype(np.int8)

    def apply(self, img, stamp_ns):
        dy, dx = np.random.default_rng((*self.key, int(stamp_ns))).integers(0, SHIFT + 1, 2)
        return cv2.add(img, self.field[dy:dy + self.h, dx:dx + self.w], dtype=cv2.CV_8U)


class CameraNoise(Node):
    def __init__(self):
        super().__init__("camera_noise")
        cam = load_params()["camera"]
        seed = self.declare_parameter("seed", 0).value
        self.model = NoiseModel(cam["width"], cam["height"], cam["noise_std"], seed, self.get_namespace())
        self.bridge = CvBridge()
        self.pub = self.create_publisher(Image, "camera/image", 10)
        self.create_subscription(Image, "camera/image_raw", self.on_image, 10)  # reliable (D5)

    def on_image(self, msg):
        s = msg.header.stamp
        out = self.model.apply(self.bridge.imgmsg_to_cv2(msg, "bgr8"), s.sec * 10**9 + s.nanosec)
        out = self.bridge.cv2_to_imgmsg(out, "bgr8")
        out.header = msg.header
        self.pub.publish(out)


def main():
    rclpy.init()
    try:
        rclpy.spin(CameraNoise())
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
