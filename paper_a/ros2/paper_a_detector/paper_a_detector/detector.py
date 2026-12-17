"""Detector interface for Paper A.

Agree this interface with Person 1. Every detector has one method:

    detect(frame_bgr) -> list of (x1, y1, x2, y2, label, score)

where frame_bgr is an OpenCV image (numpy array, BGR, uint8) and the box
coordinates are pixels. detector_node.py picks one with the `detector`
parameter ("placeholder" or "yolov10").
"""

import numpy as np


class PlaceholderDetector:
    """Returns one fixed box in the middle of the image.

    It only exists so the whole pipeline (camera -> node -> annotated image)
    can be tested before the real model is ready.
    """

    def detect(self, frame_bgr):
        h, w = frame_bgr.shape[:2]
        x1, y1 = int(w * 0.35), int(h * 0.35)
        x2, y2 = int(w * 0.65), int(h * 0.65)
        return [(x1, y1, x2, y2, 'placeholder', 0.99)]


class YoloV10Detector:
    """YOLOv10 through the ultralytics package, CPU inference.

    The model is loaded once here. If `model` is a bare file name that does
    not exist yet (e.g. "yolov10n.pt"), ultralytics downloads it into the
    current working directory on first use.
    """

    def __init__(self, model='yolov10n.pt', conf=0.25, device='cpu', imgsz=640):
        # Imported here so the placeholder still works where ultralytics
        # is not installed.
        from ultralytics import YOLO

        self.model = YOLO(model)
        self.names = self.model.names
        self.conf = float(conf)
        self.device = device
        self.imgsz = int(imgsz)

        # Warm-up run so the first real frame does not pay the setup cost.
        self.detect(np.zeros((self.imgsz, self.imgsz, 3), dtype=np.uint8))

    def detect(self, frame_bgr):
        # ultralytics treats numpy arrays as BGR, which is what we have.
        result = self.model.predict(
            frame_bgr, conf=self.conf, device=self.device,
            imgsz=self.imgsz, verbose=False)[0]

        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return []

        xyxy = boxes.xyxy.cpu().numpy()
        scores = boxes.conf.cpu().numpy()
        classes = boxes.cls.cpu().numpy().astype(int)

        detections = []
        for (x1, y1, x2, y2), score, cls in zip(xyxy, scores, classes):
            detections.append((int(x1), int(y1), int(x2), int(y2),
                               str(self.names[cls]), float(score)))
        return detections
