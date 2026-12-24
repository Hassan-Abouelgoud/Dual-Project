# Improving cooperative grasp-and-transport through vision only

CSE 429 (Computer Vision and Pattern Recognition) course project. Team: Mohamed Ahmed, Nouran Wael, Mariam Mohamed.
Repository tags: environment `env-v1.1`, vision `vision-final`. Every number below comes from a file under `results/`;
figures F1 to F8 and tables T1 to T5 are rebuilt by `python3 -m coop_eval.report.make_all` into `results/12_report/`.
Decision numbers (Dnn) refer to `docs/decisions.md`.

## 1. Introduction

Aljohani, Abdel-Nasser and Mysorewala present two mobile manipulators that grasp a pipe at both ends and carry it
together, guided by a simple camera pipeline: fixed HSV thresholds, the largest contour, its centroid and area, and a
proportional yaw controller that stops when the rim's area reaches a threshold. Fixed thresholds fail when the light,
noise or blur changes. We rebuilt the task in simulation and **changed only the vision module**, measuring the effect on
the task itself, between two bounds: the paper's method (**baseline**) and perfect vision from the simulator's
ground truth (**oracle**).

## 2. Environment and differences from the paper

ROS 2 Jazzy and Gazebo Harmonic, two four-wheeled mobile manipulators, a 1.2 m pipe (50 mm diameter) with blue bands and
red rims next to a box, camera 1280×720 at 15 Hz with a 120° field of view (D9, D10). Trials run in lockstep, so results
do not depend on the computer's speed (D27). The environment was frozen as `env-v1.0` and changed once, with baseline
and oracle re-run, as `env-v1.1` (per-frame seeded noise, D48, D49).

Differences from the paper (each with its reason in the decision log):

- simulator and robot model instead of the real robots; gripper fully opened at release instead of 50 % (D13);
- the cylinder is attached to robot 1 only; robot 2 closes on its end (D12);
- speed caps sideways 0.07 m/s, forward 0.05 m/s, yaw 1.0 rad/s for every pipeline (D20, rule R4);
- two controller rules the paper leaves open: the Phase 1 slide direction is chosen once; a lost rim is searched by turning (D21);
- grasp distance 0.14 m; because the robot rolls after the stop signal, it is told to stop at 0.1453 m (D22, D42);
  the baseline's area threshold is 12,700 px² instead of 13,000 (D43);
- a grip counts only with at least 10 mm of pipe between the fingers (D26);
- start poses: the paper's fixed position and its configurations T6 to T11 form the test set (Stage 11 only);
  eight development poses D1 to D8 were added for all tuning (D24, rule R2).

## 3. Method

**Baseline:** `baseline-v1.0`, the paper's pipeline (D44). **Oracle:** true masks and distances with the same
controller. **Fairness rules** (plan section 3): one technique at a time against the baseline (R1); tuning only on
development poses and frames, the test set used once (R2); frames split by sequence (R3); no pipeline faster than the
speed caps (R4); sim time everywhere (R5); the same poses and seeds for every pipeline (R6).

**Stage 5** measured the baseline against the oracle (`docs/weakness_list.md`): equal in nominal light, but blind in the
dark (`dim_2`: 0 % detection), losing the far rim under blur, stopping too close in weak light, and false detections in noise.

**Techniques tested** (T3, `results/technique_log.csv`, 34 rows):

| Group (stage) | Tested | Adopted |
|---|---|---|
| Preprocessing and segmentation (6) | 16: CLAHE, grey world, gamma, Gaussian, median, bilateral, downscale; HSV retune, Lab, YCrCb, Otsu, k-means, back-projection, morphology, contour filter, ROI | `s6_median` (5×5), `s6_hsv` (S ≥ 100, V ≥ 20) |
| Feature estimation (7) | 11: subpixel, weighted centroid, exponential smoothing, Kalman, hysteresis, confidence, minimum area; area model, ellipse, known size, Kalman distance | `s7_ellipse`, later removed in Stage 10 |
| Vision-based control (8) | 5: P-control in Phase 1, gain and speed scheduling, hysteresis stop, combined yaw and approach | none (the baseline controller is already at the speed caps) |
| Learned detector (9) | skipped by the team (D84, D90) | — |

Each technique was tuned on `dev_tune`, scored offline on `dev_val` and, if it won, run in the loop on the eight
development poses (short protocol, D62).

**Stage 10** combined the winners and removed one part at a time (ablation, T4). **Stage 11** ran the frozen pipeline on
the test set (D88): E1 offline perception on 28 test sequences per condition; E2 fixed position, 5 seeds; E3 T6 to T11;
E4 fixed position in six degraded conditions; E5 cost. Statistics: Wilcoxon signed-rank and 95 % bootstrap intervals
for times, exact McNemar for success, bootstrap over sequences for perception (`coop_eval/final_stats.py`).

## 4. The final pipeline (F1)

