# Comparison: YOLOv10 vs. Vision-Guided Cooperative Manipulation

The two papers solve different tasks, so this page compares their approaches rather than their benchmark scores.

| Aspect | Paper A: YOLOv10 | Paper B: Cooperative manipulation |
|--------|------------------|-----------------------------------|
| Task | Real-time object detection | Two robots grasp and carry an object together |
| Vision method | Deep neural network | HSV color thresholding with OpenCV |
| Uses deep learning | Yes | No |
| Input | Image or camera stream | RGB camera stream from each robot |
| Output | Boxes, classes and scores | Robot motion, arm and gripper commands |
| Evaluation | COCO: AP, latency | Physical trials: success rate, task time, synchronization latency |
| Hardware in the paper | T4 GPU | Two DJI RoboMaster EP Core robots |
| Stated limitations | _To be completed_ | Tuned HSV thresholds, fixed conditions, single-host coordination |

## Discussion

_To be completed after the experiments._
