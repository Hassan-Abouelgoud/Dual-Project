# Dual Project

> **CSE 429: Computer Vision and Pattern Recognition**  
> Department of Computer Science and Engineering, Egypt-Japan University of Science and Technology (E-JUST)  
> Instructor: Dr. Ahmed Gomaa  
> Teaching assistants: Eng. Rowida Elsayed, Eng. Menna Abdelawi, Eng. Sara Basheer

**Status:** 🟡 In progress. Paper A is trained, tested and running in ROS 2. Paper B is in progress.

---

## Table of Contents

- [Overview](#overview)
- [Team](#team)
- [Paper A: YOLOv10](#paper-a-yolov10)
- [Paper B: Vision-Guided Cooperative Manipulation](#paper-b-vision-guided-cooperative-manipulation)
- [Comparison](#comparison)
- [Getting Started](#getting-started)
- [Conclusion and Future Work](#conclusion-and-future-work)
- [Deliverables](#deliverables)
- [References](#references)

---

## Overview

This project covers two papers: **YOLOv10** (Paper A) and **Vision-Guided Cooperative Manipulation** (Paper B). Both are vision-based methods: YOLOv10 is a deep-learning object detector that runs in real time, and Paper B is a pipeline in which two mobile robots use camera input to carry an object together. We summarize each paper, implement parts of both, and compare the two approaches.

## Team

| Name | ID | Paper Review |
|------|----|--------------|
| Hassan Abouelgoud | 120230083 | [Link](reviews/Hassan.md) |
| Ahmed Rashed | 120230263 | [Link](reviews/Ahmed-Rashed.md) |
| Mairoun Meachel | 120230136 | [Link](reviews/Mairoun.md) |
| Mohamed Ahmed | 120230118 | [Link](reviews/Mohamed.md) |
| Nouran Wael | 120230140 | [Link](reviews/Nouran.md) |
| Mariem Farouk | 120230034 | [Link](reviews/Mariem.md) |

Each member writes their paper review independently. Implementation and evaluation are shared.

## Paper A: YOLOv10

| | |
|---|---|
| **Title** | YOLOv10: Real-Time End-to-End Object Detection |
| **Authors** | Ao Wang, Hui Chen, Lihao Liu, Kai Chen, Zijia Lin, Jungong Han, Guiguang Ding (Tsinghua University) |
| **Venue / Year** | NeurIPS 2024 |
| **Paper link** | [arXiv 2405.14458](https://arxiv.org/abs/2405.14458) · [NeurIPS proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/file/c34ddd05eb089991f06f3c5dc36836e0-Paper-Conference.pdf) |
| **Official code** | [THU-MIG/yolov10](https://github.com/THU-MIG/yolov10) |
| **Code folder** | [`paper_a/`](paper_a/) |
| **Team** | Hassan Abouelgoud, Ahmed Rashed, Mairoun Meachel |

### Problem
**Goal:** Detect objects in real time without the NMS (non-maximum suppression) post-processing step.  
**Input:** An image or a camera stream.  
**Output:** Bounding boxes, class labels and confidence scores.

YOLO detectors predict many overlapping boxes per object, and NMS removes the duplicates. NMS adds latency and depends on hand-tuned settings, so the detector is not truly end-to-end.

### Approach
- **NMS-free training (consistent dual assignments):** the model has a one-to-many head and a one-to-one head during training. Only the one-to-one head is used at inference, so no NMS is needed. A consistent matching metric keeps the two heads aligned.
- **Efficiency-driven design:** a lighter classification head, spatial-channel decoupled downsampling, and compact blocks in redundant stages.
- **Accuracy-driven design:** large 7×7 depthwise kernels in deep stages and partial self-attention (PSA) at the lowest-resolution stage.

| Variant | Params (M) | FLOPs (G) | AP (%) | Latency (ms) |
|---------|-----------|-----------|--------|--------------|
| N | 2.3 | 6.7 | 38.5 | 1.84 |
| S | 7.2 | 21.6 | 46.3 | 2.49 |
| M | 15.4 | 59.1 | 51.1 | 4.74 |
| B | 19.1 | 92.0 | 52.5 | 5.74 |
| L | 24.4 | 120.3 | 53.2 | 7.28 |
| X | 29.5 | 160.4 | 54.4 | 10.70 |

*COCO results reported in the paper. Latency was measured on a T4 GPU with TensorRT FP16.*

### Implementation
- **Implemented by us:** YOLOv10-N trained from scratch on Kaggle (no pretrained weights), exported to ONNX, and run in a ROS 2 node. The node reads the camera of a simulated TurtleBot3 in Gazebo and publishes the detections and an annotated image.
- **Existing libraries used:** PyTorch, ONNX Runtime, `cv_bridge` and `vision_msgs`. A second ROS 2 package runs `.pt` weights through `ultralytics`.
- **Challenges and solutions:**
  - Kaggle sessions are limited in time, so training was resumed from checkpoints over 8 sessions (25.6 hours).
  - Gazebo's plain objects are not COCO objects, so we added a real photo of a bus and people to the scene.
  - Our laptops have no GPU, so the node runs on the CPU at about 4 FPS.

### Dataset
- **Training and testing:** 30,000 images from COCO 2017, split into 27,000 for training, 1,500 for validation and 1,500 for testing.
- **Extra tests, without further training:** TiROD (small mobile robot) and UA-DETRAC (traffic cameras).

### Experiments and Results

| Experiment | mAP@50 | mAP@50:95 | Speed |
|------------|--------|-----------|-------|
| Paper, YOLOv10-N on COCO val2017 | – | 38.5% | 1.84 ms (T4, TensorRT) |
| Ours, YOLOv10-N on our COCO test split | 36.7% | 24.7% | 10.1 ms end to end (T4, PyTorch) |
| Ours, TiROD quick test (100 images) | 26.6% | 18.2% | 11.0 ms (T4, ONNX Runtime) |
| Ours, UA-DETRAC quick test (100 images) | 77.7% | 60.1% | 17.1 ms (T4, ONNX Runtime) |
| Ours, ROS 2 node with Gazebo running | – | – | about 4 FPS (laptop CPU) |

Our model used about a quarter of the paper's training images and a fifth of its epochs, and was tested on different images, so the comparison with the paper is not exact. The quick tests are not final results.

- **Videos:** [ROS 2 test](paper_a/results/Video/yolov10n_ros2_turtlebot3_test.mp4), [robot driving](paper_a/results/Video/yolov10n_ros2_turtlebot3_driving_boxes.mp4)
- **Test report:** [output_report.pdf](paper_a/model/testing-1/output_report.pdf)
- **Full results and run steps:** [Paper A README](paper_a/README.md)

![Training curves](paper_a/model/testing-1/training_results/training_curves.png)

## Paper B: Vision-Guided Cooperative Manipulation

| | |
|---|---|
| **Title** | Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators |
| **Authors** | Muteb Hojayj Aljohani, Mohammed Abdel-Nasser, Muhammad Faizan Mysorewala (King Fahd University of Petroleum & Minerals) |
| **Venue / Year** | Journal of Undergraduate Research International (JURI), vol. 2(3B), pp. 74–81, 2026 |
| **Paper link** | [DOI 10.64589/juri/231576](https://doi.org/10.64589/juri/231576) |
| **Official code** | Not listed in the paper (the algorithms are in its Supplementary Information, S1–S3) |
| **Code folder** | [`paper_b/`](paper_b/) |
| **Team** | Mohamed Ahmed, Nouran Wael, Mariem Farouk |

### Problem
**Goal:** Let two low-cost mobile manipulators grasp and carry a long cylindrical object together, using only their onboard RGB cameras.  
**Input:** The 1280×720 RGB camera stream of each robot.  
**Output:** Robot motion, arm and gripper commands, with grasping, lifting and placing synchronized between the two robots.

Existing cooperative-transport systems often depend on external tracking, depth sensors, pre-built maps or direct robot-to-robot messaging. This paper aims for a lightweight pipeline on commodity hardware.

### Approach
- **Vision:** color-based HSV thresholding with OpenCV finds a blue stripe at each end of the cylinder (alignment) and a red rim (approach). A proportional controller steers each robot using the detected centroid.
- **Event-driven synchronization:** each robot runs in its own software thread on one host computer. Three bilateral barriers (grip, lift, place) make each robot wait for its partner before continuing, so no direct robot-to-robot messaging is needed.
- **Task phases:** blue lateral alignment, red rim approach, synchronized gripping, cooperative lifting, sideways transport (1.0 m), coordinated placement and gripper release.
- **Hardware in the paper:** two DJI RoboMaster EP Core robots (Mecanum chassis, two-joint arm, pneumatic gripper, RGB camera) controlled through the RoboMaster Python SDK.

| Study | Result reported in the paper |
|-------|------------------------------|
| Repeatability (5 trials, fixed positions) | 100% success, mean task time 65.26 ± 1.65 s |
| Generalization (6 initial configurations) | 100% success, task time 50.8–86.5 s, mean 73.08 s |
| Grip synchronization latency | 6 s or less for symmetric starts, about 22 s for asymmetric starts |

The authors list these limitations: dependence on tuned HSV thresholds, fixed transport conditions and a single-host coordination architecture.

### Implementation
- **Existing code used:** _To be confirmed_
- **Planned:** reproduce the pipeline (HSV detection, proportional control and event-based synchronization) in a simulation, if the physical robots are not available.
- **Implemented by us:** _To be completed_
- **Challenges and solutions:** _To be completed_

### Dataset
The paper does not use a dataset. It evaluates the system through physical trials: 5 repeatability trials and 6 initial-position configurations on a flat floor under fluorescent lighting. Our own test setup: _to be completed_.

### Experiments and Results
**Success criteria:** _To be completed_

| Experiment | Metric | Result |
|------------|--------|--------|
| Repeatability | Success rate, task time | – |
| Initial-position generalization | Success rate, grip synchronization latency | – |
| Our implementation | Success rate, task time | – |

_Sample outputs will be added here._

## Comparison

A comparison between the two papers is in [`comparison/`](comparison/README.md).

## Getting Started

> Paper A runs as described in its [README](paper_a/README.md#how-to-run). The Paper B and shared evaluation commands below are planned and not implemented yet.

### Repository Structure

```
Dual-Project/
├── README.md
├── requirements.txt
├── .gitignore
├── assets/               # Figures for this README
├── data/
│   └── README.md         # Dataset files stay local
├── paper_a/
│   ├── README.md
│   ├── proposal_paper_a.md
│   ├── model/            # Evaluation notebook, test report, training results
│   ├── results/Video/    # ROS 2 demo videos
│   └── ros2/             # ONNX model, ROS 2 nodes, simulation files
├── paper_b/
│   ├── README.md
│   ├── model.py
│   ├── train.py
│   └── results/
├── common/
│   ├── dataset.py
│   └── evaluate.py
├── comparison/
│   └── README.md
├── reviews/
│   └── [Name].md
└── docs/
    ├── README.md
    └── proposal.md
```

### File Distribution

| Members | Responsibility | Files |
|---------|----------------|-------|
| Hassan Abouelgoud, Ahmed Rashed, Mairoun Meachel | Paper A (YOLOv10) | `paper_a/` |
| Mohamed Ahmed, Nouran Wael, Mariem Farouk | Paper B | `paper_b/` |
| Everyone | Shared files | `common/`, `comparison/`, `docs/`, `assets/`, `data/`, `README.md`, `requirements.txt` |
| Everyone | Individual review | `reviews/[Name].md`  |

### Installation

```bash
git clone https://github.com/Hassan-Abouelgoud/Dual-Project.git
cd Dual-Project
python3 -m venv --system-site-packages venv      # lets Python find the ROS 2 packages
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Usage

```bash
# Paper A: run the detector in ROS 2 (setup steps are in paper_a/README.md)
python paper_a/ros2/yolov10n_onnx/yolov10_ros2_node.py --ros-args -p publish_image:=true -p use_sim_time:=true

# Paper B (planned)
python paper_b/train.py --data data/
python common/evaluate.py --method b --weights path/to/weights
```

## Conclusion and Future Work

_To be completed after the experiments._

## Deliverables

Completed:

- [x] Proposals: [Paper A](paper_a/proposal_paper_a.md), [Paper B](paper_b/proposal_paper_b.md) (10%)
- [x] Paper A code, trained model and documentation
- [x] Paper A results and test report
- [x] Paper A ROS 2 demo, with videos

Remaining:

- Paper B code, results and documentation
- PDF project report in the repository
- Individual paper reviews
- Poster and presentation slides (40%)
- 2-minute summary video
- Live demo (encouraged)

## References

1. A. Wang, H. Chen, L. Liu, K. Chen, Z. Lin, J. Han, G. Ding. "YOLOv10: Real-Time End-to-End Object Detection." NeurIPS 2024. https://arxiv.org/abs/2405.14458
2. M. H. Aljohani, M. Abdel-Nasser, M. F. Mysorewala. "Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators." Journal of Undergraduate Research International 2(3B), 74–81 (2026). https://doi.org/10.64589/juri/231576
3. T.-Y. Lin et al. "Microsoft COCO: Common Objects in Context." ECCV 2014 (dataset used by YOLOv10).
4. YOLOv10 official code: https://github.com/THU-MIG/yolov10
