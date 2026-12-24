# Stage 11 results: final evaluation on the test set

Branch `stage-11-final-eval`, 2026-12-24, Member 1's laptop. Short protocol (D88, placeholder for T6).
Every trial row carries `env-v1.1` and vision `390830d` = the `vision-final` commit. Nothing was changed after these runs.
Logs: `results/11_final/`. Statistics: `results/11_final/stats/` (`coop_eval/final_stats.py`).
Tables and figures: `results/12_report/` (`python3 -m coop_eval.report.make_all`).

## Summary

- **Nominal light: improved = baseline = oracle.** The baseline already works there; the improvement is not a speed-up.
- **Degraded light and noise: improved succeeds where the baseline fails.** E4: improved 6/6, baseline 3/5 (+ noise_3 not runnable).
- **Perception: large, significant gains in dark light and noise**, a small, significant loss under blur.
- The grip-latency trend against asymmetry (the paper's Figure 8) is reproduced by all three pipelines, with the same slope.

## E2: repeatability, fixed position, nominal, seeds 0 to 4 (T1, F5, F6)

| | success | total time (s) | grip latency (s) | mean stop (m) |
|---|---|---|---|---|
| baseline | 5/5 | 51.23 ± 0.59 (CV 1.2 %) | 1.01 ± 0.66 | 0.1368 |
| improved | 5/5 | 51.23 ± 0.59 (CV 1.2 %) | 1.00 ± 0.66 | 0.1368 |
| oracle | 5/5 | 51.18 ± 0.61 (CV 1.2 %) | 1.03 ± 0.64 | 0.1401 |

Paired baseline vs improved over the 11 nominal pairs (E2 + E3): median time difference 0.00 s, 95 % CI -0.01 to +0.01 s,
Wilcoxon p = 0.24: no difference. Centering (F5) is identical: both settle into ±30 px within about 3 to 4 s of Phase 2.

## E3: generalization, T6 to T11, nominal, seed 0 (T2, F7)

All 18 trials succeed. Grip latency grows with the asymmetry |d_r1 - d_r2|, as in the paper:
slope 35.4 s/m (baseline, 95 % CI 33.4 to 36.3), 35.8 s/m (improved, 33.4 to 36.8), 35.5 s/m (oracle, 33.8 to 36.2).
The slopes do not differ: the latency is set by the geometry (the far robot's longer drive), not by the vision.

## E4: robustness, fixed position, seed 0 (F8)

| condition | baseline | improved |
|---|---|---|
| dim_1 | **missed grasp** (stops 0.1285 / 0.1271 m, too close) | success, 51.8 s, stops 0.138 / 0.137 m |
| dim_2 | **Phase 1 timeout** (blue never seen) | success, 51.8 s |
| noise_2 | success, 59.3 s | success, 51.8 s (7.5 s faster) |
| noise_3 | not run in the loop (D64: about 1/30 of real time) | success, 51.9 s |
| blur_2 | success, 51.8 s | success, 51.8 s |
| blur_3 | success, 53.2 s | success but **78.0 s**: rim detected in 33 to 42 % of Phase 2 frames (baseline 90 to 97 %) |

McNemar over all 16 pairs: 2 trials only improved succeeded, 0 only baseline, p = 0.5 (too few pairs for significance;
the counts are reported, D88).

## E1: perception on the test frames (F3, `results/11_final/stats/E1_perception_diff.csv`)

28 sequences per condition (fixed position and T6 to T11, seeds 0 and 1, both robots). Differences improved - baseline
with 95 % bootstrap CI over sequences (R3):

| condition | detection baseline → improved | false positives baseline → improved |
|---|---|---|
| dim_1 | 0.90 → 0.98 (+0.03 to +0.15) | 0 → 0 |
| dim_2 | 0.00 → 0.98 (+0.97 to +0.99) | 0 → 0 |
| dim_3 | 0.00 → 0.96 (+0.95 to +0.97) | 0 → 0 |
| noise_2 | 0.98 → 0.98 | **0.44 → 0** (-0.55 to -0.33) |
| noise_3 | 0.97 → 0.98 | **1.00 → 0** |
| jpeg_10 | 0.88 → 0.92 (+0.01 to +0.08) | 0 → 0 |
| blur_1, blur_2, blur_3 | 0.98, 0.90, 0.73 → 0.97, 0.86, 0.69 (all CIs below 0) | 0 → 0 |
| low_angle | 0.98 → 0.97 (-0.016 to -0.003) | 0 → 0 |
| nominal, bright, warm, cool, hue ±5/±10, noise_1 | equal (0.98) | 0 → 0 |

Centroid error (median, px) in nominal light is a little larger for the improved pipeline (0.76 against 0.30: the median
filter rounds the mask), in dim_1 much smaller (0.79 against 2.80) and in noise_3 smaller (0.79 against 2.34).

## E5: cost (T5)

Member 1's laptop (WSL2): improved 7.3 ms median, 9.5 ms p95 in nominal light, worst 13.9 ms p95 (`jpeg_10`);
baseline 2.0 / 3.4 ms, worst 50.0 ms p95 (`noise_3`). Budget 66 ms. Other laptops not measured.

## Remaining failures (11.4)

1. **Blur.** The median filter removes part of a strongly blurred, thin rim: detection drops by 1 to 5 points
   (E1) and in `blur_3` the robots search for the rim and take 25 s longer (E4). On dev poses `blur_2` fails on half
   the poses for baseline and improved alike: the far robot loses the rim in Phase 2 (D87). Example frames: F2, row blur_3.
2. **Stops slightly inside the grasp window's inner edge under blur** (0.129 to 0.135 m) for both pipelines; the grasp
   still succeeded in every E4 trial.
3. No failure of the improved pipeline in nominal light, dim light or noise in Stage 11.

## Limits

One seed per test pose and condition, five at the fixed position (D88): only large differences can be significant.
The oracle's offline run was cut for time (its perception is the ground truth). Software rendering and the simulator's
images are cleaner than a real camera (sim-to-real gap).

## Done when (plan)

- [x] Every log row carries the environment tag and `vision-final` (`env-v1.1`, which replaced `env-v1.0`; vision 390830d)
- [x] Every pipeline ran with the same poses and seeds (except baseline `noise_3` in the loop, D64)
- [x] Every comparison has a test result or a confidence interval
- [x] Failures are explained, not just counted
- [x] No pipeline was changed after seeing these results
