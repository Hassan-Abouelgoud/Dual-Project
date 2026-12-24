# Stage 11. Final Evaluation on the Test Set

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 1 (runs), Member 3 (statistics) | Member 2 (perception, robustness) | Stage 10 (`vision-final`) | Stage 12 |

## Objective

Measure, once and on data never used for tuning, how much the improved vision changes perception, servoing and task performance compared with the baseline, under nominal and degraded conditions, with statistics and cost.

## Why this stage matters

This is the evidence for the whole project. Because the test poses and test frames were never used before, the results show what the improvements really achieve.

## Requirements

- tags `env-v1.0` and `vision-final` checked out, written into every log row
- test start poses, test frames (Stage 3), the runner
- the fastest laptop for the long batches (sim time keeps results identical on any laptop; only wall-clock time differs)

## Instructions

### 11.1 Pipelines compared

| Pipeline | Role |
|----------|------|
| `oracle` | upper bound |
| `baseline` | the paper's method (official, calibrated threshold) |
| `improved` | the project's result |
| `improved_learned` | only if Stage 9 was done |
| `baseline_literal` | optional, one nominal run, to show the effect of the threshold calibration |

### 11.2 Experiments

| # | Experiment | Poses and seeds | Conditions | Metrics |
|---|------------|-----------------|------------|---------|
| E1 | Offline perception | test frames | all | detection, false positives, centroid error, IoU, distance error, ms/frame |
| E2 | Repeatability (paper Table 1) | fixed position, 20 seeds | nominal | success, phase times, grip latency, total time (mean, SD, CV) |
| E3 | Generalization (paper Table 2, Figures 7 and 8) | T6 to T11, 5 seeds each | nominal | success, total time, grip latency vs. asymmetry \|Δd\| |
| E4 | Robustness sweeps | fixed position, 5 seeds | every level of every condition | detection rate, centering error, stop distance error, success |
| E5 | Cost | 500 test frames | nominal | ms per frame (median, 95th percentile) on every team laptop, achievable FPS |

The number of seeds is the proposed default; use what the TA asked for (README, section 10).

Run all pipelines with the same seeds (rule R6). Run the batches unattended overnight if needed.

### 11.3 Statistics

Use paired tests, because each baseline trial has a matching improved trial with the same pose and seed:
- **Times and latencies:** Wilcoxon signed-rank test on the paired differences (`scipy.stats.wilcoxon`), plus the median difference with a 95% bootstrap confidence interval.
- **Success rate:** McNemar's test on the paired outcomes, or report the counts if both are near 100%.
- **Perception metrics:** per condition, the difference with a bootstrap confidence interval over sequences (not frames, rule R3).
- **Trend:** for E3, fit grip latency against |Δd| for each pipeline (as in the paper's Figure 8) and compare the slopes.

State clearly which differences are real and which are within run-to-run noise. A result of "no significant difference" is a valid finding.

### 11.4 Remaining failures

Collect every failed trial and every condition where the improved pipeline still breaks. Sort them by cause, with example frames. This becomes the limitations section of the report.

## Outputs

- `results/11_final/` with all logs, `metrics.csv`, statistics tables
- robustness curves (metric vs. condition level, baseline vs. improved vs. oracle)
- cost table per laptop
- failure catalogue with example frames

## Milestone

**Final results for E1 to E5 with paired statistics, robustness curves and a cost table, all produced from `vision-final` on the test set.**

## Done when

- [ ] Every log row carries `env-v1.0` and `vision-final`
- [ ] Every pipeline ran with the same poses and seeds
- [ ] Every comparison has a test result or a confidence interval
- [ ] Failures are explained, not just counted
- [ ] No pipeline was changed after seeing these results

## Common problems

| Problem | Fix |
|---------|-----|
| A trial crashed (not a vision failure) | Rerun that trial with the same seed; log the crash separately, it doesn't count as a vision failure |
| A bug found in the vision during this stage | Fix it, re-tag `vision-final-1`, rerun **all** of Stage 11, and say so in the report |
