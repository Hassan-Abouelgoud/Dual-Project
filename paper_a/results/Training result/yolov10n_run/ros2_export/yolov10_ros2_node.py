#!/usr/bin/env python3
"""YOLOv10 (NMS-free, ONNX) detector node for ROS 2 (Humble / Iron / Jazzy).
Subscribes : sensor_msgs/Image            (param image_topic)
Publishes  : vision_msgs/Detection2DArray  /detections
             sensor_msgs/Image             /detections_image  (only if publish_image:=true)
"""
import os
import cv2
import numpy as np
import onnxruntime as ort
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose

SIZE, PAD = 640, 114


class Yolov10Node(Node):
    def __init__(self):
        super().__init__("yolov10_detector")
        here = os.path.dirname(os.path.abspath(__file__))
        self.declare_parameter("model_path", os.path.join(here, "yolov10n.onnx"))
        self.declare_parameter("labels_path", os.path.join(here, "labels.txt"))
        self.declare_parameter("image_topic", "/camera/image_raw")
        self.declare_parameter("conf_threshold", 0.25)
        self.declare_parameter("use_gpu", False)
        self.declare_parameter("publish_image", False)
        model_path = self.get_parameter("model_path").value
        providers = ["CPUExecutionProvider"]
        if self.get_parameter("use_gpu").value:
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        self.sess = ort.InferenceSession(model_path, providers=providers)
        self.input_name = self.sess.get_inputs()[0].name
        with open(self.get_parameter("labels_path").value) as f:
            self.labels = [l.strip() for l in f if l.strip()]
        self.conf = float(self.get_parameter("conf_threshold").value)
        self.publish_image = bool(self.get_parameter("publish_image").value)
        self.bridge = CvBridge()
        self.pub = self.create_publisher(Detection2DArray, "detections", 10)
        self.pub_img = self.create_publisher(Image, "detections_image", 10) if self.publish_image else None
        self.create_subscription(Image, self.get_parameter("image_topic").value, self.on_image, qos_profile_sensor_data)
        self.get_logger().info("Loaded %s | providers=%s | topic=%s" % (model_path, self.sess.get_providers(),
                               self.get_parameter("image_topic").value))

    def letterbox(self, img):
        h0, w0 = img.shape[:2]
        r = SIZE / max(h0, w0)
        if r != 1:
            img = cv2.resize(img, (round(w0 * r), round(h0 * r)),
                             interpolation=cv2.INTER_AREA if r < 1 else cv2.INTER_LINEAR)
        h, w = img.shape[:2]
        dw, dh = SIZE - w, SIZE - h
        left, top = dw // 2, dh // 2
        img = cv2.copyMakeBorder(img, top, dh - top, left, dw - left, cv2.BORDER_CONSTANT, value=(PAD, PAD, PAD))
        return img, r, left, top

    def on_image(self, msg):
        bgr = self.bridge.imgmsg_to_cv2(msg, "bgr8")
        h0, w0 = bgr.shape[:2]
        sq, r, left, top = self.letterbox(bgr)
        x = np.ascontiguousarray(sq[:, :, ::-1].transpose(2, 0, 1)[None]).astype(np.float32) / 255.0
        det = self.sess.run(None, {self.input_name: x})[0][0]            # (300, 6)
        det = det[det[:, 4] >= self.conf]
        out = Detection2DArray()
        out.header = msg.header
        for x1, y1, x2, y2, score, cls in det:
            x1 = float(np.clip((x1 - left) / r, 0, w0)); x2 = float(np.clip((x2 - left) / r, 0, w0))
            y1 = float(np.clip((y1 - top) / r, 0, h0)); y2 = float(np.clip((y2 - top) / r, 0, h0))
            if x2 <= x1 or y2 <= y1:
                continue
            d = Detection2D()
            d.header = msg.header
            d.bbox.center.position.x = (x1 + x2) / 2.0
            d.bbox.center.position.y = (y1 + y2) / 2.0
            d.bbox.size_x = x2 - x1
            d.bbox.size_y = y2 - y1
            hyp = ObjectHypothesisWithPose()
            hyp.hypothesis.class_id = self.labels[int(cls)] if int(cls) < len(self.labels) else str(int(cls))
            hyp.hypothesis.score = float(score)
            d.results.append(hyp)
            out.detections.append(d)
            if self.pub_img is not None:
                cv2.rectangle(bgr, (int(x1), int(y1)), (int(x2), int(y2)), (0, 200, 0), 2)
                cv2.putText(bgr, "%s %.2f" % (hyp.hypothesis.class_id, score), (int(x1), max(12, int(y1) - 4)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0), 1)
        self.pub.publish(out)
        if self.pub_img is not None:
            self.pub_img.publish(self.bridge.cv2_to_imgmsg(bgr, "bgr8", header=msg.header))


def main():
    rclpy.init()
    node = Yolov10Node()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
