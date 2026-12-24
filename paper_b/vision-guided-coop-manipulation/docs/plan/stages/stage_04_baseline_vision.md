# Stage 4. Baseline Vision (the Paper's Pipeline)

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 3 | Member 2 (evaluation) | Stage 3 | Stage 5 |

## Objective

Implement the paper's vision and control exactly, adapt only what simulation forces you to adapt, and freeze it as the baseline every improvement is measured against.

## Why this stage matters

A weak or sloppy baseline makes every improvement look larger than it is. The baseline must be the paper's method, done well, with every adaptation written down.

## Requirements

- `VisionPipeline` and `ApproachController` interfaces (Stage 2)
- `evaluate.py` and the `dev_tune` / `dev_val` splits (Stage 3)
- Paper Section 3.3.1 and 3.3.2, Figures 2 and 4

## Instructions

### 4.1 Read the paper's numbers correctly

- The paper gives hue ranges H 90–130 for blue and 0–10 ∪ 160–180 for red. In degrees, blue is around 240°, so these numbers are **OpenCV hue units** (0 to 179, half degrees). Use them directly in `cv2.inRange`.
- S and V ≥ 80 are on OpenCV's 0 to 255 scale.
- Kp = 0.003 rad / (px·s): the yaw rate is ω = Kp · e, with e = cx − 640. Check the sign in simulation: a positive error must turn the robot so that the error decreases.

### 4.2 Baseline pipeline (`coop_vision/baseline.py`)

As in the paper, with no extra processing:
1. BGR → HSV (`cv2.cvtColor`).
2. Mask with `cv2.inRange`: blue H 90–130, S ≥ 80, V ≥ 80; red = OR of H 0–10 and H 160–179, same S and V.
3. `cv2.findContours`, keep the largest contour.
4. Centroid from `cv2.moments` (cx = m10/m00), area = contour area.
5. Not detected if there is no contour.

No blur and no morphology: those are techniques to test in Stage 6.

### 4.3 Baseline controller (`coop_vision/baseline_controller.py`)

- **Phase 1:** translate sideways at 0.07 m/s, in the direction given by the sign of cx − 640 while blue is detected; finished when blue is absent for 8 consecutive frames.
- **Phase 2:** forward at the fixed speed from `configs/limits.yaml`, yaw rate ω = Kp · e; finished when the red area exceeds the stop threshold.

### 4.4 Adapt the stop threshold (and record it)

The 13,000 px² threshold was set for the real camera. In simulation the field of view, rim size and resolution differ, so the same area may mean a different distance. Do this:
1. On `dev_tune`, plot the true red area against the true distance (the evaluation script draws it).
2. Find the distance at which the arm can grasp (the **target grasp distance**, from the arm geometry; write it in `docs/decisions.md`).
3. Read the area at that distance. That is the **calibrated threshold**.
4. Keep both: `baseline_literal.yaml` (13,000 px²) and `baseline.yaml` (calibrated). **`baseline.yaml` is the official baseline.** If the literal one fails to grasp, that is itself a finding worth one sentence in the report.

### 4.5 Retune only if needed, and only on `dev_tune`

If simulated colors fall outside the paper's ranges (Stage 0, check C1), widen or shift the HSV ranges using only `dev_tune` frames in the nominal condition. Write the old and new values and the reason in `docs/decisions.md`. Don't tune for degraded conditions: the baseline's behaviour there is what we want to measure.

### 4.6 Visual check

Write a small debug viewer (`coop_vision/debug_view.py`) that shows the live image with the mask overlay, the contour, the centroid, the line x = 640, the ±30 px band, the area and the phase. Watch one full run per robot. Masks must cover only the stripe or the rim.

### 4.7 Integration test

Run the baseline on all dev poses, nominal, 3 seeds each, with the runner. Fix bugs (not parameters) until it completes. Then tag the repository `baseline-v1.0`.

## Outputs

- `coop_vision/baseline.py`, `baseline_controller.py`, `debug_view.py`
- `configs/pipelines/baseline.yaml` (official) and `baseline_literal.yaml`
- area vs. distance plot, target grasp distance, calibrated threshold, any HSV changes: all in `docs/decisions.md`
- Git tag `baseline-v1.0`

## Milestone

**The baseline completes the full task on the dev poses in nominal conditions, without manual help, and its configuration is frozen.**

## Done when

- [ ] Both robots align, approach, grip, lift, transport, place and release in every dev pose (nominal)
- [ ] Centering error in Phase 2 settles inside ±30 px, as in the paper's Figure 2
- [ ] Every difference from the paper is listed in `docs/decisions.md` with its reason
- [ ] Tag `baseline-v1.0` exists, and the baseline is not changed after this

## Common problems

| Problem | Fix |
|---------|-----|
| Red mask also picks up something orange or pink | Expected for the baseline; don't fix it here, it's a Stage 6 target |
| Robot turns the wrong way | Sign of ω or of the camera's x axis; fix once in the controller |
| Phase 1 never ends | Another blue object or the second stripe stays in view; check the start poses against the paper's layout |
| Robot stops too early or too late | Check the calibrated threshold against the target grasp distance |
