# Stage 6. Preprocessing and Segmentation

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 2 | Member 3 (review) | Stage 5 (weakness list) | Stage 10 |

Runs **in parallel** with Stage 7.

## Objective

Make the cue masks more accurate and more robust to lighting, noise, blur and color shifts, by testing each preprocessing and segmentation technique alone against the baseline.

## Why this stage matters

The paper names its dependence on tuned HSV thresholds as its main limitation. Every later step (centroid, area, control) is only as good as the mask.

## Requirements

- `dev_tune` and `dev_val` splits, `evaluate.py`, the runner
- OpenCV, scikit-learn (k-means), scikit-image (optional)
- `docs/weakness_list.md`

## The test protocol (same in Stages 6, 7 and 8)

For each technique:
1. **Implement** it as a `VisionPipeline` that is the baseline with exactly one change (rule R1). One YAML file per technique in `configs/pipelines/`, for example `s6_clahe.yaml`.
2. **Tune** its parameters on `dev_tune` only.
3. **Score offline** on `dev_val`, all conditions.
4. **Promote** it to in-loop testing only if it improves at least one target metric without making another clearly worse.
5. **In-loop test** on dev poses, nominal plus the degraded conditions used in Stage 5, same seeds as the baseline (rule R6).
6. **Record** it in `results/technique_log.csv`: name, change, parameters, offline metrics, in-loop metrics, ms per frame, decision (adopt / reject) and one sentence why. Rejected techniques stay in the log; they are results too.

**Adopt** a technique if, on `dev_val` and in the loop, it improves a target metric beyond the seed-to-seed spread, keeps success rate at least at the baseline level, and keeps the total vision time under the 66 ms frame budget.

## Instructions

### 6.1 Preprocessing techniques

| Technique | OpenCV | Target weakness | Notes |
|-----------|--------|-----------------|-------|
| Gaussian blur | `GaussianBlur` (3×3, 5×5) | noise, speckles | cheap; check that thin stripes don't vanish |
| Bilateral filter | `bilateralFilter` | noise, keeps edges | slow at 1280×720; try on a downscaled image |
| Median filter | `medianBlur` | salt-and-pepper noise | |
| CLAHE on brightness | `createCLAHE` on V (HSV) or L (Lab) | dim or uneven light | tune clip limit and tile size |
| Gray-world white balance | per-channel gain so channel means are equal | tinted light | simple color constancy |
| Gamma correction | lookup table `LUT` | dark or bright frames | adaptive gamma from mean brightness |
| Downscaling | `resize` to 640×360 before processing | cost | then scale centroid and area back |

### 6.2 Segmentation techniques

| Technique | How | Target weakness | Notes |
|-----------|-----|-----------------|-------|
| Lab color space | threshold a* (red is high) and b* (blue is low) | lighting changes | a* and b* are separated from brightness |
| YCrCb color space | threshold Cr (red) and Cb (blue) | lighting changes | |
| Adaptive thresholds | Otsu on a chromaticity channel (for example a* or Cr) inside a broad color gate | brightness changes | don't run Otsu on hue directly: hue is circular |
| k-means on color | `cv2.kmeans` on (a*, b*) of a downscaled frame, pick the cluster closest to the target color | unknown lighting | more costly |
| Histogram back-projection | `calcBackProject` with a hue–saturation histogram learned on `dev_tune` masks | tinted light | |
| Morphology | opening then closing, kernel 3 to 7 px | speckles and holes | the paper's own clean-up idea |
| Contour filtering | reject contours by area, aspect ratio, solidity, position | false detections | the stripe is a band and the rim is a ring: use their shapes |
| Region of interest | search near the last detection first, full frame if lost | false detections, cost | this has memory, so call `reset()` per trial |

### 6.3 Robustness on all conditions

Because the vision is now judged on frozen degraded conditions (rule R7), report every technique's detection rate and centroid error **per condition**, not only averaged. A technique that helps only in dim light is still useful if dim light is a measured weakness.

### 6.4 Pick the winners

At the end, choose the best preprocessing and the best segmentation (or a short list of two or three that each help in different conditions). Write the choice and the evidence in `docs/decisions.md`. Their combination is tested in Stage 10, not here.

## Outputs

- one pipeline and one YAML per technique
- offline and in-loop results for each, in `results/6_*`
- `results/technique_log.csv` rows for Stage 6
- short list of adopted techniques in `docs/decisions.md`

## Milestone

**Every Stage 6 technique has offline and in-loop results next to the baseline, and the useful ones are chosen with evidence.**

## Done when

- [ ] Every technique was tested alone (one change against the baseline)
- [ ] Tuning used `dev_tune` only, decisions used `dev_val` and dev poses only
- [ ] Each technique has its ms per frame
- [ ] Rejected techniques are logged with a reason

## Common problems

| Problem | Fix |
|---------|-----|
| A technique helps offline but not in the loop | Offline frames come from oracle-driven runs; in the loop, the robot's own errors change what it sees. Trust the in-loop result, explain the difference |
| Bilateral filter too slow | Downscale first, or drop it and record the cost |
| Red wraps around the hue axis | Two ranges in HSV, or use Lab a*, where red is one range |
