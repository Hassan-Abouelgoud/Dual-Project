---
pagetitle: CSE 429 Project Report
---

<div class="titleblock">

# Vision for Robots: YOLOv10 Detection and Vision-Guided Cooperative Manipulation

**CSE 429: Computer Vision and Pattern Recognition**\
Department of Computer Science and Engineering, Egypt-Japan University of Science and Technology (E-JUST)\
Instructor: Dr. Ahmed Gomaa

| Paper A: YOLOv10 | Paper B: Cooperative manipulation |
|---|---|
| Hassan Abouelgoud (120230083) | Mohamed Ahmed (120230118) |
| Ahmed Rashed (120230263) | Nouran Wael (120230140) |
| Mairoun Meachel (120230136) | Mariem Mohamed (120230034) |

Repository: https://github.com/Hassan-Abouelgoud/Dual-Project

</div>

## 1. Introduction

Robots depend on their cameras. This project studies two vision methods for robots, one learned and one classical, and asks the same question of both: how well does the vision module work when the image is not perfect?

- **Paper A: YOLOv10** (Wang et al., NeurIPS 2024) is a real-time object detector that removes the non-maximum suppression (NMS) post-processing step. We trained its smallest model, YOLOv10-N, ran it in a ROS 2 node on a simulated TurtleBot3, and tested how it behaves on robot-camera data and on degraded images.
- **Paper B: Vision-Guided Cooperative Manipulation** (Aljohani, Abdel-Nasser and Mysorewala, JURI 2026) lets two mobile manipulators grasp and carry a cylinder together using only camera input, with colour thresholding (HSV) for detection. We rebuilt the task in simulation, kept the paper's vision as a baseline, and improved it by changing only the vision module.

Sections 2 and 3 describe each paper and our results. Section 4 compares them, and Section 5 concludes.

## 2. Paper A: YOLOv10

### 2.1 The paper in short

YOLO detectors predict many overlapping boxes per object, and NMS removes the duplicates. NMS adds latency and depends on hand-tuned settings. YOLOv10 changes this in two ways.

- **NMS-free training with consistent dual assignments.** During training the model has a one-to-many head (rich supervision) and a one-to-one head. Only the one-to-one head is used at inference, so no NMS is needed. A consistent matching metric keeps the two heads aligned.
- **Holistic efficiency-accuracy design.** A lighter classification head, spatial-channel decoupled downsampling and compact blocks in redundant stages reduce cost. Large 7×7 depthwise kernels and partial self-attention (PSA) at the lowest-resolution stage recover accuracy.

The paper reports, on COCO, 38.5 AP at 1.84 ms for the N model and 46.3 AP at 2.49 ms for the S model (Tesla T4, TensorRT FP16). The authors name two limitations: no large-scale pretraining, and a small accuracy gap of the NMS-free model against NMS-based training.

### 2.2 Our implementation

- **Training.** YOLOv10-N was trained from scratch, without pretrained weights, on Kaggle. We used 30,000 COCO 2017 images split into 27,000 for training, 1,500 for validation and 1,500 for testing. Kaggle sessions are limited in time, so training was resumed from checkpoints over 8 sessions (about 25.6 hours) and ran for 100 epochs. The paper trains for 500 epochs on the full dataset, so our model saw about a quarter of the images and a fifth of the epochs.
- **Export.** The trained model was exported to ONNX (about 9 MB).
- **ROS 2 node.** A ROS 2 Python node reads the camera of a simulated TurtleBot3 in Gazebo, runs the ONNX model, and publishes an annotated image and a `Detection2DArray` message with the detections. It uses ONNX Runtime, `cv_bridge` and `vision_msgs`. A second package runs `.pt` weights through `ultralytics`.
- **Challenges.** Gazebo's plain objects are not COCO objects, so we added a real photo of a bus and people to the scene to prove the chain works. Our laptops have no GPU, so the node runs on the CPU at about 4 FPS.

![Training curves of YOLOv10-N: loss, validation accuracy, precision and recall, learning rate, latency and epoch time over 100 epochs.](../paper_a/model/testing-1/training_results/training_curves.png){width=94%}

