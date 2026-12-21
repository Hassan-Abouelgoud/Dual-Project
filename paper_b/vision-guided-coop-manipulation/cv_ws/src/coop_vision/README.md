# coop_vision

Pipelines (`VisionPipeline`) and controllers (`ApproachController`). A pipeline is chosen only through a YAML in `configs/pipelines/` (`loader.py`).

## Stage 7: feature estimation (branch `stage-07-feature-estimation`)

Every technique is the baseline segmentation with one change (R1), one class and one YAML.

| YAML | Class | Change |
|------|-------|--------|
| `s7_subpixel` | `s7_centroid.SubPixelPipeline` | centroid and area from the mask pixels of the largest component (D53) |
| `s7_weighted` | `s7_centroid.WeightedPipeline` | centroid weighted by colour confidence |
| `s7_expsmooth` | `s7_centroid.ExpSmoothPipeline` | exponential smoothing of cx, cy |
| `s7_kalman` | `s7_centroid.KalmanPipeline` | Kalman filter on (cx, area), gating, short prediction |
| `s7_area_model` | `s7_distance.AreaModelPipeline` | d = k / sqrt(area) |
| `s7_ellipse` | `s7_distance.EllipsePipeline` | d = k_major / major axis of the fitted ellipse |
| `s7_known_size` | `s7_distance.KnownSizePipeline` | d = f * D / major axis, nothing fitted |
| `s7_kalman_distance` | `s7_distance.KalmanDistancePipeline` | Kalman filter on (cx, area, distance) |
| `s7_min_area` | `s7_decision.MinAreaPipeline` | ignore detections below a size |
| `s7_hysteresis` | `s7_decision.HysteresisPipeline` | N misses to lose a cue, M detections to regain it |
| `s7_confidence` | `s7_decision.ConfidencePipeline` | size, shape and colour score, thresholded |

The distance pipelines also change the controller's stop rule: `stop: {distance: 0.1453}` instead of `{area: 12700}` (allowed in Stage 7, say so in the log). Parameter values in the YAMLs are starting values: tune them on `dev_tune` only.

### Before the first run

`k`, `k_major` (and `stop: {area: ...}` in `s7_subpixel`) are `null`: those YAMLs refuse to run until they are fitted on `dev_tune` (nominal light, rims detected correctly).

```bash
python3 -m coop_vision.s7_tools calibrate --pipeline configs/pipelines/s7_area_model.yaml --write \
    --also configs/pipelines/s7_ellipse.yaml configs/pipelines/s7_kalman_distance.yaml
python3 -m coop_vision.s7_tools calibrate --pipeline configs/pipelines/s7_ellipse.yaml --write
python3 -m coop_vision.s7_tools stop-area --pipeline configs/pipelines/s7_subpixel.yaml --write
```

`calibrate` prints the error per distance bin; change `--low` and `--high` if the model is bad in the range that matters. The ellipse and the Kalman distance read the fallback `k` written by the first command.

### Lag and jitter of a filter

```bash
ros2 run coop_eval evaluate --pipeline configs/pipelines/s7_kalman.yaml --split dev_val --conditions all --out results/7_kalman_offline
python3 -m coop_vision.s7_tools lag --frames results/7_kalman_offline/frames.csv.gz --split dev_val
```

Run the same for `baseline.yaml` to get the reference. Lag is in frames (1 frame = 67 ms); jitter is the standard deviation of the frame-to-frame change of the centroid error.

### Tests

```bash
cd cv_ws && colcon test --packages-select coop_vision && colcon test-result --verbose
```
