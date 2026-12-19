# Stage 8. Vision-Based Control

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 3 | Member 1 (review, runs) | Stage 7 (chosen estimators) | Stage 10 |

## Objective

Use the better signals from Stage 7 to reach the grasp position faster, more consistently and more accurately, within the same speed limits as the baseline.

## Why this stage matters

The paper's largest delay is the grip latency in asymmetric starts (about 22 s), caused by one robot's longer vision-driven approach. Faster, more consistent approaches cut this delay directly. The paper itself lists adaptive approach-speed modulation as future work.

## Requirements

- Stage 7 estimators (smoothed centroid, distance estimate, detection rule)
- the test protocol from Stage 6
- `configs/limits.yaml` (rule R4: no pipeline may exceed the baseline's maximum speeds; the task node enforces it)

## Instructions

### 8.1 Control variants

Each is one change against "baseline controller + Stage 7 estimators", tested alone:

| Variant | How | Target |
|---------|-----|--------|
| P-control in Phase 1 | lateral speed proportional to the blue centroid error, capped at 0.07 m/s, instead of a constant 0.07 m/s | Phase 1 time, overshoot |
| Gain scheduling | Kp depends on the distance estimate: higher far away, lower close up | settling time, oscillation |
| Speed scheduling | forward speed high when far, low when near, as a function of estimated distance (never above the cap) | Phase 2 time, especially from far |
| Distance-based stop | stop at the target grasp distance from the distance estimate, with hysteresis, instead of an area threshold | stop distance error, grasp success |
| Combined yaw and approach | slow down forward motion when the centering error is large | overshoot, path consistency |

### 8.2 Tuning (dev poses only)

1. Tune gains on the dev start poses, nominal condition (rule R2).
2. Check the tuned variant under the degraded conditions from Stage 5. A controller that is fast in nominal light but fails in dim light is not an improvement.
3. Keep the asymmetric dev poses in view: the far robot's approach time sets the grip latency.

### 8.3 Measure

For every variant, against the baseline controller with the same estimators and seeds:
- Phase 1 and Phase 2 times (mean and spread), per robot
- settling time, overshoot, steady-state error and jitter of e
- stop distance error and grasp success
- grip latency, split into symmetric and asymmetric dev poses
- success rate

Plot the centering error over time for both robots, like the paper's Figure 2, for the baseline and the best variant.

### 8.4 Pick the winner

Choose the best control variant, or a combination of two that don't interfere (check that combination briefly here). Write the choice and evidence in `docs/decisions.md`.

## Outputs

- controller variants and their YAMLs (`s8_speed_sched.yaml`, ...)
- results in `results/8_*`, Figure-2-style plots
- `results/technique_log.csv` rows for Stage 8
- chosen controller in `docs/decisions.md`

## Milestone

**Every control variant has measured Phase 2 time, grip latency, stop accuracy and settling behaviour against the baseline controller, and the best one is chosen.**

## Done when

- [ ] No variant exceeds the speed caps (check the logged commands)
- [ ] Results are split into symmetric and asymmetric dev poses
- [ ] The chosen variant is no worse than the baseline under degraded conditions
- [ ] No test poses were used

## Common problems

| Problem | Fix |
|---------|-----|
| Faster approach overshoots the stop | Use the smoothed distance and slow down in the last part |
| Gains that work for one robot fail for the other | Both robots use the same parameters; check that their camera mounts are identical |
| Improvement only in time, at the cost of grasp failures | Not an improvement; success rate must stay at the baseline level or better |
