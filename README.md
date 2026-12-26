# Dual Project

> **CSE 429: Computer Vision and Pattern Recognition**  
> Department of Computer Science and Engineering, Egypt-Japan University of Science and Technology (E-JUST)  
> Instructor: Dr. Ahmed Gomaa  
> Teaching assistants: Eng. Rowida Elsayed, Eng. Menna Abdelawi, Eng. Sara Basheer

> **For the teaching assistants:** [`TA_GUIDE.md`](TA_GUIDE.md) lists everything the course asks for and where to find it.

**Status:** 🟢 Both papers are implemented and evaluated. Paper A (YOLOv10-N) is trained, tested on four datasets and running in ROS 2. Paper B (cooperative manipulation) is complete through its final test-set evaluation, report and demo video, and was merged into this repository on 2026-12-24 with its full history. Still open: the PDF project report, slides, poster, video and individual reviews (see [Deliverables](#deliverables)).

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
- [Repository History](#repository-history)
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
| Mariem Mohamed | 120230034 | [Link](reviews/Mariem.md) |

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
- **Extra tests, without further training:** TiROD (small mobile robot), UA-DETRAC (traffic cameras) and ISR RGB-D (2,500 indoor robot-camera images, evaluated on 6 classes shared with COCO: person, chair, toilet, tv, laptop, sink). The ISR split and its overlap with COCO were not verified.

### Experiments and Results

| Experiment | mAP@50 | mAP@50:95 | Speed |
|------------|--------|-----------|-------|
| Paper, YOLOv10-N on COCO val2017 | – | 38.5% | 1.84 ms (T4, TensorRT) |
| Ours, YOLOv10-N on our COCO test split | 36.7% | 24.7% | 10.1 ms end to end (T4, PyTorch) |
| Ours, TiROD quick test (100 images) | 26.6% | 18.2% | 11.0 ms (T4, ONNX Runtime) |
| Ours, UA-DETRAC quick test (100 images) | 77.7% | 60.1% | 17.1 ms (T4, ONNX Runtime) |
| Ours, ISR RGB-D clean (2,500 images, 6 classes) | 71.1% | 45.6% | 12.5 ms (2× T4, ONNX Runtime FP16) |
| Ours, ROS 2 node with Gazebo running | – | – | about 4 FPS (laptop CPU) |

**Robustness on ISR RGB-D (mAP@50, same 2,500 images degraded five ways):** clean 71.1%, low light 62.5%, motion blur 43.3%, Gaussian noise 20.2%, JPEG compression 43.7%, Gaussian blur 66.0%. Noise removes about 72% of the accuracy and motion blur about 39%; Gaussian blur costs only 7%. Peak memory in this test was 197 MB of GPU memory and about 2.3 GB of RAM, inside a 3 GB budget. Details and data: [`paper_a/model/testing-2/`](paper_a/model/testing-2/).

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
| **Code folder** | [`paper_b/vision-guided-coop-manipulation/`](paper_b/vision-guided-coop-manipulation/) (imported repository), [`paper_b/`](paper_b/) (proposal and notes) |
| **Team** | Mohamed Ahmed, Nouran Wael, Mariem Mohamed |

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
- **Implemented by us:** the paper's task rebuilt in simulation with ROS 2 Jazzy and Gazebo Harmonic (two robots, event-driven barriers, trial runner and logging), the paper's HSV pipeline as the **baseline**, an **oracle** (true poses from the simulator) as the upper bound, and an improved vision module. Only the vision module changes between baseline and improved, under fairness rules R1 to R8.
- **Improved pipeline (frozen as `vision-final`):** a 5×5 median filter, adjusted HSV ranges (S ≥ 100, V ≥ 20), then the baseline's largest contour, centroid and area, with the baseline controller and an area stop at 12,700 px². The ellipse distance estimator tried in Stage 7 is not in the final pipeline.
- **Existing libraries used:** ROS 2 Jazzy, Gazebo Harmonic (`ros-jazzy-ros-gz`), OpenCV, `cv_bridge`, NumPy, pandas, Matplotlib.
- **Challenges and solutions:** the grasp works only if the robot stops 0.135 to 0.145 m from the rim, so stop distance is measured against that window. Some conditions cannot be run by the baseline (for example strong noise). Every decision is logged in [`decisions.md`](paper_b/vision-guided-coop-manipulation/docs/decisions.md).
- **Final evaluation:** the frozen pipeline (`vision-final`) was run once on the held-out test set (fixed position, configurations T6 to T11, six degraded conditions), together with offline perception tests on 28 test sequences per condition. A written report and a side-by-side demo video are included.
- **Plan, stage files and status:** [plan](paper_b/vision-guided-coop-manipulation/docs/plan/README.md), [results per stage](paper_b/vision-guided-coop-manipulation/docs).

### Dataset
The paper does not use a dataset. It evaluates the system through physical trials: 5 repeatability trials and 6 initial-position configurations on a flat floor under fluorescent lighting.

Our own data is recorded in the simulator: a ground-truth set of 570 sequences and 371,612 stored frames (8.4 GB) under several lightings and image conditions (noise, blur, JPEG, dimming). It is **not in Git** and is kept on one team member's laptop. See [`dataset.md`](paper_b/vision-guided-coop-manipulation/docs/dataset.md).

### Experiments and Results
**Success criteria:** see the plan, section 4 (metrics), in [`docs/plan/README.md`](paper_b/vision-guided-coop-manipulation/docs/plan/README.md). The baseline is the paper's method and the oracle uses the simulator's true poses.

**Test set (frozen pipeline, one run, short protocol: one seed per pose, five at the fixed position):**

| Experiment | Baseline | Improved | Oracle |
|------------|----------|----------|--------|
| Repeatability, fixed position, 5 seeds | 5/5, 51.2 ± 0.6 s | 5/5, 51.2 ± 0.6 s | 5/5, 51.2 ± 0.6 s |
| Robustness, six degraded conditions | 3/5 (missed grasp in `dim_1`, timeout in `dim_2`; `noise_3` not runnable) | 6/6 | |

**Perception on 28 test sequences per condition (detection rate, baseline → improved):** `dim_2` 0.00 → 0.98, `dim_3` 0.00 → 0.96, `dim_1` 0.90 → 0.98. False positives in `noise_2` 0.44 → 0 and in `noise_3` 1.00 → 0. Strong blur gets slightly worse (`blur_3` 0.73 → 0.69).

**Reading the results:**
- Generalization (poses T6 to T11): all 18 trials succeeded (6 poses × 3 pipelines). Grip latency grows with how asymmetric the start is, as in the paper, with the same slope for all three pipelines, so it is set by geometry, not by vision.
- In nominal light the improved pipeline equals both the baseline and the oracle. Nothing can be gained there, because the baseline already works.
- In dark light and noise, the improved pipeline succeeds where the baseline fails.
- The improved pipeline costs about 7.3 ms per frame (median, one laptop), well inside the 66 ms budget.
- **Blur is the weakness left:** the median filter removes part of a strongly blurred thin rim, and `blur_3` takes 25 s longer.
- Differences in success counts are not statistically significant (McNemar p = 0.5 over 16 pairs). With one seed per pose, only large effects can be significant. The simulator's images are cleaner than a real camera's.

Full report: [`docs/report.md`](paper_b/vision-guided-coop-manipulation/docs/report.md). Stage 11 numbers: [`stage11_results.md`](paper_b/vision-guided-coop-manipulation/docs/stage11_results.md). Tables and figures: [`results/12_report/`](paper_b/vision-guided-coop-manipulation/results/12_report/). Demo video: [`demo.mp4`](paper_b/vision-guided-coop-manipulation/results/12_demo/demo.mp4).

- **Demo video:** the Gazebo demo of the task is [`demo.mp4`](paper_b/vision-guided-coop-manipulation/results/12_demo/demo.mp4). A new Paper B simulation video goes in [`paper_b/results/Video/`](paper_b/results/) (same pattern as Paper A's `paper_a/results/Video/`), linked here.

## Comparison

A comparison between the two papers is in [`comparison/`](comparison/README.md).

## Getting Started

> Paper A runs as described in its [README](paper_a/README.md#how-to-run). Paper B runs in WSL2 (Ubuntu 24.04), as described in [`paper_b/README.md`](paper_b/README.md#how-to-run). The files in `common/` are empty placeholders from the project template. The real evaluation code is in `paper_a/model/` (notebooks) and `paper_b/vision-guided-coop-manipulation/cv_ws/src/coop_eval/`.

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
│   ├── proposal_paper_b.md
│   ├── model.py          # Template placeholder, not used by the simulation code
│   ├── train.py          # Template placeholder, not used by the simulation code
│   ├── results/
│   └── vision-guided-coop-manipulation/   # Imported Paper B repository, full history
│       ├── cv_ws/        # ROS 2 packages: coop_sim, coop_task, coop_vision, coop_eval
│       ├── configs/
│       ├── docs/         # Plan, paper, decisions, stage results
│       ├── results/      # Logs and figures per experiment
│       └── setup/        # WSL2 installers
├── common/
│   ├── dataset.py
│   └── evaluate.py
├── comparison/
│   └── README.md
├── report/
│   ├── Project_Report.pdf   # Project report, both papers
│   └── Project_Report.md    # Its source
├── reviews/
│   └── [Name].md
├── docs/
│   ├── README.md
│   ├── Poster_A3.png    # Poster (also as a PDF)
│   ├── Summary_Video.mp4  # Project summary video
│   └── proposal.md
└── TA_GUIDE.md          # Where to find everything the course asks for
```

### File Distribution

| Members | Responsibility | Files |
|---------|----------------|-------|
| Hassan Abouelgoud, Ahmed Rashed, Mairoun Meachel | Paper A (YOLOv10) | `paper_a/` |
| Mohamed Ahmed, Nouran Wael, Mariem Mohamed | Paper B | `paper_b/` (code in `paper_b/vision-guided-coop-manipulation/`) |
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

# Paper B: build the ROS 2 workspace (inside WSL2, see paper_b/README.md for the full setup)
cd paper_b/vision-guided-coop-manipulation/cv_ws
colcon build --symlink-install && source install/setup.bash
ros2 run coop_eval preflight      # before every long batch of trials

# Paper B: one trial in the simulator, then the evaluation commands (full list in paper_b/README.md)
ros2 run coop_task run_experiment --launch --pipeline configs/pipelines/improved.yaml --poses D1 --conditions nominal --seeds 0 --out results/try
```

## Conclusion and Future Work

**Paper A (YOLOv10).** We trained YOLOv10-N from scratch on a 30,000-image COCO subset and ran it in ROS 2 on a simulated robot. It reached 36.7% mAP50 and 24.7% mAP50-95 on our test split, against the paper's 38.5% AP at full scale (we used about a quarter of the images and a fifth of the epochs, so the comparison is not exact). The NMS-free design works in a real-time robot pipeline. Quick tests on robot-camera and traffic data showed that image quality is the limit: motion blur cut accuracy on the robot dataset (TiROD) from 26.6% to 4.8% mAP50, and noise cut the traffic dataset (UA-DETRAC) from 77.7% to 52.1%. The model file is 9.3 MB and used about 2.4 GB in our test, so it fits a 4 GB Jetson Nano, but its speed there was not measured.

**Paper B (cooperative manipulation).** Changing only the vision module (a 5×5 median filter and adjusted HSV limits) matched the paper's baseline and the oracle in nominal light, and succeeded in dark light and noise where the baseline failed (detection in `dim_2` from 0.00 to 0.98). Strong blur is still a weakness.

**Together.** A learned detector and a classical color pipeline fail in the same place: degraded images, above all blur. Both are cheap enough for a small robot, so robustness to image quality, not raw speed, is the main open problem.

**Limitations.** Several tests are short (100 images per dataset for Paper A's robustness tests; one seed per pose for Paper B), so only large differences are reliable. Paper A was trained on less data and for fewer epochs than the paper, and we have no real Jetson speed measurement. Paper B ran only in simulation, whose images are cleaner than a real camera's.

**Future work.** Paper A: train longer and on more data, add blur, noise and brightness augmentation, and measure speed on a real Jetson. Paper B: a blur-aware filter or a learned detector, more seeds, and tuning on real camera images.

## Deliverables

Completed:

- [x] Proposals: [Paper A](paper_a/proposal_paper_a.md), [Paper B](paper_b/proposal_paper_b.md) (10%)
- [x] Paper A code, trained model and documentation
- [x] Paper A results and test report
- [x] Paper A ROS 2 demo, with videos
- [x] Paper B code, simulation, baseline and improved vision pipeline
- [x] Paper B final test-set evaluation, [report](paper_b/vision-guided-coop-manipulation/docs/report.md) and [demo video](paper_b/vision-guided-coop-manipulation/results/12_demo/demo.mp4)
- [x] PDF project report covering both papers: [`report/Project_Report.pdf`](report/Project_Report.pdf) (source: [`Project_Report.md`](report/Project_Report.md))
- [x] Poster: [`docs/Poster_A3.png`](docs/Poster_A3.png) and [`docs/Poster_A3.pdf`](docs/Poster_A3.pdf) (A3, portrait)
- [x] Presentation slides: [`Dual-Project presentetion.pptx`](Dual-Project%20presentetion.pptx) (repository root)
- [x] Summary video (2:50, 1080p): [`docs/Summary_Video.mp4`](docs/Summary_Video.mp4)
- [x] Guide for the teaching assistants: [`TA_GUIDE.md`](TA_GUIDE.md)
- [x] Paper reviews written so far: [Hassan](reviews/Hassan.md), [Mairoun](reviews/Mairoun.md)

Remaining (not in the repository yet):

- Individual paper reviews: four of the six files in [`reviews/`](reviews/) (Ahmed Rashed, Mohamed, Nouran, Mariem) are still empty templates. Each member writes their own.
- Live demo (encouraged)

## Repository History

Paper B was developed in its own repository, [Mohamed-AhmedThe/vision-guided-coop-manipulation](https://github.com/Mohamed-AhmedThe/vision-guided-coop-manipulation), and was moved into this repository on 2026-12-24 **with all of its commits**: 76 commits, 17 branches and 4 tags, by Mohamed-AhmedThe, Nouran Wael and Mariem Mohamed (her commits are under the names `mariamfarouk17` and `mariam farouk`). Authors, dates and messages are unchanged. Only the file paths changed: everything now lives under `paper_b/vision-guided-coop-manipulation/`.

| Original | In this repository |
|----------|--------------------|
| branch `stage-12-report` (the final state) | merged into this repository's `main` with its full history, including its own `main` |
| all 17 branches, e.g. `stage-10-combined` | `import-paper-b/<original name>`, e.g. `import-paper-b/stage-10-combined` |
| tags `env-v1.0`, `env-v1.1`, `baseline-v1.0`, `vision-final` | `paper-b-env-v1.0`, `paper-b-env-v1.1`, `paper-b-baseline-v1.0`, `paper-b-vision-final` |
| commit hashes | rewritten, because the paths moved. The old and new hash of every commit is in [`paper_b/import_commit_map.txt`](paper_b/import_commit_map.txt). (`docs/commit_ids.md` inside the Paper B folder is a different, earlier mapping from 2026-12-21.) |

```bash
git log paper_b/vision-guided-coop-manipulation          # Paper B history
git log import-paper-b/stage-10-combined                  # one original branch
git show paper-b-vision-final                             # the frozen vision pipeline
```

The branches `paper-a`, `paper-b` and `ahmed-mohamed` were not changed. Their work (including Mairoun's ISR evaluation and review, and Ahmed's training results) is now also merged into `main`, together with Paper B and the documentation described above. In this repository the tag `paper-b-vision-final` replaces `vision-final` in the Paper B instructions.

## References

1. A. Wang, H. Chen, L. Liu, K. Chen, Z. Lin, J. Han, G. Ding. "YOLOv10: Real-Time End-to-End Object Detection." NeurIPS 2024. https://arxiv.org/abs/2405.14458
2. M. H. Aljohani, M. Abdel-Nasser, M. F. Mysorewala. "Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators." Journal of Undergraduate Research International 2(3B), 74–81 (2026). https://doi.org/10.64589/juri/231576
3. T.-Y. Lin et al. "Microsoft COCO: Common Objects in Context." ECCV 2014 (dataset used by YOLOv10).
4. YOLOv10 official code: https://github.com/THU-MIG/yolov10
5. Paper B implementation (source repository, history kept): https://github.com/Mohamed-AhmedThe/vision-guided-coop-manipulation
