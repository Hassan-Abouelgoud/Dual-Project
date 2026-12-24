# Stage 10 results: combined pipeline, ablation and vision freeze

Branch `stage-10-combined`, 2026-12-23/24, Member 1's laptop, short protocol (D62). Decisions D82 to D87.

## Result

**`configs/pipelines/improved.yaml` = median filter 5x5 (`s6_median`) → HSV ranges S ≥ 100, V ≥ 20 (`s6_hsv`) → the baseline's
largest contour, centroid and area → the baseline controller's rules (`s8_ref`) with the area stop at 12,700 px².**
Frozen as `vision-final`.

The ellipse distance estimator adopted in Stage 7 (`s7_ellipse`) is **not** in the final pipeline: in the loop it made
the combined pipeline worse (D85, D86).

## In the loop (8 dev poses, seed 0)

`results/10_ablation/in_loop_final.csv`, figure `results/10_ablation/in_loop_final_success.png`.

| Condition | baseline | **improved** | − segmentation (`s6_median`) | − preprocessing (`s6_hsv`) | first assembly with ellipse | oracle |
|---|---|---|---|---|---|---|
| nominal | 8/8, 75.0 s | **8/8, 75.0 s** | | | 8/8 (14/16 stops in window) | 8/8, 74.9 s |
| dim_1 | 6/8, stops 0.109–0.138 m | **8/8, 75.4 s, 16/16 in window** | 6/8, stops 0.110–0.136 m | 8/8 | 7/8 | |
| dim_2 | 0/8 | **8/8, 16/16** | (0 % detection offline) | 8/8 | 8/8 (13/16) | |
| noise_2 | 8/8, 79.2 s | **8/8, 75.1 s, 16/16** | 8/8, 13/16 | 8/8, 15/16 | 7/8 | |
| noise_3 | not runnable (D64) | **8/8, 16/16** | 8/8, 11/16 | (100 % false positives offline) | 8/8 (15/16) | |
| blur_2 | 4/8, 4/10 stops in window | **4/8, 6/10** | | | 4/8 (10/10) | |

"− control" is identical to "improved" (Stage 8 adopted no variant, D78, D83). The oracle uses the same controller, so
its nominal run is the plan's "oracle with the improved controller" row: the improved pipeline is within 0.1 s of it.

## Offline (`dev_val`)

`results/10_ablation/offline_dev_val.csv` (the four `10_*_offline` runs against `5_baseline_offline`).

- Without the median filter: false positives 100 % in `noise_3` (0 % with it), 20 ms per frame instead of 8 ms.
- Without the HSV ranges: detection 0 % in `dim_2` (98 %), 93 % in `dim_1` (98 %).
- With the ellipse the offline stop replay is 100 % in the window in every condition, against 60 % for the area stop.
  This did not carry over to the loop: on the short approaches D1, D2 and D7 the ellipse triggers early and the robot
  stands at 0.1456 to 0.1458 m, outside the grasp window (D42); D7 r1 missed its grasp in `dim_1` and `noise_2`.
  With the complete `s6_hsv` masks, the area is right in dim light, so the reason for the estimator (weakness 3) is gone.

## Light re-tune (10.2)

On `dev_tune` (`results/10_calibrate/`): `k_major` refits to 19.2796 (0.14 % from 19.3059), and the stop area of the
combined pipeline is 12,529 px² at 0.1453 m (baseline 12,536 with the same tool). Nothing was changed.

## Cost (10.4)

8.0 ms median and 14.1 ms p95 per frame (worst condition `noise_3`) on Member 1's laptop, against a budget of 66 ms.
**Not checked on the slowest laptop**: Members 2 and 3 should run the command in D87.

## Also in this stage

- D82: `EllipsePipeline` ignores degenerate ellipse fits (the 0.0 m distance of D76).
- D84: Stage 9 skipped by the team, pending T3.
- New code: `coop_vision/s10.py` (`Combined`, `CombinedArea`), `coop_vision/s10_tools.py` (ablation table), tests.

## Limits

- One seed per pose (D62): only large differences show. 8 dev poses, 2 of them asymmetric.
- `blur_2` still fails on half the poses (far robot loses the rim in Phase 2), for the baseline and the improved
  pipeline alike. Blur is the main remaining weakness.
- The improved pipeline is not faster than the baseline in nominal light: the baseline already drives at the speed caps.

## Done when (plan)

- [x] Every remaining part of the pipeline has a measured contribution in the ablation
- [x] Parts with no effect have been removed (the ellipse estimator, which was harmful)
- [ ] ms per frame fits the budget on the slowest laptop: fits on Member 1's laptop (14.1 ms p95); others not measured
- [x] Tag `vision-final` exists, and no test poses have been used so far
