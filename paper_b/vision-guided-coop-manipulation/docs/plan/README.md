# Project Plan: Improving Cooperative Grasp-and-Transport Performance with Computer Vision

**Course:** CSE 429, Computer Vision and Pattern Recognition
**Team:** Mohamed Ahmed (120230118), Nouran Wael (120230140), Mariam Mohamed (120230034)
**Base paper:** Aljohani, Abdel-Nasser and Mysorewala, "Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators" (JURI)
**Platform:** ROS 2 Jazzy + Gazebo Harmonic on Ubuntu 24.04 (WSL2 on Windows 11), in its own WSL instance named `CSE429-Ubuntu`

This file is the overview. Each stage has its own file in [`stages/`](stages/) with step-by-step instructions, requirements, outputs and a milestone. The installers are in [`setup/`](../../setup/).

---

## 1. Goal

Rebuild the paper's two-robot grasp-and-transport task in simulation, then **improve the overall task performance by improving only the computer vision**. The paper's vision (HSV thresholds, largest contour, centroid and area, proportional yaw control) is the **baseline**. Every contribution is a change to the vision module, and every result is compared with the baseline under identical conditions.

Two reference points frame every result:
- **Baseline:** the paper's pipeline. This is the starting level.
- **Oracle:** "perfect vision" that reads the true object position from the simulator. This is the best level any vision could reach in this environment. The gap between the two (the *headroom*) shows how much there is to gain, and where.

## 2. Scope

**Fixed environment (built once, frozen, the same for every experiment):**
- the simulator, world, standard lighting and camera model (resolution, rate, noise)
- two mobile manipulators with camera, arm and gripper
- the 1.2 m cylinder with a blue stripe near each end and a red rim, on a box
- the seven phases, the three barriers (grip, lift, placement) and their timeouts (300 s, 300 s, 180 s)
- transport distance (1.0 m at 0.1 m/s), placement height, gripper settings
- the start poses, the image-degradation conditions and the speed limits of the robots

**Variable (the project):** only the vision module, in four groups (plus one optional):
1. preprocessing, 2. segmentation, 3. feature estimation, 4. vision-based control, 5. (optional) a learned detector.

**Out of scope:** redesigning the synchronization, new hardware, other object shapes, real robots.

## 3. Ground rules that make the comparison fair

These rules apply in every stage. They are the main logic fixes compared with the previous plan.

