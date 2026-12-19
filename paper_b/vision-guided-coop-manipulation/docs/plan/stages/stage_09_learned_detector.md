# Stage 9. Learned Detector (Optional — confirm with the TA first)

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 2 | Everyone | Stage 5, TA approval, PyTorch installed | Stage 10 |

Can run alongside Stages 6 to 8. Skip it if the TA advises against it or if compute is a problem.

## Objective

Compare the classical pipeline with a small learned segmentation model, under the same metrics and conditions, and gain hands-on experience training and evaluating a vision model.

## Why this stage matters

It shows how far the classical techniques get compared with a learned method, where each is better, and at what cost. The simulator gives perfect labels for free, which makes this affordable.

## Requirements

- PyTorch CPU venv: run `setup_windows.bat --with-torch` (or answer Y), then `source ~/venvs/cv_torch/bin/activate`. The venv also sees ROS, OpenCV and cv_bridge.
- Labeled frames from Stage 3 (the segmentation images are the labels)

## Instructions

### 9.1 Data

1. Labels: from the segmentation images, make a class mask: 0 background, 1 blue stripe, 2 red rim.
2. Use the **same splits** as Stage 3: train on `dev_tune`, choose the model on `dev_val`. Never use `test`.
3. **Train only on the `nominal` condition** (plus simple random brightness, contrast and noise augmentation). Then evaluate on all conditions. This tests whether the model generalizes to lighting it hasn't seen, which is the fair comparison with hand-tuned thresholds.
4. Downscale to about 320×180 to keep training on a CPU feasible.

### 9.2 Model

Pick one small model:
- a tiny U-Net written yourselves (a few hundred thousand parameters), or
- `torchvision.models.segmentation.lraspp_mobilenet_v3_large` with 3 output classes.

Train with cross-entropy (weighted, because the cues are small) and Adam. Stop when `dev_val` IoU stops improving.

### 9.3 Plug it in

Wrap it as a `VisionPipeline` (`coop_vision/learned.py`): predict the mask, then use the same largest contour, centroid and area steps, so only the segmentation differs. Score it with `evaluate.py` and in the loop with the baseline controller, like any technique.

### 9.4 Compare

| | Classical baseline | Best classical (Stage 6) | Learned |
|--|--|--|--|
| Detection rate per condition | | | |
| Centroid error, IoU | | | |
| ms per frame (CPU) | | | |
| In-loop success, Phase 2 time | | | |
| Effort: labels, training time | | | |

## Outputs

- training script, trained weights (not in Git if large), `learned.yaml`
- comparison table and a short discussion in `docs/learned_vs_classical.md`

## Milestone

**The learned model's results stand next to the classical pipeline's for every metric and condition.**

## Done when

- [ ] Trained without test data
- [ ] Evaluated on all conditions, including those not seen in training
- [ ] ms per frame reported on a team laptop's CPU
- [ ] You can state where each approach is better

## Common problems

| Problem | Fix |
|---------|-----|
| Training too slow | Smaller images, fewer frames (every 5th), fewer epochs |
| Very high IoU on `dev_val` but poor in the loop | Too similar to training frames; check that the split is by sequence |
| Too slow for the 66 ms budget | Report it; a slower but more robust model is still a finding |
