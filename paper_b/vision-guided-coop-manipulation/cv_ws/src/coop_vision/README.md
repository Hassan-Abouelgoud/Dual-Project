# coop_vision

Pipelines (`VisionPipeline`) and controllers (`ApproachController`). A pipeline is chosen only through a YAML in `configs/pipelines/` (`loader.py`).

## Stage 7: feature estimation

Done on 2026-12-23: **`s7_ellipse` adopted**, the others rejected. Results: `docs/stage7_results.md`, decisions D53 to D56 and D65 to D69.

Every technique is the baseline segmentation with one change (R1), one class and one YAML.

| YAML | Class | Change |
|------|-------|--------|
| `s7_subpixel` | `s7_centroid.SubPixelPipeline` | centroid and area from the mask pixels of the largest component (D53) |
| `s7_weighted` | `s7_centroid.WeightedPipeline` | centroid weighted by colour confidence |
| `s7_expsmooth` | `s7_centroid.ExpSmoothPipeline` | exponential smoothing of cx, cy |
| `s7_kalman` | `s7_centroid.KalmanPipeline` | Kalman filter on (cx, area), gating, short prediction |
| `s7_area_model` | `s7_distance.AreaModelPipeline` | d = k / sqrt(area) |
| `s7_ellipse` | `s7_distance.EllipsePipeline` | d = k_major / major axis of the fitted ellipse; `min_fill` and `confirm` guards (D67) |
| `s7_known_size` | `s7_distance.KnownSizePipeline` | d = f * D / major axis, nothing fitted |
| `s7_kalman_distance` | `s7_distance.KalmanDistancePipeline` | Kalman filter on (cx, area, distance) |
| `s7_min_area` | `s7_decision.MinAreaPipeline` | ignore detections below a size |
| `s7_hysteresis` | `s7_decision.HysteresisPipeline` | N misses to lose a cue, M detections to regain it |
| `s7_confidence` | `s7_decision.ConfidencePipeline` | size, shape and colour score, thresholded |

The distance pipelines also change the controller's stop rule: `stop: {distance: 0.1453}` instead of `{area: 12700}` (allowed in Stage 7, say so in the log). The values in the YAMLs are the ones tuned on `dev_tune` (`results/7_tune/`).

### Fitting the constants (done, D66)

`k`, `k_major` and the stop area of `s7_subpixel` were fitted on `dev_tune` (nominal light, rims detected correctly, 0.12 to 0.20 m):

```bash
python3 -m coop_vision.s7_tools calibrate --pipeline configs/pipelines/s7_area_model.yaml --low 0.12 --high 0.20 --write \
    --also configs/pipelines/s7_ellipse.yaml configs/pipelines/s7_kalman_distance.yaml
python3 -m coop_vision.s7_tools calibrate --pipeline configs/pipelines/s7_ellipse.yaml --low 0.12 --high 0.20 --write
python3 -m coop_vision.s7_tools stop-area --pipeline configs/pipelines/s7_subpixel.yaml --write
```

`calibrate` prints the error per distance bin. Both commands accept `dev_tune` only (R2).

### Tuning and comparing (every Stage 7 measure, with the stop replay)

```bash
python3 -m coop_vision.s7_tools tune --pipeline configs/pipelines/s7_kalman.yaml --sequences _r1 \
    --settings '[{"r.0": 4}, {"r.0": 25}]' --conditions nominal noise_2 --out results/7_tune/kalman.csv
python3 -m coop_vision.s7_tools report --runs results/5_baseline_offline results/7_ellipse_offline \
    --conditions nominal dim_1 --out results/7_compare/dev_val.csv
```

The stop replay finds, on every normal drive, the true distance at which the pipeline's own stop rule fires (within 0.1453 m ± 5 mm = in the window, D65).

### Lag and jitter of a filter

```bash
ros2 run coop_eval evaluate --pipeline configs/pipelines/s7_kalman.yaml --split dev_val --conditions all --out results/7_kalman_offline
python3 -m coop_vision.s7_tools lag --frames results/7_kalman_offline/frames.csv.gz --split dev_val
```

Run the same for `baseline.yaml` to get the reference. Lag is in frames (1 frame = 67 ms); jitter is the standard deviation of the frame-to-frame change of the centroid error.

### Tests

```bash
python3 -m pytest -q cv_ws/src/coop_vision/test
```
