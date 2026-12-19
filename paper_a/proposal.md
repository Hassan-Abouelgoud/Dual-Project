# Project Proposal: YOLOv10 on a Simulated ROS 2 Robot

**Course:** CSE 429, Computer Vision and Pattern Recognition, E-JUST (Dr. Ahmed Gomaa)
**Team A:** Hassan Abouelgoud (120230083), Ahmed Rashed (120230263), Mairoun Meachel (120230136)
**Paper A:** Wang et al., *YOLOv10: Real-Time End-to-End Object Detection*, NeurIPS 2024

## 1. Goal

Study YOLOv10 and show that it works as the "eyes" of a robot. A simulated TurtleBot3 in Gazebo streams camera images through ROS 2. Our detection node runs YOLOv10 on them and publishes boxes, classes and scores as ROS 2 messages. We also measure how well the model detects objects and how fast it runs.

## 2. Approach

1. **Paper study.** YOLOv10 removes non-maximum suppression at inference by training with consistent dual assignments (one-to-many head for training, one-to-one head for inference), plus efficiency- and accuracy-driven block designs.
2. **Models.** Run the official pretrained YOLOv10-N and YOLOv10-S, and train the same two models on Kaggle (GPU) within the available budget.
3. **ROS 2 + Gazebo.** A ROS 2 Lyrical node subscribes to `/camera/image_raw`, runs the detector, and publishes an annotated image (`/detections/image`) and `vision_msgs/Detection2DArray` (`/detections`). Any trained weights are loaded with one launch argument (`model:=`). A demo scene in Gazebo provides objects the model can recognize.
4. **Baseline.** A simple colour-threshold (HSV) detector on Gazebo frames, to see what the deep model adds.

## 3. Data

- **COCO val2017** (5,000 images, 80 classes) for accuracy.
- About 200 frames captured from the Gazebo camera, labelled by hand, for the simulation test.

## 4. Evaluation plan

| Experiment | Measure |
|---|---|
| Pretrained N and S on COCO val2017 | AP, compared with the paper (N 38.5, S 46.3) |
| Our trained N and S on COCO val2017 | AP, against the pretrained models and the paper |
| N vs S in the ROS 2 node (CPU only) | FPS, inference time (ms), camera-to-output delay |
| Input size (640 vs 320) | speed and accuracy trade-off |
| YOLOv10 vs HSV baseline on Gazebo frames | precision and recall |
| Live demo | robot driven by teleop, detections shown in rqt |

## 5. Success criteria

- The full pipeline (camera, detector, published messages) runs end to end in simulation. **Already working.**
- Pretrained AP reproduced to within about 2 points of the paper.
- YOLOv10 clearly outperforms the HSV baseline on Gazebo frames.
- All speed numbers measured and reported honestly. The laptops have no GPU, so we expect a few FPS on CPU, far below the paper's T4 latencies (N 1.84 ms, S 2.49 ms).

## 6. Expected challenges

Gazebo's plain objects are not recognized by a model trained on real photos, so we add a real-photo billboard to the scene. Training on Kaggle is limited by session time, so our trained models may not reach the paper's AP. We will report whatever we measure.

**Deliverables:** GitHub repository, written report, poster, 2-minute video and live demo.