![The ROS 2 detector running on the camera of the simulated robot in Gazebo.](../assets/gazebo_detection_demo.png){width=70%}

### 2.3 Results

| Experiment | mAP@50 | mAP@50:95 | Speed |
|---|---|---|---|
| Paper, YOLOv10-N on COCO val2017 | – | 38.5% | 1.84 ms (T4, TensorRT) |
| Ours, YOLOv10-N on our COCO test split | 36.7% | 24.7% | 10.1 ms end to end (T4, PyTorch) |
| Ours, TiROD quick test (100 images) | 26.6% | 18.2% | 11.0 ms (T4, ONNX Runtime) |
| Ours, UA-DETRAC quick test (100 images) | 77.7% | 60.1% | 17.1 ms (T4, ONNX Runtime) |
| Ours, ISR RGB-D, 2,500 images, 6 classes | 71.1% | 45.6% | 12.5 ms (2× T4, ONNX Runtime FP16) |
| Ours, ROS 2 node with Gazebo running | – | – | about 4 FPS (laptop CPU) |

The comparison with the paper is not exact: we trained on less data and for fewer epochs, and tested on different images. TiROD is recorded with the camera of a tiny mobile robot, so it is the closest to a TurtleBot3. UA-DETRAC shows traffic scenes. ISR RGB-D contains indoor robot-camera images, evaluated on the six classes it shares with COCO (person, chair, toilet, tv, laptop, sink). The ISR split and its overlap with COCO were not verified.

**Robustness.** Each test image was also degraded five ways: brightness reduced to 30% (low light), horizontal motion blur of 15 pixels, Gaussian noise with standard deviation 25, JPEG quality 20, and a 9×9 Gaussian blur with sigma 2.

| mAP@50 (%) | Original | Low light | Motion blur | Noise | JPEG | Gaussian blur |
|---|---|---|---|---|---|---|
| TiROD (100 images) | 26.6 | 19.7 | **4.8** | 13.9 | 19.0 | 21.5 |
| UA-DETRAC (100 images) | 77.7 | 63.3 | 63.7 | **52.1** | 68.5 | 74.7 |
| ISR RGB-D (2,500 images) | 71.1 | 62.5 | 43.3 | **20.2** | 43.7 | 66.0 |

Bold marks the most harmful condition. On the robot dataset TiROD, motion blur removes about 82% of the accuracy. On UA-DETRAC and ISR, noise is the most harmful (about 33% and 72% lost), and Gaussian blur is always the mildest. Plausible reasons are that small robot-camera objects are smeared into the background by blur, and that noise hides fine detail in scenes with many small objects. We did not test these explanations. The TiROD and UA-DETRAC tests are quick tests on 100 images and are not final results.

**Jetson Nano limits.** The exported model is about 9 MB. In the ISR run, peak GPU memory was 197 MB and peak RAM about 2.3 GB, within a 3 GB budget, so the model should fit the 4 GB of a Jetson Nano. FP32 and FP16 outputs matched on the 20 images that were checked (49 of 49 detections). Speed was measured on Tesla T4 GPUs, not on a Jetson, so the speed on the device is not known.

### 2.4 Limitations

We trained on a fraction of COCO for a fraction of the epochs, the robustness tests on TiROD and UA-DETRAC use only 100 images, and there is no speed measurement on a real Jetson. The simulated scene needed a real photo because Gazebo's default objects are not COCO classes.

## 3. Paper B: Vision-Guided Cooperative Manipulation

### 3.1 The paper in short

Two low-cost mobile manipulators find a long cylindrical object using colour thresholding: a blue stripe at each end for alignment and a red rim for approach. A proportional controller steers each robot using the detected centroid. Three bilateral barriers (grip, lift, place) make each robot wait for its partner, so the two robots stay synchronized without direct messaging. The paper reports 100% success in 5 repeatability trials (65.26 ± 1.65 s) and in 6 initial configurations. The authors list three limitations: tuned HSV thresholds, fixed transport conditions and a single-host architecture.

### 3.2 Our implementation

