"""ROS 2 node: subscribe to the camera, run a detector, publish an annotated image.

Parameters
  detector      "yolov10" (default) or "placeholder"
  model         YOLO weights, default "yolov10n.pt". A relative path that does
                not exist in the current directory is resolved against the
                workspace root (e.g. ~/ros2_ws), so the weights are downloaded
                there once and reused.
  conf          confidence threshold, default 0.25
  image_topic   default /camera/image_raw
  output_topic  default /detections/image
  use_sim_time  built into every ROS 2 node; set it to true with Gazebo so the
                image-stamp -> publish delay compares sim-time stamps with sim time.

Frames go through a one-frame input slot: the subscription callback only
stores the newest image, and a worker thread runs the detector on whatever is
newest when it becomes free. Older frames are dropped (and counted), so a slow
model never builds up a backlog.

Every 2 s (wall clock) the node logs: processed FPS, received FPS, dropped
frames, average inference time, average processing time (receive -> publish,
wall clock) and the average delay from the image header stamp to publish
(node clock = sim time when use_sim_time is true).
"""
import os
import threading
import time
from pathlib import Path

import cv2
import rclpy
from cv_bridge import CvBridge
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Image
from vision_msgs.msg import (BoundingBox2D, Detection2D, Detection2DArray,
                             ObjectHypothesisWithPose)

from paper_a_detector.detector import PlaceholderDetector, YoloV10Detector

LOG_PERIOD_S = 2.0


def workspace_root():
    """Return the colcon workspace root (parent of install/), else the cwd."""
    try:
        from ament_index_python.packages import get_package_share_directory
        p = Path(get_package_share_directory('paper_a_detector')).resolve()
        for parent in p.parents:
            if parent.name == 'install':
                return parent.parent
    except Exception:  # noqa: BLE001 - fall back to cwd
        pass
    return Path.cwd()


def resolve_model_path(model):
    """Keep absolute or existing paths; put bare names in the workspace root."""
    p = Path(os.path.expanduser(model))
    if p.is_absolute() or p.exists():
        return str(p)
    return str(workspace_root() / p)


