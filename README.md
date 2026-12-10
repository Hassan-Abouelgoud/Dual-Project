# Dual Project

> **CSE 429: Computer Vision and Pattern Recognition**  
> Department of Computer Science and Engineering, Egypt-Japan University of Science and Technology (E-JUST)  
> Instructor: Dr. Ahmed Gomaa  
> Teaching assistants: Eng. Rowida Elsayed, Eng. Menna Abdelawi, Eng. Sara Basheer

**Status:** 🟡 In progress. Both papers are selected.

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
- **Existing code used:** [THU-MIG/yolov10](https://github.com/THU-MIG/yolov10) and pretrained weights (to be confirmed).
- **Planned:** a ROS 2 node that subscribes to a simulated camera in Gazebo, runs YOLOv10 (start with the N or S variant) and publishes the detections and an annotated image.
- **Implemented by us:** _To be completed_
- **Challenges and solutions:** _To be completed_

### Dataset
The paper trains and evaluates on COCO. For our demo we will test on images from the Gazebo simulation. Dataset details and any fine-tuning data: _To be completed_.

### Experiments and Results
**Success criteria:** _To be completed_

| Experiment | Metric | Result |
|------------|--------|--------|
| Baseline | AP, latency | – |
| Our implementation | AP, latency | – |
| Parameter study (model size N / S / M) | AP, latency | – |

_Sample outputs will be added here._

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

> The structure and commands below are the planned layout. Will be updated once the code is done.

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
│   ├── model.py
│   ├── train.py
│   └── results/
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
│   └── member1.md ... member6.md
└── docs/
    ├── README.md
    └── proposal.md
```

### File Distribution

| Members | Responsibility | Files |
|---------|----------------|-------|
| Hassan Abouelgoud, Ahmed Rashed, Mairoun Meachel | Paper A (YOLOv10) | `paper_a/` |
| Mohamed Ahmed, Nouran Wael, Mariem Farouk | Paper B | `paper_b/` |
| Everyone | Shared files (agree with the team before editing) | `common/`, `comparison/`, `docs/`, `assets/`, `data/`, `README.md`, `requirements.txt` |
| Everyone | Individual review | `reviews/member[N].md` (own file only) |

### Installation

```bash
git clone https://github.com/Hassan-Abouelgoud/Dual-Project.git
cd Dual-Project
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Usage

```bash
# Train
python paper_a/train.py --data data/
python paper_b/train.py --data data/

# Evaluate
python common/evaluate.py --method a --weights path/to/weights
python common/evaluate.py --method b --weights path/to/weights
```

## Conclusion and Future Work

_To be completed after the experiments._

## Deliverables

- [ ] 1-page proposal (10%)
- [ ] GitHub repository with code and documentation (50%)
- [ ] PDF project report in the repository (part of the 50%)
- [ ] Individual paper reviews
- [ ] Poster (poster and slides together: 40%)
- [ ] Presentation slides
- [ ] 2-minute summary video
- [ ] Live demo (encouraged)

## References

1. A. Wang, H. Chen, L. Liu, K. Chen, Z. Lin, J. Han, G. Ding. "YOLOv10: Real-Time End-to-End Object Detection." NeurIPS 2024. https://arxiv.org/abs/2405.14458
2. M. H. Aljohani, M. Abdel-Nasser, M. F. Mysorewala. "Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators." Journal of Undergraduate Research International 2(3B), 74–81 (2026). https://doi.org/10.64589/juri/231576
3. T.-Y. Lin et al. "Microsoft COCO: Common Objects in Context." ECCV 2014 (dataset used by YOLOv10).
4. YOLOv10 official code: https://github.com/THU-MIG/yolov10
