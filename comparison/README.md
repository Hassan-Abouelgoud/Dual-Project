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
| Stated limitations | No large-scale pretraining (e.g. Objects365) and a small accuracy gap of the NMS-free model against NMS-based training | Tuned HSV thresholds, fixed conditions, single-host coordination |

## Discussion

**What they share.** Both are vision modules for a robot: a camera image goes in, and a decision comes out (boxes in Paper A, a stripe centroid and area in Paper B). Both ran in ROS 2 with Gazebo, and both were tested with degraded images.

**What we observed.**
- Paper A (learned): our YOLOv10-N reached 36.7% mAP50 on our COCO test split, and fell sharply on robot-camera data (TiROD 26.6% mAP50) and under motion blur (4.8%).
- Paper B (classical): with a median filter and adjusted HSV limits, the pipeline matched perfect vision in nominal light and succeeded in dark light and noise where the paper's thresholds fail. Strong blur stayed the weak case.
- In both, blur was the hardest degradation for robot data. The two experiments are not directly comparable: different tasks, metrics and test sizes (100 images per dataset for Paper A's robustness test, one seed per pose for Paper B).

**Trade-off.** The learned detector handles many object classes without hand-set thresholds but needs training data and compute (about 4 FPS on a laptop CPU in our ROS node). The color pipeline is very cheap (about 7 ms per frame) but only finds what its thresholds describe, so it breaks when the light changes. Which is better depends on the task, and this comparison is qualitative.