class DetectorNode(Node):
    def __init__(self):
        super().__init__('detector_node')
        self.declare_parameter('image_topic', '/camera/image_raw')
        self.declare_parameter('output_topic', '/detections/image')
        self.declare_parameter('detections_topic', '/detections')
        self.declare_parameter('detector', 'yolov10')
        self.declare_parameter('model', 'yolov10n.pt')
        self.declare_parameter('conf', 0.25)

        in_topic = self.get_parameter('image_topic').value
        out_topic = self.get_parameter('output_topic').value
        det_topic = self.get_parameter('detections_topic').value
        kind = str(self.get_parameter('detector').value).lower()
        model = str(self.get_parameter('model').value)
        conf = float(self.get_parameter('conf').value)

        self.bridge = CvBridge()
        # The model is loaded once, here, before any frame is processed.
        if kind == 'placeholder':
            self.detector = PlaceholderDetector()
        elif kind == 'yolov10':
            model_path = resolve_model_path(model)
            self.get_logger().info(f'Loading YOLOv10 model {model_path} (conf={conf})')
            t = time.perf_counter()
            self.detector = YoloV10Detector(model=model_path, conf=conf)
            self.get_logger().info(
                f'Model loaded in {time.perf_counter() - t:.1f} s '
                f'({len(self.detector.names)} classes)')
        else:
            raise ValueError(f"detector must be 'placeholder' or 'yolov10', got '{kind}'")

        # One-frame input slot shared by the callback and the worker thread.
        self._cv = threading.Condition()
        self._latest = None          # (msg, receive_time) or None
        self._running = True

        self._stats_lock = threading.Lock()
        self._reset_stats()
        self._warned_clock = False

        # Depth 1 at the middleware level too; best effort is compatible with
        # both reliable and best-effort camera publishers.
        qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT,
                         history=HistoryPolicy.KEEP_LAST, depth=1)
        self.sub = self.create_subscription(Image, in_topic, self.on_image, qos)
        self.pub = self.create_publisher(Image, out_topic, 10)
        self.det_pub = self.create_publisher(Detection2DArray, det_topic, 10)

        # Stats timer on the steady (wall) clock, so it fires every 2 real
        # seconds whatever the Gazebo real-time factor is.
        self.create_timer(LOG_PERIOD_S, self._log_stats,
                          clock=Clock(clock_type=ClockType.STEADY_TIME))

        self._worker = threading.Thread(target=self._work, daemon=True)
        self._worker.start()

        sim = self.get_parameter('use_sim_time').value
        self.get_logger().info(
            f'detector={kind}, listening on {in_topic}, publishing on {out_topic}, '
            f'use_sim_time={sim}')

    # ------------------------------------------------------------------ input
    def on_image(self, msg):
        with self._cv:
            replaced = self._latest is not None
            self._latest = (msg, time.perf_counter())
            self._cv.notify()
        with self._stats_lock:
            self.received += 1
            if replaced:
                self.dropped += 1

    # ----------------------------------------------------------------- worker
    def _work(self):
        while True:
            with self._cv:
                while self._latest is None and self._running:
                    self._cv.wait(timeout=0.5)
                if not self._running:
                    return
                msg, t_recv = self._latest
                self._latest = None
            try:
                self._process(msg, t_recv)
            except Exception as e:  # noqa: BLE001 - keep the node alive
                self.get_logger().error(f'frame processing failed: {e!r}')

    def _process(self, msg, t_recv):
        frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

        t_inf = time.perf_counter()
        detections = self.detector.detect(frame)
        infer_ms = (time.perf_counter() - t_inf) * 1000.0

        for x1, y1, x2, y2, label, score in detections:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, f'{label} {score:.2f}', (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        out = self.bridge.cv2_to_imgmsg(frame, encoding='bgr8')
        out.header = msg.header
        self.pub.publish(out)
        self.det_pub.publish(self._make_detections(msg.header, detections))

        proc_ms = (time.perf_counter() - t_recv) * 1000.0
        delay_ms = self._stamp_delay_ms(msg)
        with self._stats_lock:
            self.frames += 1
            self.infer_ms += infer_ms
            self.proc_ms += proc_ms
            self.last_dets = len(detections)
            if delay_ms is not None:
                self.delay_ms += delay_ms
                self.delay_n += 1

    def _make_detections(self, header, detections):
        arr = Detection2DArray()
        arr.header = header
        for x1, y1, x2, y2, label, score in detections:
            det = Detection2D()
            det.header = header
            box = BoundingBox2D()
            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            if hasattr(box.center, 'position'):
                box.center.position.x = cx
                box.center.position.y = cy
            else:
                box.center.x = cx
                box.center.y = cy
            box.size_x = float(x2 - x1)
            box.size_y = float(y2 - y1)
            det.bbox = box
            hyp = ObjectHypothesisWithPose()
            hyp.hypothesis.class_id = str(label)
            hyp.hypothesis.score = float(score)
            det.results.append(hyp)
            arr.detections.append(det)
        return arr

    def _stamp_delay_ms(self, msg):
        stamp = Time.from_msg(msg.header.stamp)
        if stamp.nanoseconds == 0:
            return None
        delay_ms = (self.get_clock().now() - stamp).nanoseconds / 1e6
        # Below zero or above 10 s means the node clock and the camera stamps
        # use different time sources (usually use_sim_time is false).
        if delay_ms < 0 or delay_ms > 10_000:
            if not self._warned_clock:
                self.get_logger().warning(
                    f'Image stamp and node clock differ by {delay_ms:.0f} ms. '
                    'With Gazebo, start the node with use_sim_time:=true.')
                self._warned_clock = True
            return None
        return delay_ms

    # ------------------------------------------------------------------ stats
    def _reset_stats(self):
        self.frames = 0
        self.received = 0
        self.dropped = 0
        self.infer_ms = 0.0
        self.proc_ms = 0.0
        self.delay_ms = 0.0
        self.delay_n = 0
        self.last_dets = 0
        self.t0 = time.monotonic()

    def _log_stats(self):
        with self._stats_lock:
            elapsed = time.monotonic() - self.t0
            n = self.frames
            received = self.received
            if n == 0:
                self._reset_stats()
                line = None
            else:
                delay = (f'{self.delay_ms / self.delay_n:.1f} ms'
                         if self.delay_n else 'n/a')
                line = (f'FPS {n / elapsed:.1f} (in {received / elapsed:.1f}, '
                        f'dropped {self.dropped}) | inference {self.infer_ms / n:.1f} ms | '
                        f'processing {self.proc_ms / n:.1f} ms | '
                        f'stamp->publish {delay} | detections {self.last_dets}')
                self._reset_stats()
        if line is None:
            self.get_logger().warning(
                f'no frames processed in the last {elapsed:.1f} s '
                f'(received {received}). Is Gazebo playing?')
        else:
            self.get_logger().info(line)

    def stop(self):
        with self._cv:
            self._running = False
            self._cv.notify_all()
        self._worker.join(timeout=2.0)


def main(args=None):
    rclpy.init(args=args)
    node = DetectorNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.stop()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
