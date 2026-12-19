# Stage 5. Baseline Measurement and Gap Analysis

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Everyone (Member 3 leads the analysis) | — | Stage 4 | Stages 6, 7 and 9 |

## Objective

Measure the baseline and the oracle on the development data, find exactly where and why the baseline falls short, and use that to decide which techniques deserve the most effort.

## Why this stage matters

Without this stage, the choice of techniques in Stages 6 to 8 is a guess. With it, every technique targets a measured weakness, and the oracle shows how much each weakness actually costs in task performance.

## Requirements

- `baseline.yaml` (frozen), `oracle.yaml`
- runner (Stage 2) and `evaluate.py` (Stage 3)

## Instructions

### 5.1 Offline perception scores

```bash
ros2 run coop_eval evaluate --pipeline configs/pipelines/baseline.yaml --split dev_val --conditions all --out results/5_baseline_offline
ros2 run coop_eval evaluate --pipeline configs/pipelines/oracle.yaml   --split dev_val --conditions all --out results/5_oracle_offline
```

### 5.2 In-loop runs (dev poses only, rule R2)

Run baseline and oracle with the same seeds (rule R6):
- all dev poses, `nominal`, 5 seeds each
- all dev poses, a few representative degraded conditions (for example `dim_2`, `noise_2`, `blur_2`, `warm`), 3 seeds each

### 5.3 Headroom table

For every metric in README section 4, one row: baseline, oracle, and the difference (headroom). Do it for nominal and for each degraded condition.

| Metric | Condition | Baseline | Oracle | Headroom |
|--------|-----------|----------|--------|----------|
| Success rate | nominal | | | |
| Phase 2 time (s) | nominal | | | |
| Grip latency (s) | nominal | | | |
| Stop distance error (cm) | nominal | | | |
| Detection rate | dim_2 | | 100% | |
| ... | | | | |

How to read it:
- **Large perception headroom, small task headroom:** the vision is imperfect, but the task doesn't suffer. Improvements will show in perception metrics and robustness, less in task time.
- **Large task headroom:** better vision really helps the task. Prioritize the techniques that target it.
- **Headroom only in degraded conditions:** focus on robustness (Stage 6 preprocessing and segmentation).

### 5.4 Failure analysis

Use the `worst_frames/` images and the frame logs. Sort every weakness into one cause:

| Cause | Typical evidence | Technique group to try |
|-------|-----------------|------------------------|
| Missed detections | detection rate falls in dim, bright or tinted light | Stage 6: preprocessing, color space, adaptive thresholds |
| False detections | false positives, centroid jumps to another object | Stage 6: morphology, contour filtering, region of interest |
| Noisy centroid | jitter in e, oscillating yaw | Stage 7: smoothing, Kalman filter |
| Wrong stop distance | stop distance error, failed grasps | Stage 7: ellipse fitting, distance model |
| Slow approach | long Phase 2, especially from far | Stage 8: speed scheduling |
| Oscillation or overshoot | settling time, overshoot | Stage 8: gain scheduling |
| Phase 1 ends early or late | blue lost for 8 frames because of noise | Stage 7: hysteresis on detection |

### 5.5 Priorities

Write `docs/weakness_list.md`: the top weaknesses, each with its measured effect, its cause and the technique group to try, ranked by headroom. The team agrees the ranking, then splits Stages 6, 7 and 9 accordingly.

## Outputs

- `results/5_*` logs and metrics
- headroom table (`results/5_headroom.csv` and a figure)
- `docs/weakness_list.md`

## Milestone

**A baseline vs. oracle table for every metric and condition, and an agreed, ranked weakness list.**

## Done when

- [ ] Every metric in README section 4 has a baseline and an oracle value on dev data
- [ ] Each weakness has a cause backed by numbers or example frames
- [ ] The team agreed which techniques to try first, and who does what
- [ ] No test poses were used

## Common problems

| Problem | Fix |
|---------|-----|
| The baseline is as good as the oracle everywhere | Check that the degraded conditions are strong enough; if they are, the result is honest: report robustness and cost rather than task-time gains |
| Results vary a lot between seeds | Run more seeds before drawing conclusions; look at the spread, not only the mean |