`improved.yaml` = median filter 5×5 → HSV thresholds S ≥ 100, V ≥ 20 → the baseline's largest contour, centroid and
area → the baseline controller, stopping at 12,700 px². Cost 7.3 ms median, 9.5 ms p95 per frame in nominal light,
at most 13.9 ms p95 in any condition (T5), against a budget of 66 ms.

## 5. Results

### 5.1 Ablation on development poses (T4, Stage 10, `docs/stage10_results.md`)

| condition | baseline | improved | without HSV retune | without median | first assembly with ellipse |
|---|---|---|---|---|---|
| nominal | 8/8 | 8/8 | | | 8/8 |
| dim_1 | 6/8 | **8/8** | 6/8 | 8/8 | 7/8 |
| dim_2 | 0/8 | **8/8** | (0 % detected) | 8/8 | 8/8 |
| noise_2 | 8/8 | 8/8 (16/16 stops in the grasp window) | 13/16 in window | 15/16 | 7/8 |
| noise_3 | not runnable | **8/8** | 11/16 in window | (100 % false positives) | 8/8 |
| blur_2 | 4/8 | 4/8 | | | 4/8 |

Every remaining part has a measured effect. The Stage 7 ellipse estimator looked best offline (stops in the window 100 %
against 60 %) but in the loop it triggered early on short approaches and missed two grasps; with the complete HSV masks
the area stop was already right, so the estimator was removed (D85, D86).

### 5.2 Perception on the test set (E1, F2, F3)

| condition | detection, baseline → improved (95 % CI of the difference) | false positives |
|---|---|---|
| dim_1 | 0.90 → 0.98 (+0.03 to +0.15) | 0 → 0 |
| dim_2 | 0.00 → 0.98 (+0.97 to +0.99) | 0 → 0 |
| dim_3 | 0.00 → 0.96 (+0.95 to +0.97) | 0 → 0 |
| noise_2 | 0.98 → 0.98 | 0.44 → 0 (−0.55 to −0.33) |
| noise_3 | 0.97 → 0.98 | 1.00 → 0 |
| jpeg_10 | 0.88 → 0.92 (+0.01 to +0.08) | 0 → 0 |
| blur_1 / 2 / 3 | 0.98 / 0.90 / 0.73 → 0.97 / 0.86 / 0.69 (all below 0) | 0 → 0 |
| nominal, bright, warm, cool, hue, noise_1 | 0.98, unchanged | 0 → 0 |

### 5.3 Task on the test set (E2 to E4, T1, T2, F5 to F8)

- **Repeatability (E2, T1):** 5/5 for all three pipelines, 51.2 ± 0.6 s (CV 1.2 %), grip latency 1.0 s.
  Baseline vs improved over the 11 nominal pairs: median difference 0.00 s (95 % CI −0.01 to +0.01 s), Wilcoxon p = 0.24.
- **Generalization (E3, T2, F7):** 18/18. Grip latency grows linearly with the asymmetry, 35.4 s/m (baseline),
  35.8 (improved), 35.5 (oracle), with overlapping intervals: the trend of the paper's Figure 8 is reproduced, and it is
  set by the geometry, not by the vision.
- **Robustness (E4, F8):** improved 6/6; baseline 3/5: a missed grasp in `dim_1` (stopped at 0.128 m) and a Phase 1
  timeout in `dim_2`; `noise_3` could not be run for the baseline (about 1/30 of real time). In `noise_2` the improved
  pipeline was 7.5 s faster. McNemar p = 0.5 over 16 pairs: the counts favour the improved pipeline, but there are too
  few pairs for significance.

## 6. Discussion

- **What helped:** a lower saturation and value limit (`s6_hsv`) removes the blind spot in the dark, and a median
  filter removes all false detections in noise at a fixed, low cost. Together they also fix the late stop in weak light,
  because the area is measured on a complete mask.
- **What did not:** in nominal light nothing can be gained: the baseline equals the oracle and drives at the speed caps,
  so control changes only slowed it down (Stage 8). The distance estimator was better on recorded frames than in the loop.
- **How close to the oracle:** identical in nominal light and on T6 to T11; in dark light and noise the improved pipeline
  reaches the oracle's result where the baseline fails.
- **Sim-to-real:** simulated images are cleaner than a real camera's; the thresholds would need re-tuning on real images.

## 7. Limitations and future work

- **Blur is the main weakness left.** The median filter removes part of a strongly blurred, thin rim: detection drops by
  1 to 5 points, and in `blur_3` the robots search for the rim and take 25 s longer (E4). On the development poses `blur_2`
  fails on half the poses for both pipelines (the far robot loses the rim). A blur-aware filter or a learned detector
  (Stage 9) is the next step.
- **Few trials.** The short protocols (D62, D88) give one seed per pose and condition (five at the fixed position), so only
  large differences can be significant. The same commands with more seeds extend
  every batch.
- Cost measured on one laptop only; an independent reproduction was not done (D89).

**Demo video:** `results/12_demo/demo.mp4` (D91): baseline and improved side by side from the same start and seed, at T6
in clean images (both succeed in 100.7 s) and at the fixed position in `dim_2` (baseline blind, improved succeeds in 51.8 s).