| Rule | Why |
|------|-----|
| **R1. Change one thing at a time.** Each technique is tested alone against the baseline before any combination. | Otherwise you cannot say which technique caused an improvement. |
| **R2. Development set vs. test set.** Tune only on the *development* start poses and frames. The paper's fixed position and six configurations (T6 to T11) are the *test* set and are run only in Stage 11, after the vision is frozen. | Tuning on the test set makes the improvement look bigger than it is. |
| **R3. Split frames by sequence, not at random.** Consecutive frames are almost identical. | A random split puts near-copies in both tuning and test sets and inflates the scores. |
| **R4. Same speed limits for every pipeline.** A pipeline may move faster only up to the baseline's maximum speeds. | Gains must come from better vision, not from a faster robot. |
| **R5. Sim time, fixed camera rate.** All task timings use simulation time. The camera runs at 15 Hz for every pipeline (the paper's loop was about 15.8 FPS). Vision cost is measured separately in wall-clock milliseconds. | Results don't depend on whose laptop ran them, and a slow technique is reported honestly through its cost. |
| **R6. Paired trials.** Baseline, oracle and every candidate run from the same start poses with the same random seeds. | Lets you compare pair by pair, which needs far fewer trials to detect a real difference. |
| **R7. Degraded conditions are part of the environment.** Lighting changes, noise, blur and color shifts are defined once in Stage 2 and frozen. | Simulated images are very clean, so the baseline may never fail in nominal conditions. Fixed degraded conditions are where vision improvements show. |
| **R8. Any change to the environment after the freeze means re-running the baseline and the oracle.** | Otherwise old and new numbers aren't comparable. |

## 4. Performance metrics

Defined once here, used in every stage.

| Group | Metric | Definition |
|-------|--------|------------|
| Perception | Detection rate | Fraction of frames where the cue is visible (ground truth) and the detected centroid is within 20 px of the true centroid |
| Perception | False positive rate | Fraction of frames where the cue is not visible but something is detected |
| Perception | Centroid error (px) | Distance between detected centroid and true mask centroid, on correctly detected frames (median and 95th percentile) |
| Perception | Mask IoU | Overlap of detected and true mask (needs the segmentation camera) |
| Perception | Distance estimate error (cm) | Error of the distance-to-rim estimate (from area, or from ellipse fitting) against the true distance |
| Servoing | Settling time, overshoot, steady-state error, jitter | From the centering error e = cx − 640 in Phase 2; "settled" means inside ±30 px and staying there |
| Servoing | Stop distance error (cm) | True distance to the rim when the robot stops, minus the target grasp distance |
| Task | Success rate | Full task completed with no timeout and no drop |
| Task | Phase 1 and Phase 2 durations | Mean and spread, per robot |
| Task | Grip synchronization latency (s) | Time between the first and the second robot reaching the grip barrier |
| Task | Total task time (s) | Mean, SD and CV |
| Cost | ms per frame, achievable FPS | Wall-clock time of the vision per frame; must stay under the 66 ms frame budget |

## 5. Stages

| # | Stage | File | Needs | Milestone |
|---|-------|------|-------|-----------|
| 0 | Setup, simulator suitability and TA sign-off | [stage_00](stages/stage_00_setup_and_suitability.md) | — | Suitability report: go / no-go |
| 1 | Simulation environment | [stage_01](stages/stage_01_simulation_environment.md) | 0 | Two robots and the cylinder; grasp works; trials reset |
| 2 | Task skeleton, interfaces, runner, environment freeze | [stage_02](stages/stage_02_task_skeleton_and_freeze.md) | 1 | Oracle completes the task; environment tagged `env-v1.0` |
| 3 | Ground-truth dataset and perception evaluation framework | [stage_03](stages/stage_03_ground_truth_and_evaluation.md) | 2 | `evaluate(pipeline)` returns all perception metrics |
| 4 | Baseline vision (the paper's pipeline) | [stage_04](stages/stage_04_baseline_vision.md) | 3 | Baseline completes the task; config frozen |
| 5 | Baseline measurement and gap analysis | [stage_05](stages/stage_05_baseline_measurement.md) | 4 | Baseline vs. oracle table; ranked weakness list |
| 6 | Preprocessing and segmentation | [stage_06](stages/stage_06_preprocessing_segmentation.md) | 5 | Results per technique; winners chosen |
| 7 | Feature estimation | [stage_07](stages/stage_07_feature_estimation.md) | 5 | Results per estimator; winner chosen |
| 8 | Vision-based control | [stage_08](stages/stage_08_vision_based_control.md) | 7 | Results per control variant; winner chosen |
| 9 | Learned detector (optional, TA decides) | [stage_09](stages/stage_09_learned_detector.md) | 5 | Learned vs. classical comparison |
| 10 | Combined pipeline, ablation, vision freeze | [stage_10](stages/stage_10_combined_pipeline.md) | 6, 7, 8 (9) | Final pipeline tagged `vision-final` |
| 11 | Final evaluation on the test set | [stage_11](stages/stage_11_final_evaluation.md) | 10 | Test results with statistics, robustness curves, cost table |
| 12 | Analysis, report and demo | [stage_12](stages/stage_12_report_and_demo.md) | 11 | Report, demo video, reproducible repository |

**Order and parallel work**

```
0 → 1 → 2 → 3 → 4 → 5 ─┬─ 6 ───────────────┐
                        ├─ 7 → 8 ───────────┼─→ 10 → 11 → 12
                        └─ 9 (optional) ────┘
```

- Stages 0 to 5 are strictly sequential. Each needs the output of the one before.
- After Stage 5, Stages 6 and 7 run **in parallel**. This works because Stage 7 is developed on the *baseline* segmentation, so it doesn't wait for Stage 6. The two are joined and re-checked in Stage 10.
- Stage 8 needs Stage 7's estimators. Stage 9 can run alongside 6 to 8.
- Nothing after Stage 10 changes the vision. Stage 11 only measures.

## 6. Team organization

Each member owns stages and reviews another member's work, so everyone works on more than one part of the pipeline. Choose who is Member 1, 2 and 3.

| Member | Owns | Reviews / supports | Main skills gained |
|--------|------|--------------------|--------------------|
| Member 1 | 0 (lead), 1, 2, running Stage 11 | 8 | ROS 2, Gazebo, experiment automation |
| Member 2 | 3, 6, 9 (if included) | 7 | Ground truth, color spaces, segmentation, evaluation, deep learning |
| Member 3 | 4, 7, 8, statistics of 11, lead of 12 | 6 | Feature estimation, Kalman filter, visual servoing, statistics |

Everyone: Stage 0 installs and ROS 2 basics, Stage 5 gap analysis, Stage 10 combination, Stage 12 report.

## 7. Repository layout (used in all stage files)

```
cv_ws/src/
  coop_sim/      worlds, models (robot xacro, cylinder), launch files, bridge config
  coop_task/     phase state machine, barriers, trial reset, experiment runner, logging
  coop_vision/   VisionPipeline interface, oracle, baseline, techniques, controllers
  coop_eval/     ground-truth recorder, offline evaluation, statistics, plots
configs/
  start_poses.yaml   development and test start poses
  conditions.yaml    nominal and degraded conditions
  pipelines/         one YAML per pipeline (baseline.yaml, oracle.yaml, ...)
data/                (git-ignored) bags, frames, ground truth
results/             CSV logs and figures, one folder per experiment
docs/                suitability report, decisions log, report drafts
```

## 8. Requirements

**Software** (all installed by [`setup/setup_windows.bat`](../../setup/setup_windows.bat) + [`setup/setup_wsl.sh`](../../setup/setup_wsl.sh)):

| Tool | Used for |
|------|----------|
| WSL2 + Ubuntu 24.04 (instance `CSE429-Ubuntu`) | Linux on Windows 11, kept apart from other courses' WSL instances |
| ROS 2 Jazzy (desktop) + colcon, rosdep | Nodes, topics, launch, build |
| Gazebo Harmonic (`ros-jazzy-ros-gz`) | World, robots, RGB and segmentation cameras, lights |
| ros_gz_bridge, gz_ros2_control, ros2_control, xacro, robot_state_publisher | Robot model and Gazebo-ROS connection |
| OpenCV (apt), cv_bridge, image_geometry | All classical vision; projecting 3D points into the image |
| rosbag2 (MCAP) | Recording trials |
| NumPy, SciPy, pandas, matplotlib, scikit-learn, scikit-image | Numerics, Kalman filter, k-means, statistics, plots |
| rqt_image_view, rqt_plot, PlotJuggler | Looking at images and signals live |
| ffmpeg | Demo videos |
| Git, VS Code (WSL extension) | Code and collaboration |
| PyTorch CPU (optional) | Stage 9 only |

**Hardware per laptop:** 16 GB RAM recommended (8 GB minimum), about 30 GB free disk, virtualization enabled in BIOS, an up-to-date GPU driver.

**Knowledge:** ROS 2 basics, HSV and other color spaces, morphology and contours, image moments, Kalman filtering, proportional visual servoing, paired statistics. Stage 0 includes a short exercise for the ROS 2 part.

## 9. Risks and fallbacks

| Risk | Effect | Fallback |
|------|--------|----------|
| Gazebo runs slowly in WSL2 (software rendering) | Low real-time factor, dropped frames | Update GPU driver; lower the real-time factor for all runs (R5 keeps results valid); smaller camera only if unavoidable and then for every pipeline |
| Grasp physics unreliable | Failures not caused by vision | Attach-on-close with Gazebo's DetachableJoint, matching the paper's definition of a confirmed grip (Stage 1) |
| A cylinder held by two grippers forms a closed chain, which DetachableJoint does not support | Attach fails or the simulation becomes unstable | Attach the cylinder to Robot 1 only; Robot 2 closes its gripper on it; both move at the same commanded speed (Stage 1) |
| Simulated images too clean | Baseline never fails, no visible gains | Frozen degraded conditions (R7) |
| Baseline already near the oracle | Small gains in nominal conditions | Report the small headroom honestly; focus on degraded conditions, consistency and asymmetric starts |
| No segmentation ground truth | No IoU | Use projected 3D positions for centroid error; hand-label a small subset |
| Simulation is deterministic | All repeats are identical, statistics meaningless | Seeded start-pose jitter and camera noise (Stage 2) |
| Environment changed after the freeze | Old results invalid | Rule R8 |

## 10. Open decisions for the TA

Bring these to the TA in Stage 0 (task 0.7):
1. Approval of the new focus (vision improvement instead of reproducing the synchronization). The proposal file still describes the original aims and must be updated.
2. ROS 2 Jazzy + Gazebo Harmonic as the simulator.
3. Include the learned-detector comparison (Stage 9)?
4. Add a barrier ablation (running without synchronization)? *(Removed earlier, kept for discussion.)*
5. Add a success criterion about reproducing the paper's trend that grip latency grows with approach asymmetry? *(Removed earlier, kept for discussion.)*
6. Number of trials expected. Proposed default: 20 seeds at the fixed position and 5 seeds per configuration T6 to T11, per pipeline.
7. Deadline and deliverables (report, demo, presentation, code).

## 11. Final deliverables

- frozen simulation environment and task code (`env-v1.0`)
- baseline, oracle and improved vision pipelines (`vision-final`)
- ground-truth dataset and the perception evaluation framework
- result tables and figures for all experiments, with statistics
- report, demo video and a README that reproduces every table from the logs

## 12. What changed from the previous plan

**Sequence and logic**
- Ground truth and the evaluation framework now come **before** the baseline (Stage 3 before Stage 4). Previously the baseline thresholds were retuned before the tuning/test split existed, so they could be tuned on test frames.
- A **development/test split** of start poses was added (R2). Previously the same six configurations were used for tuning and for final results.
- The previous plan said Stages 6 and 7 could run in parallel, but Stage 7 listed Stage 6 as a requirement. Stage 7 now uses the baseline segmentation, so they really can run in parallel.
- An **oracle** pipeline was added as the upper bound, so "how much can vision still gain" is measured, not guessed.
- An **ablation** step was added to the combined pipeline (Stage 10), and the vision is frozen before the final test runs.
- Robustness sweeps moved into the final evaluation and use conditions that were frozen in Stage 2, so every technique was developed and judged under the same conditions.
- Fairness rules R4 (speed limits) and R5 (sim time, fixed camera rate) were added. Without R4, a "better" controller could win just by driving faster.
- Seeded randomness was added so repeated trials are not identical copies.
- TA sign-off on the new focus and the proposal update were added to Stage 0.

**Technical gaps filled**
- OpenCV hue runs from 0 to 179, so the paper's "H 90–130" and "0–10 ∪ 160–180" are OpenCV units, not degrees. This is now stated in Stage 4.
- The 13,000 px² stop threshold depends on the camera's field of view, so it is calibrated to the same stopping distance in simulation (Stage 4), and both versions are recorded.
- Concrete Gazebo tools named for each need: segmentation camera with the Label system (true masks), DetachableJoint (grasp), VelocityControl (holonomic base), light configuration service (lighting conditions), `image_geometry` (projection).

**Installers**
- Gazebo Harmonic now comes from the ROS vendor packages (`ros-jazzy-ros-gz`), the recommended pairing for Jazzy. The separate OSRF `gz-harmonic` install was a duplicate.
- Added the packages the stages need: `gz_ros2_control`, `ros2_control`, `ros2_controllers`, `xacro`, `robot_state_publisher`, `image_geometry`, `image_transport_plugins`, `rosbag2` MCAP storage, `message_filters`, `rqt_plot`, PlotJuggler, scikit-learn, scikit-image, ffmpeg, and optional PyTorch.
- The `.bat` installs the project into its own WSL instance, `CSE429-Ubuntu`, so an existing `Ubuntu-24.04` used for other courses is never modified.
- The `.bat` now checks the Windows version, disk space, virtualization and winget; skips what is already installed; falls back to `--web-download` if the Store install fails; works in folders with spaces or special characters (the script is passed through stdin instead of a converted path); makes sure the distro is WSL 2; and asks about PyTorch.
- The `.sh` now writes a full log, retries failed downloads, waits for the apt lock, has a fallback when the GitHub API is rate-limited, removes a conflicting old ROS source file, sets the locale, adds a clean environment block to `.bashrc`, creates the workspace, and installs a `cv_env_check` command that also reports whether the GPU or software rendering is used.
