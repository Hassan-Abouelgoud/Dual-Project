# [Project Title]: YOLOv10 and [Paper B Name]

> **CSE 429: Computer Vision and Pattern Recognition**
> Department of Computer Science and Engineering, Egypt-Japan University of Science and Technology (E-JUST)
> Instructor: Dr. Ahmed Gomaa

**Status:** 🟡 Paper selection in progress

<!-- Replace everything in [brackets] and delete these comments before submission. -->

---

## Table of Contents

- [Overview](#overview)
- [Team](#team)
- [Paper A: YOLOv10](#paper-a-yolov10)
- [Paper B](#paper-b-name)
- [Comparison](#comparison)
- [Getting Started](#getting-started)
- [Conclusion and Future Work](#conclusion-and-future-work)
- [Deliverables](#deliverables)
- [References](#references)

---

## Overview

This project covers two papers: **YOLOv10** (Paper A) and **[Paper B Name]** (Paper B). [1–2 sentences on the topic and why it matters.]

<!-- Teaser figure: save it as assets/teaser.png and uncomment the line below. -->
<!-- ![Project teaser](assets/teaser.png) -->

## Team

| Name | ID | Paper Review |
|------|----|--------------|
| Hassan Abouelgoud | 120230083 | [Link](reviews/member1.md) |
| Ahmed Rashed | 120230263 | [Link](reviews/member2.md) |
| Mairoun Meachel | 120230136 | [Link](reviews/member3.md) |
| Mohamed Ahmed | 120230118 | [Link](reviews/member4.md) |
| Nouran Wael | 120230140 | [Link](reviews/member5.md) |
| Mariem Farouk | 120230034 | [Link](reviews/member6.md) |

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
- **Implemented by us:** [TBD]
- **Challenges and solutions:** [TBD]

### Dataset
The paper trains and evaluates on COCO. For our demo we will test on images from the Gazebo simulation. Dataset details and any fine-tuning data: [TBD].

### Experiments and Results
**Success criteria:** [TBD]

| Experiment | Metric | Result |
|------------|--------|--------|
| Baseline | AP, latency | – |
| Our implementation | AP, latency | – |
| Parameter study (model size N / S / M) | AP, latency | – |

[Sample outputs, including successes and failures, and what they show.]

## Paper B: [Name]

| | |
|---|---|
| **Title** | [TBD] |
| **Authors** | [TBD] |
| **Venue / Year** | [TBD] |
| **Paper link** | [TBD] |
| **Official code** | [TBD] |
| **Code folder** | [`paper_b/`](paper_b/) |
| **Team** | Mohamed Ahmed, Nouran Wael, Mariem Farouk |

### Problem
**Goal:** [TBD]  
**Input:** [TBD]  
**Output:** [TBD]

### Approach
[Key idea, pipeline and architecture.]

### Implementation
- **Existing code used:** [TBD]
- **Implemented by us:** [TBD]
- **Challenges and solutions:** [TBD]

### Dataset
[Name, source, size, split and preprocessing.]

### Experiments and Results
**Success criteria:** [TBD]

| Experiment | Metric | Result |
|------------|--------|--------|
| Baseline | [TBD] | – |
| Our implementation | [TBD] | – |
| Parameter study | [TBD] | – |

[Sample outputs, including successes and failures, and what they show.]

## Comparison

A comparison between the two papers is in [`comparison/`](comparison/README.md).

## Getting Started

> The structure and commands below are the planned layout. Update them once the code exists.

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
git clone [repository-url]
cd [repository-name]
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
python common/evaluate.py --method a --weights [path]
python common/evaluate.py --method b --weights [path]
```

## Conclusion and Future Work

[Main findings, limitations and ideas for improvement.]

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
2. [Paper B citation]
3. [Datasets]
4. [External code and libraries]