We rebuilt the task in ROS 2 Jazzy and Gazebo Harmonic: two mobile manipulators, a 1.2 m pipe with blue bands and red rims, a camera at 1280×720 and 15 Hz, a task state machine with barriers, and an experiment runner. Trials run in lockstep with the simulator, so results do not depend on the speed of the computer. Three pipelines are compared:

- **Baseline:** the paper's vision (HSV thresholds, largest contour, centroid and area) and its controller.
- **Oracle:** the simulator's true poses and masks, with the same controller. It is the upper bound.
- **Improved:** our change, restricted to the vision module.

Fairness rules apply to every comparison. For example, one technique is tested at a time against the baseline, tuning uses only development start poses, frames are split by sequence and never at random, and no pipeline may exceed the baseline's speed limits.

We tested 32 techniques in preprocessing, segmentation, feature estimation and control (the log is in `results/technique_log.csv`). Two were adopted. The final pipeline is a 5×5 median filter followed by HSV limits of S ≥ 100 and V ≥ 20, then the baseline's largest contour, centroid and area, the baseline controller, and an area stop at 12,700 px². A distance estimator that looked best on recorded frames made the robot stop too early in the simulation loop, so it was removed after an ablation. A learned detector was skipped by the team.

![The final vision pipeline. Green boxes are the parts changed from the paper's baseline.](../paper_b/vision-guided-coop-manipulation/results/12_report/F1_overview.png){width=100%}

### 3.3 Results

The frozen pipeline was run once on the held-out test set: the paper's fixed position and its configurations T6 to T11 (one seed per pose, five seeds at the fixed position).

| Experiment | Baseline | Improved | Oracle |
|---|---|---|---|
| Repeatability, fixed position, 5 seeds | 5/5, 51.2 ± 0.6 s | 5/5, 51.2 ± 0.6 s | 5/5, 51.2 ± 0.6 s |
| Robustness, six degraded conditions | 3/5 (`noise_3` not runnable) | 6/6 | |

Generalization to the poses T6 to T11 succeeded in all 18 trials (6 poses × 3 pipelines). The grip latency grows with how asymmetric the start is, with the same slope for all three pipelines (about 35 s per metre), as in the paper. So the latency is set by geometry, not by vision.

Perception was also measured offline on 28 test sequences per condition.

| Condition | Detection rate, baseline → improved | False positives, baseline → improved |
|---|---|---|
| dim_1 | 0.90 → 0.98 | 0 → 0 |
| dim_2 | 0.00 → 0.98 | 0 → 0 |
| dim_3 | 0.00 → 0.96 | 0 → 0 |
| noise_2 | 0.98 → 0.98 | 0.44 → 0 |
| noise_3 | 0.97 → 0.98 | 1.00 → 0 |
| blur_3 | 0.73 → 0.69 | 0 → 0 |

![Robustness at the fixed position: success (left) and stop distance against the grasp window (right). n/r means not run.](../paper_b/vision-guided-coop-manipulation/results/12_report/F8_robustness.png){width=100%}

In nominal light the improved pipeline equals the baseline and the oracle, because the baseline already works there. In dark light and noise the improved pipeline succeeds where the baseline fails (in `dim_2` the baseline never sees the stripe and the trial times out). The improved pipeline costs about 7.3 ms per frame (median, one laptop), well inside a 66 ms budget.

### 3.4 Limitations

- **Blur is the weakness left.** The median filter removes part of a strongly blurred thin rim: detection drops by 1 to 5 points, and in `blur_3` the robots take 25 s longer. On the development poses, `blur_2` fails on half the poses for both pipelines.
- **Few trials.** One seed per pose means only large differences can be significant. The 16 paired degraded trials favour the improved pipeline (2 only the improved succeeded, 0 only the baseline), but McNemar's p = 0.5, which is not significant.
- **Simulation only.** The simulator's images are cleaner than a real camera's, so thresholds would need re-tuning on real images.
- **Not done.** An independent reproduction by another team member, and cost measurements on other laptops.

## 4. Comparison

| Aspect | Paper A: YOLOv10 | Paper B: Cooperative manipulation |
|---|---|---|
| Task | Real-time object detection | Two robots grasp and carry an object together |
| Vision method | Deep neural network | HSV colour thresholding with OpenCV |
| Learning | Yes, trained on COCO | No |
| Input | Image or camera stream | RGB camera stream from each robot |
| Output | Boxes, classes and scores | Robot motion, arm and gripper commands |
| Evaluation | AP on COCO and robot datasets, latency | Task success, task time, perception rates |
| Cost per frame (our measurements) | 11 to 17 ms per image on a T4 GPU in our tests, about 4 FPS on a laptop CPU in ROS | about 7 ms on a laptop CPU |
| Stated limitations | No large-scale pretraining, small NMS-free accuracy gap | Tuned HSV thresholds, fixed conditions, single host |

**What they share.** Both are vision modules whose output drives a robot, both ran in ROS 2 with Gazebo, and both were tested with degraded images. In both, blur was the hardest degradation for robot data.

**Trade-off.** The learned detector handles many object classes without hand-set thresholds, but it needs training data and compute. The colour pipeline is very cheap, but it only finds what its thresholds describe and breaks when the light changes. The two experiments are not directly comparable, because the tasks, metrics and test sizes differ.

## 5. Conclusion and future work

**Paper A.** YOLOv10-N, trained from scratch on a 30,000-image COCO subset, reached 36.7% mAP@50 and 24.7% mAP@50:95 on our test split and ran in a ROS 2 pipeline on a simulated robot. The NMS-free design works in a real-time robot pipeline. Tests on robot-camera and traffic data showed that image quality is the limit: motion blur cut TiROD from 26.6% to 4.8% mAP@50, and noise cut UA-DETRAC from 77.7% to 52.1%. The model file is about 9 MB and its memory use should fit a 4 GB Jetson Nano, but its speed there is unknown.

**Paper B.** Changing only the vision module (a median filter and adjusted HSV limits) matched the baseline and perfect vision in nominal light and succeeded in dark light and noise where the baseline failed. Strong blur is still a weakness.

**Together.** A learned detector and a classical colour pipeline fail in the same place: degraded images, above all blur. Robustness to image quality, rather than raw speed, is the main open problem for both.

**Future work.** Paper A: train longer and on more data, add blur, noise and brightness augmentation, and measure speed on a real Jetson. Paper B: a blur-aware filter or a learned detector, more seeds, and tuning on real camera images.

## 6. Repository and reproducibility

The repository contains both papers and their history.

| Folder | Content |
|---|---|
| `paper_a/` | Training notebooks and results, the ONNX model, the ROS 2 packages, the Gazebo scene and demo videos |
| `paper_b/vision-guided-coop-manipulation/` | The ROS 2 workspace (`coop_sim`, `coop_task`, `coop_vision`, `coop_eval`), configs, results of every stage, the decision log and the final report |
| `reviews/` | The individual paper reviews |
| `comparison/` | The comparison of the two papers |

Paper B was developed in its own repository and was merged into this one with all 76 of its commits, 17 branches and 4 tags (see "Repository History" in the README). Paper A runs on ROS 2 Lyrical with Python 3.14; its steps are in `paper_a/README.md`. Paper B runs in WSL2 on Ubuntu 24.04 with ROS 2 Jazzy and Gazebo Harmonic; its steps are in `paper_b/README.md`. The two papers target different ROS 2 releases, so they run in separate environments.

## References

1. A. Wang, H. Chen, L. Liu, K. Chen, Z. Lin, J. Han, G. Ding. "YOLOv10: Real-Time End-to-End Object Detection." NeurIPS 2024. https://arxiv.org/abs/2405.14458
2. M. H. Aljohani, M. Abdel-Nasser, M. F. Mysorewala. "Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators." Journal of Undergraduate Research International 2(3B), 74–81 (2026). https://doi.org/10.64589/juri/231576
3. T.-Y. Lin et al. "Microsoft COCO: Common Objects in Context." ECCV 2014.
4. F. Pasti, R. De Monte, D. Dalle Pezze, G. A. Susto, N. Bellotto. "TiROD: Tiny Robotics Dataset and Benchmark for Continual Object Detection." arXiv:2409.16215.
