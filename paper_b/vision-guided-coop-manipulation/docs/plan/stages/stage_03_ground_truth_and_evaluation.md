# Stage 3. Ground-Truth Dataset and Perception Evaluation Framework

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 2 | Member 3 (metric definitions), Member 1 (recording runs) | Stage 2 (frozen environment, oracle) | Stage 4, and offline scoring in Stages 5 to 11 |

## Objective

Record a dataset of camera frames with the true masks, centroids and distances, split it properly, and write one script that scores any vision pipeline on it in minutes, without running full trials.

## Why this stage matters

Task success alone hides *why* a pipeline works or fails. Scoring the vision itself (detection, centroid, mask, distance) tells you where it is weak, and offline scoring is fast enough to try many techniques. This stage comes **before** the baseline so the baseline is also tuned and scored on properly separated data.

## Requirements

- Frozen environment `env-v1.0`, oracle pipeline, image degrader, dev and test start poses
- `image_geometry`, `message_filters`, OpenCV, NumPy, pandas

## Instructions

### 3.1 Recorder (`coop_eval/record_gt.py`)

Drive the robots with the **oracle** (so the camera sees exactly what a good run sees) and, for every RGB frame, save:

| Item | Format |
|------|--------|
| RGB image (after the degrader) | PNG, lossless |
| segmentation image | PNG |
| true poses of camera and cylinder | in `frames.csv` |
| true centroid and area of each cue | from the segmentation mask |
| projected 3D cue centre | from `PinholeCameraModel.project3dToPixel` |
| true distance from camera to each rim | from poses |
| visibility flag per cue | cue in view and at least 50 mask pixels |
| sequence id, phase, robot, condition, seed | in `frames.csv` |

Match images and ground truth by timestamp with `message_filters.ApproximateTimeSynchronizer` (small slop, for example 10 ms). Drop frames that don't match.

Also record some **off-path** frames by adding scripted detours (robot slightly off the line, rotated, closer and farther than normal). They test the vision on views it would see in a bad run.

### 3.2 What to record

- **Dev sequences:** every dev start pose, a few seeds, under **every** condition in `conditions.yaml`.
- **Test sequences:** every test start pose, a few seeds, every condition. Recorded now, but **not used** until Stage 11.

Store under `data/gt/<split>/<sequence_id>/`. Keep a `manifest.csv` listing sequences, split, pose, condition and seed.

### 3.3 Splits (rules R2 and R3)

| Split | From | Used for |
|-------|------|----------|
| `dev_tune` | about 70% of the dev **sequences** | choosing thresholds and parameters |
| `dev_val` | the other 30% of the dev **sequences** | deciding whether a technique helps |
| `test` | test start poses | Stage 11 only |

Split by whole sequence, never by single frame, because neighbouring frames are near-copies. Fix the split once in `manifest.csv` and never change it.

### 3.4 Evaluation script (`coop_eval/evaluate.py`)

```bash
ros2 run coop_eval evaluate --pipeline configs/pipelines/baseline.yaml \
    --split dev_val --conditions all --out results/3_eval_<name>
```

For every frame: run `pipeline.process()`, compare with ground truth, then report per condition and overall:
- detection rate and false positive rate
- centroid error: median and 95th percentile, against the mask centroid (main) and the projected centre (secondary)
- mask IoU
- distance estimate error (if the pipeline gives a distance)
- area vs. true distance curve (saved as a plot)
- ms per frame: median and 95th percentile, measured with `time.perf_counter()`

Call `pipeline.reset()` at the start of every sequence and feed frames in order, so pipelines with memory (Kalman filters, tracking) are scored fairly.

Output: one `metrics.csv` (rows = condition, columns = metrics), the plots, and a `worst_frames/` folder with the 20 worst frames per metric, drawn with the detected and true centroid and mask outlines. These images are the start of the failure analysis.

### 3.5 Sanity tests (`coop_eval/tests/`)

1. Oracle pipeline → detection rate 100%, centroid error close to 0, IoU close to 1.
2. A pipeline that always returns "not detected" → detection rate 0, false positive rate 0.
3. A pipeline that returns a centroid shifted by 10 px → centroid error exactly 10 px.
4. Synthetic image with a drawn blue rectangle of known size → correct area and centroid.

Run them with `pytest`. They must pass before anyone trusts the numbers.

## Outputs

- dataset in `data/gt/` with `manifest.csv` and fixed splits
- `coop_eval/record_gt.py`, `coop_eval/evaluate.py`, tests
- a short `docs/dataset.md`: number of frames per split and condition, how it was recorded

## Milestone

**`evaluate.py` scores any pipeline on any split and condition in one command, and passes the sanity tests.**

## Done when

- [ ] Every dev and test start pose and every condition is recorded
- [ ] Splits are by sequence and saved in `manifest.csv`
- [ ] All four sanity tests pass
- [ ] Scoring one pipeline on `dev_val` takes minutes, not hours
- [ ] `docs/dataset.md` exists

## Common problems

| Problem | Fix |
|---------|-----|
| True centroid and projected centre disagree a lot | Expected when the rim is partly out of view or seen at an angle; use the mask centroid as the main truth |
| Images and ground truth out of sync | Check that every node uses sim time; reduce the synchronizer slop |
| Dataset too large | Store every second frame for long sequences, keep PNG for images, don't store bags here |
