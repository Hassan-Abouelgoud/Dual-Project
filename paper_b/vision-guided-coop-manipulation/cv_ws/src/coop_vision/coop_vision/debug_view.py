"""Shows what a pipeline sees: mask, contour, centroid, image centre, the +-30 px band, area and phase.

    ros2 run coop_vision debug_view --pipeline configs/pipelines/baseline.yaml --robot r1
    ... --save out.mp4     # write a video instead of opening a window

Watches /<robot>/camera/image next to a running trial. It runs its own copy of the pipeline, so it
cannot disturb the trial. It starts in Phase 1 and follows the controller's rule for Phase 2; press r
(or use --phase 2) to set the phase by hand. The oracle cannot be shown (it needs the simulator's truth).
"""
import argparse

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image

from coop_vision.loader import load_pipeline

BAND = 30


def draw(bgr, m, phase, cue, centre=640):
    img = bgr.copy()
    colour = (255, 160, 0) if cue == "blue" else (0, 0, 255)
    if m.mask is not None:
        on = m.mask > 0
        img[on] = (0.4 * img[on] + 0.6 * np.array((0, 255, 0))).astype(np.uint8)
        cs, _ = cv2.findContours(m.mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cs:
            cv2.drawContours(img, [max(cs, key=cv2.contourArea)], -1, colour, 2)
    h = img.shape[0]
    cv2.line(img, (centre, 0), (centre, h), (0, 0, 0), 1)
    for x in (centre - BAND, centre + BAND):
        cv2.line(img, (x, 0), (x, h), (0, 160, 0), 1)
    text = f"phase {phase} ({cue})  "
    if m.detected:
        cv2.drawMarker(img, (int(m.cx), int(m.cy)), (0, 255, 255), cv2.MARKER_CROSS, 30, 2)
        text += f"error {m.cx - centre:+.0f} px  area {m.area:.0f} px2"
    else:
        text += "not detected"
    cv2.putText(img, text, (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2)
    return img


class DebugView(Node):
    def __init__(self, a):
        super().__init__("debug_view")
        self.a, self.phase, self.bridge, self.writer = a, a.phase, CvBridge(), None
        _, self.pipe, self.ctrl = load_pipeline(a.pipeline, {"r1": "left", "r2": "right"}[a.robot])
        self.create_subscription(Image, f"/{a.robot}/camera/image", self.on_image, 10)

    def on_image(self, msg):
        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        bgr, cue = self.bridge.imgmsg_to_cv2(msg, "bgr8"), "blue" if self.phase == 1 else "red"
        m = self.pipe.process(bgr, cue, t)
        img = draw(bgr, m, self.phase, cue)
        if self.phase == 1 and self.ctrl.phase1(m, t)[1]:
            self.phase = 2
        if self.a.save:
            self.writer = self.writer or cv2.VideoWriter(self.a.save, cv2.VideoWriter_fourcc(*"mp4v"), 15,
                                                         (img.shape[1], img.shape[0]))
            self.writer.write(img)
            return
        cv2.imshow(f"{self.a.robot} {self.a.pipeline}", img)
        if cv2.waitKey(1) == ord("r"):
            self.phase = 3 - self.phase
            self.pipe.reset()
            self.ctrl.reset()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pipeline", default="configs/pipelines/baseline.yaml")
    ap.add_argument("--robot", choices=["r1", "r2"], default="r1")
    ap.add_argument("--phase", type=int, choices=[1, 2], default=1)
    ap.add_argument("--save")
    a, _ = ap.parse_known_args()
    rclpy.init()
    node = DebugView(a)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        if node.writer:
            node.writer.release()


if __name__ == "__main__":
    main()
