# Stage 7. Feature Estimation

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 3 | Member 2 (review) | Stage 5 (weakness list) | Stage 8, Stage 10 |

Runs **in parallel** with Stage 6. It uses the **baseline segmentation** on purpose, so it doesn't wait for Stage 6 and its effect is measured on its own. The best segmentation and the best estimator are joined in Stage 10.

## Objective

Turn each mask into steadier and more informative measurements: a less noisy centroid, a reliable distance to the rim, and robust detection decisions.

## Why this stage matters

The controller reacts to every frame. A jumping centroid makes the yaw oscillate, and a noisy area makes the robot stop too early or too late. Both cost time, and a bad stop can ruin the grasp.

## Requirements

- the test protocol from Stage 6 (same steps, same log, same adoption rule)
- NumPy, SciPy, OpenCV; your own Kalman filter (about 40 lines, better practice than a library)
- true distances in the dataset (Stage 3)

## Instructions

### 7.1 Centroid techniques

| Technique | How | Target |
|-----------|-----|--------|
| Sub-pixel centroid | moments of the filled contour instead of the pixel mask | centroid error |
| Weighted centroid | weight mask pixels by color confidence (distance to the target color) | centroid error at mask edges |
| Exponential smoothing | x̂ₖ = α·xₖ + (1 − α)·x̂ₖ₋₁ | jitter |
| Kalman filter | state (cx, vx, area, v_area), constant-velocity model; predicts through short missed detections; rejects outliers by gating (Mahalanobis distance) | jitter, missed frames, outliers |

Every filter adds **lag**. Measure it: on `dev_val`, compare the filtered centroid with the true centroid over time and report the delay in frames. A filter that removes jitter but adds 5 frames of lag may hurt control.

### 7.2 Distance techniques

| Technique | How | Target |
|-----------|-----|--------|
| Area model | fit d = k / √area on `dev_tune` (area shrinks with the square of distance) | stop distance error |
| Ellipse fitting | `cv2.fitEllipse` on the rim contour; major axis ∝ 1/d; also gives the viewing angle from the axis ratio | partial views, distance accuracy |
| Model with known size | d = f · D / major_axis, with focal length f from `camera_info` and rim diameter D | a distance without fitting |
| Temporal filtering of distance | include distance in the Kalman state | noisy stop decisions |

Compare each with the baseline's fixed area threshold on the **stop distance error** (offline: estimated vs. true distance; in the loop: true distance at the stop vs. target grasp distance).

### 7.3 Detection decisions

| Technique | How | Target |
|-----------|-----|--------|
| Minimum area | ignore detections below a size | false detections far away |
| Hysteresis | need N frames to switch from "seen" to "lost" and M frames to switch back | Phase 1 ending early or late because of one bad frame |
| Confidence score | combine area, shape and color distance into a score, threshold it | false detections |

### 7.4 Pick the winners

Choose the best centroid estimator, the best distance estimator and the detection rule, with evidence. Write them in `docs/decisions.md`. Stage 8 starts from them.

## Outputs

- one pipeline and one YAML per technique (`s7_kalman.yaml`, `s7_ellipse.yaml`, ...)
- offline and in-loop results in `results/7_*`, including lag
- `results/technique_log.csv` rows for Stage 7
- chosen estimators in `docs/decisions.md`

## Milestone

**Every estimator has measured centroid error, jitter, lag and distance error next to the baseline, and the best ones are chosen.**

## Done when

- [ ] Each technique tested alone, on the baseline segmentation
- [ ] Lag reported for every filter
- [ ] The stop rule based on a distance estimate is compared with the fixed area threshold
- [ ] Stage 8 has a clear set of inputs to build on

## Common problems

| Problem | Fix |
|---------|-----|
| Kalman filter drifts when the cue is lost | Limit the number of prediction-only steps, then report "not detected" |
| `fitEllipse` fails on small or broken contours | Needs at least 5 points; fall back to the area model |
| Distance fit is good far away and bad close up | The rim leaves the image when very close; limit the model to the range where the rim is fully visible, and log when it isn't |
