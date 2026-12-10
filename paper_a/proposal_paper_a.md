# Project Proposal: Real-Time Object Detection with YOLOv10 for a Simulated ROS 2 Robot

**Course:** CSE 429, Computer Vision and Pattern Recognition  
**Team (Paper A):** Hassan Abouelgoud, Ahmed Rashed, Mairoun Meachel

## Problem Statement

**Goal:** Study YOLOv10 (Wang et al., NeurIPS 2024), a real-time object detector that needs no NMS post-processing, and test whether it works as the vision module of a mobile robot in simulation.

- **Input:** An RGB image, or the live camera stream of a simulated TurtleBot3 in Gazebo.
- **Output:** Bounding boxes, class labels and confidence scores, published as ROS 2 messages together with an annotated image.

## Approach

1. **Review and understand** the paper: consistent dual assignments (one-to-many and one-to-one heads) that remove NMS, plus the efficiency-driven and accuracy-driven design changes.
2. **Run and evaluate** the official YOLOv10 model with COCO-pretrained weights.
3. **Integrate with ROS 2:** a node subscribes to the simulated camera topic, runs YOLOv10, and publishes detections and an annotated image. The robot runs in Gazebo on ROS 2 Jazzy.
4. **Compare** YOLOv10 with a naive classical baseline (HSV color thresholding), and compare YOLOv10 model sizes against each other.

## Experiments and Results

**Datasets**
- **COCO val2017** (5,000 images) for standard evaluation.
- **Our own Gazebo set:** frames captured from the simulated robot camera in a world with everyday objects, annotated by hand. Target: about 200 images. Protocol: vary object positions, distances and lighting, then split them into validation and test sets.

**Existing code used:** the official YOLOv10 repository (THU-MIG/yolov10) with pretrained weights, ROS 2, the TurtleBot3 Gazebo packages and OpenCV.

**Implemented by us:** the ROS 2 detection node and launch file, the Gazebo world, the annotation and evaluation scripts, the latency measurement, and the HSV baseline.

**Experiments**

| # | Experiment | Metrics |
|---|------------|---------|
| 1 | YOLOv10-N, S and M on COCO val2017 | AP, latency |
| 2 | Pretrained YOLOv10 on our Gazebo set (no fine-tuning) | AP, precision, recall |
| 3 | HSV color-threshold baseline on the Gazebo set | Precision, recall |
| 4 | Parameter study: model size, confidence threshold, input resolution, lighting | AP, FPS |
| 5 | End-to-end ROS 2 pipeline, camera to published detection | FPS, delay |
| 6 | Qualitative analysis of successes and failures | Example figures |

If experiment 2 is weak, we fine-tune on part of our Gazebo set and repeat it.

**Success** means that:
- the ROS 2 pipeline runs end to end and shows live detections in a demo,
- COCO AP for each variant comes within about 2 points of the value reported in the paper,
- YOLOv10 clearly beats the HSV baseline on the Gazebo set,
- the pipeline runs at an interactive frame rate on our hardware (target: at least 10 FPS).

**Expected and uncertain outcomes.** We expect COCO accuracy close to the paper's, and latency that grows with model size. We are unsure how well a model trained on real photos transfers to simulated objects, and whether our laptops can run Gazebo and the detector together at real-time speed.
