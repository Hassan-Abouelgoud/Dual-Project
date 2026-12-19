# Project Proposal: YOLOv10 on a Simulated ROS 2 Robot

**Course:** CSE 429, Computer Vision and Pattern Recognition, E-JUST (Dr. Ahmed Gomaa)  
**Team A:** Hassan Abouelgoud (120230083), Ahmed Rashed (120230263), Mairoun Meachel (120230136)  
**Paper A:** Wang et al., *YOLOv10: Real-Time End-to-End Object Detection*, NeurIPS 2024

## 1. Goal

Study YOLOv10, train its two smallest models (N and S) ourselves on COCO, and test whether they can work as the "eyes" of a robot with the limits of a Jetson Nano. A simulated TurtleBot3 in Gazebo streams camera images through ROS 2. Our detection node runs our trained YOLOv10 on them and publishes boxes, classes and scores as ROS 2 messages.

## 2. Approach

1. **Paper study.** YOLOv10 removes non-maximum suppression at inference by training with consistent dual assignments (one-to-many head for training, one-to-one head for inference), plus efficiency- and accuracy-driven block designs.
2. **Training.** We train YOLOv10-N and YOLOv10-S on COCO on Kaggle (16 GB GPU), within the available session budget. We do not use the official pretrained weights, and the paper's numbers serve only as a reference.
3. **Feasibility test, no fine-tuning.** The trained models are tested on robot-camera datasets under the limits of a Jetson Nano (4 GB memory, batch size 1, FP16). This runs on a laptop or Kaggle. The question is whether the models fit and still work on a real robot, not how to improve them.
4. **ROS 2 + Gazebo.** A ROS 2 Lyrical node subscribes to `/camera/image_raw`, runs the detector, and publishes an annotated image (`/detections/image`) and `vision_msgs/Detection2DArray` (`/detections`). Our trained weights are loaded with one launch argument (`model:=`). A demo scene in Gazebo provides objects the model can recognize.
5. **Baseline.** A simple colour-threshold (HSV) detector on Gazebo frames, to see what the deep model adds.

## 3. Data

- **COCO** (train2017 for training, val2017 with 5,000 images and 80 classes for accuracy).
- **Robot-camera datasets** (images recorded by real robots, names to be finalized): used for testing only, never for training. We use a subset of each, on the classes shared with COCO.
- About 200 frames from the Gazebo camera, labelled by hand, for the simulation test.
- All images use the YOLO standard input size of **640×640**.

## 4. Evaluation plan

| Experiment | Measure |
|---|---|
| Our N and S on COCO val2017 | AP, compared with the paper (N 38.5, S 46.3; reference only) |
| Our N and S on robot-camera datasets (Jetson Nano limits, 640×640, batch 1, FP16) | AP and recall; do the models fit and still work? |
| N vs S: size and memory | params, FLOPs, memory against the 4 GB limit |
| N vs S in the ROS 2 node (laptop CPU) | FPS, inference time (ms), camera-to-output delay |
| YOLOv10 vs HSV baseline on Gazebo frames | precision and recall |
| Live demo | robot driven by teleop, detections shown in rqt |
| *Optional, if time allows:* input size 320 | speed and accuracy trade-off |

## 5. Success criteria

- The full pipeline (camera, detector, published messages) runs end to end in simulation. **Already working.**
- Our trained N and S are evaluated against the paper's COCO numbers, and the gap is reported and explained.
- The models are tested under Jetson Nano limits, with a clear answer on whether they fit.
- YOLOv10 clearly outperforms the HSV baseline on Gazebo frames.
- All speed numbers reported honestly. The laptops have no GPU, so we expect a few FPS on CPU, far below the paper's T4 latencies (N 1.84 ms, S 2.49 ms). Jetson Nano results are tests under its limits, not measurements on the device.

## 6. Expected challenges

Kaggle sessions are limited, so we train for fewer epochs than the paper and expect lower AP. Gazebo's plain objects are not recognized by a model trained on real photos, so we add a real-photo billboard to the scene. We will report whatever we measure.

**Deliverables:** GitHub repository, written report, poster, 2-minute video and live demo.
