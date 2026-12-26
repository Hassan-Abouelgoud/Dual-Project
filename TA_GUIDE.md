# Guide for the Teaching Assistants

This page lists everything the course asks for and where to find it in this repository. Each item links to the file. State of the repository: 2026-12-24.

**Course:** CSE 429, Computer Vision and Pattern Recognition, E-JUST (Dr. Ahmed Gomaa). **Teaching assistants:** Eng. Rowida Elsayed, Eng. Menna Abdelawi, Eng. Sara Basheer.

**Teams**

| Paper | Members |
|-------|---------|
| Paper A: YOLOv10 (NeurIPS 2024) | Hassan Abouelgoud (120230083), Ahmed Rashed (120230263), Mairoun Meachel (120230136) |
| Paper B: Vision-Guided Cooperative Manipulation (JURI 2026) | Mohamed Ahmed (120230118), Nouran Wael (120230140), Mariem Mohamed (120230034) |

## 1. Where is each deliverable?

| What was asked | Where it is | Status |
|----------------|-------------|--------|
| Proposals (10%) | [Paper A](paper_a/proposal_paper_a.md), [Paper B](paper_b/proposal_paper_b.md) | Done |
| Code, Paper A | [`paper_a/`](paper_a/): training and evaluation notebooks in [`paper_a/model/`](paper_a/model/), ROS 2 node in [`paper_a/ros2/`](paper_a/ros2/) | Done |
| Code, Paper B | [`paper_b/vision-guided-coop-manipulation/`](paper_b/vision-guided-coop-manipulation/) (ROS 2 workspace in `cv_ws/`) | Done |
| Experiments and results, Paper A | [README, Paper A section](README.md#paper-a-yolov10), [test report (PDF)](paper_a/model/testing-1/output_report.pdf), [training results](paper_a/model/testing-1/training_results/) | Done |
| Experiments and results, Paper B | [README, Paper B section](README.md#paper-b-vision-guided-cooperative-manipulation), [full report](paper_b/vision-guided-coop-manipulation/docs/report.md), [final test numbers](paper_b/vision-guided-coop-manipulation/docs/stage11_results.md) | Done |
| Comparison of the two papers | [`comparison/README.md`](comparison/README.md) | Done |
| Project report (PDF) | [`report/Project_Report.pdf`](report/Project_Report.pdf) (7 pages, both papers) | Done |
| Poster (40%, with the slides) | [`docs/Poster_A3.png`](docs/Poster_A3.png) and [`docs/Poster_A3.pdf`](docs/Poster_A3.pdf) (A3, portrait) | Done |
| Presentation slides | [`Dual-Project presentetion.pptx`](Dual-Project%20presentetion.pptx) (repository root) | Done |
| Demo videos | Paper A: [ROS 2 test](paper_a/results/Video/yolov10n_ros2_turtlebot3_test.mp4), [robot driving](paper_a/results/Video/yolov10n_ros2_turtlebot3_driving_boxes.mp4). Paper B: [demo.mp4](paper_b/vision-guided-coop-manipulation/results/12_demo/demo.mp4) | Done |
| Individual paper reviews | [`reviews/`](reviews/): written for Hassan and Mairoun. Ahmed Rashed, Mohamed, Nouran and Mariem are still to be written by their authors | **Partly done** |
| Summary video | [`docs/Summary_Video.mp4`](docs/Summary_Video.mp4) (2:50, 1080p, narrated over the poster) | Done |
| Live demo | Presented by the team. Quick steps are in section 3 below | At the presentation |

## 2. The results in one minute

- **Paper A (YOLOv10-N).** Trained from scratch on a 30,000-image COCO subset (about a quarter of the paper's data), 100 epochs. On our COCO test split: 36.7% mAP50, 24.7% mAP50-95, 10.1 ms per image on a T4. It runs in a ROS 2 node on a simulated TurtleBot3 at about 4 FPS on a laptop CPU. Robustness test on ISR RGB-D (2,500 images): clean 71.1% mAP50, noise 20.2%, motion blur 43.3%.
- **Paper B (cooperative manipulation).** The paper's task rebuilt in ROS 2 Jazzy and Gazebo Harmonic. The baseline is the paper's vision, the oracle uses true poses from the simulator, and our improved pipeline changes only the vision module (5×5 median filter and wider HSV range). On the final test set: 18/18 generalization trials succeeded, the improved pipeline passed 6/6 degraded conditions (baseline 3/5), and it costs 7.3 ms per frame. Strong blur is still a weakness.

Details and the honest limits are in the [README conclusion](README.md#conclusion-and-future-work).

## 3. How to check it yourself

**Quick look (no installation).** Watch the [summary video](docs/Summary_Video.mp4), then open the [poster](docs/Poster_A3.png), the [report PDF](report/Project_Report.pdf) and the demo videos linked above.

**Paper A, run the detector in ROS 2.** Follow [`paper_a/README.md`, section "How to Run"](paper_a/README.md#how-to-run): create the Python environment, launch the TurtleBot3 Gazebo world, start `paper_a/ros2/yolov10n_onnx/yolov10_ros2_node.py`, and view the image topic. The model file is [`paper_a/ros2/yolov10n_onnx/yolov10n.onnx`](paper_a/ros2/yolov10n_onnx/yolov10n.onnx) (8.9 MB, no GPU needed).

**Paper B, run one trial.** It needs WSL2 with Ubuntu 24.04, ROS 2 Jazzy and Gazebo Harmonic. Setup and commands are in [`paper_b/README.md`](paper_b/README.md#how-to-run). In short:

```bash
cd paper_b/vision-guided-coop-manipulation/cv_ws
colcon build --symlink-install && source install/setup.bash
ros2 run coop_eval preflight
ros2 run coop_task run_experiment --launch --pipeline configs/pipelines/improved.yaml --poses D1 --conditions nominal --seeds 0 --out results/try
```

The unit tests are in `cv_ws/src/*/test/` and also need ROS 2.

**Python packages.** [`requirements.txt`](requirements.txt) lists them (ROS 2 packages come from `apt`, not `pip`).

## 4. Repository map

| Folder or file | Content |
|----------------|---------|
| [`README.md`](README.md) | Main page: both papers, results, comparison, conclusion, deliverables |
| [`paper_a/`](paper_a/), [`paper_b/`](paper_b/) | Code, proposals and results of each paper |
| [`comparison/`](comparison/) | Comparison of the two papers |
| [`report/`](report/) | PDF project report and its Markdown source |
| [`docs/`](docs/) | Poster (PNG and PDF) and the document index |
| [`reviews/`](reviews/) | One paper review per member |
| [`assets/`](assets/) | Demo images used in the README |

## 5. History and who did what

Every commit keeps its real author. Paper B was developed in its own repository and was moved into this one with all 76 of its commits, 17 branches and 4 tags (see [Repository History](README.md#repository-history)). Use `git log paper_b/vision-guided-coop-manipulation` to see the Paper B history, and `git shortlog -sn` for the commits per author. Paper B's own decision log (every choice that affects results) is in [`decisions.md`](paper_b/vision-guided-coop-manipulation/docs/decisions.md).

## 6. Known limits

- Several tests are short: 100 images per dataset for Paper A's quick tests, and one seed per pose for Paper B. Only large differences are reliable, and Paper B's success-rate differences are not statistically significant (McNemar p = 0.5).
- Our YOLOv10-N used about a quarter of the paper's images and a fifth of its epochs, so it is not an exact reproduction of the paper's numbers.
- The Paper B numbers come from the team's saved result files. The simulation needs ROS 2 and was not re-run by a second member.
- The Paper B ground-truth dataset (8.4 GB) is not in Git. It is kept on one team member's laptop.
- Some files in `common/` are empty placeholders from the project template.
