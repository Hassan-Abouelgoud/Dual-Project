# Stage 7 results: feature estimation

Short test protocol (D62, with the Stage 7 details of D65). Every technique is the frozen baseline (`baseline-v1.0`) with one change (R1), on `env-v1.1`, with the baseline's segmentation. Code: `cv_ws/src/coop_vision/coop_vision/s7_*.py`; one YAML per technique in `configs/pipelines/s7_*.yaml`. Every row: `results/technique_log.csv`. Decisions: D53 to D56 (code), D65 to D69 (this run).

## Result

**One technique adopted: `s7_ellipse`**, the distance to the rim from the major axis of an ellipse fitted to its contour, with the stop rule "distance ≤ 0.1453 m" instead of "area ≥ 12,700 px²". It fixes weakness 3 (stops too close in weak light):

| | Stops in the window, offline (`dev_val`, 10 drives) | Median stop error | In the loop, `dim_1`, 8 dev poses, seed 0 |
|---|---|---|---|
| baseline (area ≥ 12,700) | nominal 60 %, `dim_1` **0 %**, `noise_2` 50 %, `noise_3` 30 %, `blur_3` 50 % | −3.0, **−7.4**, −4.6, −4.8, −2.3 mm | 6/8, 2 missed grasps, stops 0.109 to 0.138 m (median 0.134) |
| **s7_ellipse** | nominal 100 %, `dim_1` **100 %**, `noise_2` 100 %, `noise_3` 100 %, `blur_3` 90 % | +0.9, **+1.0**, −0.4, −0.4, +1.6 mm | **7/8**, stops 0.138 to 0.146 m (median 0.141); D2 now succeeds; D1 fails (r2 stopped at 0.1458 m, too little grip overlap); same time as the baseline on the 6 poses both finish (85.4 s vs 84.5 s) |

"Stop error" is the true distance at which the stop rule fires minus 0.1453 m (the oracle's trigger, D42); "in the window" means within ±5 mm, which leaves the robot inside the grasp window of 0.135 to 0.145 m (stop replay, D65). In `dim_2` both are blind (Stage 6's `s6_hsv` fixes that).

**No centroid technique and no detection rule is adopted.** Stage 8 starts from the baseline's centroid (contour moments) and the baseline's detection decision, with `s7_ellipse`'s distance.

## Stage 7 measures against the baseline

Centroid error (median, px), jitter (px), lag (frames, 66.7 ms each), distance error at correct detections (median, cm) and stop replay. `dev_val` for the three that got there, `dev_tune` (robot r1, tuning only) for the rest. Full tables: `results/7_compare/dev_val.csv`, `results/7_tune/*.csv`.

| Technique | Target | Centroid / jitter / lag | Distance / stop | Decision |
|---|---|---|---|---|
| baseline (`dev_val`) | | nominal 0.29 / 0.99 / 0; `blur_3` 6.95 / 0.94 / 0 | none; stop see above | |
| `s7_subpixel` | centroid error | nominal 0.33 / 0.84 / 0 (`dev_tune`) | `blur_3`: stops 45 % in window (baseline 73 %) | reject |
| `s7_weighted` | centroid at edges | `blur_3` 5.44 / 0.69 / 0 (baseline 5.95 / 0.71) | unchanged | reject |
| `s7_expsmooth` | jitter | α 0.5: 1.10 / 0.68 / **1**; α 0.3: lag **2** | unchanged | reject |
| `s7_kalman` (`dev_val`) | jitter, misses | nominal 0.32 / **0.87** / 0; `blur_3` 6.98 / **0.72** / 0 | unchanged (no area lag) | reject: `noise_2` fp 76 % (56 %), `noise_3` 102 ms p95 |
| `s7_area_model` | stop distance | unchanged | `dim_1` 0 % in window, −6.4 mm (`dev_tune`) | reject |
| **`s7_ellipse`** (`dev_val`) | stop distance | unchanged | 3.4 cm; stop see above | **adopt** |
| `s7_known_size` | distance without fitting | unchanged | 64 % early, +5.3 mm (`dev_tune`) | reject |
| `s7_kalman_distance` | noisy stop | jitter 0.68 to 0.78 | nominal 18 % early; `dim_1` 0 % in window | reject |
| `s7_min_area` (`dev_val`) | far false detections | unchanged | unchanged | reject after the loop (below) |
| `s7_hysteresis` | Phase 1 ending on one bad frame | unchanged | unchanged | reject |
| `s7_confidence` | false detections | unchanged | unchanged | reject |

Lag is under one frame for every technique except exponential smoothing (1 frame at α 0.5, 2 at α 0.3). The Kalman filter's area did not lag either: its stop replay equals the baseline's, so the fixed 12,700 px² stays right for it (the concern from the Stage 7 review did not come true; the stop-area tool is fixed anyway).

**`s7_min_area` in the loop** (`noise_2`, 8 dev poses, seed 0): 8/8 like the baseline, Phase 1 3 to 4 s faster on D1 and D2 (no false specks), but 88.5 s on average against 79.2 s: on D6 robot r1 searched 138 s for the far rim. In noise the far red rim breaks into specks smaller than 50 px² (`dev_val`: red beyond 1 m found 90 % instead of 100 %; red in `noise_3` 86 % instead of 100 %), while blue loses nothing. A minimum area for the blue stripe only is left as an idea for Stage 10; Stage 6's `s6_median` already solves noise (75.1 s).

## How `s7_ellipse` got its two guards

Both were found while testing, and are logged as such (D67):

1. **`min_fill: 0.4`.** On `dev_val`, `blur_3` made every stop fire about 0.46 m early: blur breaks the thin ring, the largest contour is an arc, and the ellipse through an arc is far too large. If the contour fills less than 0.4 of its fitted ellipse, the area model is used instead (it reads too far on a broken rim, so it errs to a late stop, not an early one). Tuned on `dev_tune` (0.4, 0.6, 0.8 all fix it; 0.4 keeps the smallest distance error).
2. **`confirm: true`.** One `dev_val` drive per condition (D1 seed 0, robot r2) stopped 0.29 m early, and the same drive failed in the loop (`results/7_ellipse_noconfirm_in_loop/`: 7/8, robot r2 stopped at 0.418 m). At the start of Phase 2 the rim comes off the image border and, for one frame, the red region is larger than the rim. A distance is now reported only if the previous frame gave one too; in a normal approach every frame has one, so it costs nothing. Parameter-free; `dev_tune` is unchanged by it.

Because both cases were first seen on `dev_val` (and the second in the loop), `dev_val` is no longer an unbiased test of these guards. The unbiased test is Stage 11 on the test set.

## How it was done

1. **Tools fixed** (review of the merged Stage 7): lag uses every detection within 100 px of the truth, not only hits within 20 px (a filter lagging by more than 20 px hid its own lag); the motion mask is aligned with the truth; `calibrate` and `stop-area` run the pipeline on every frame (filters keep their history) and accept `dev_tune` only (R2).
2. **New measures** in `s7_tools`: `tune` (settings on `dev_tune` with every Stage 7 measure) and `report` (the same from `evaluate`'s output), with the **stop replay**: on every normal drive, the first red frame where the pipeline's own stop rule fires. The recorded drives end at about 0.138 m, where the oracle stopped, so a late stop shows as "late" without its size. The baseline's nominal 40 % "late" are within 7 mm and all grasped in the loop (Stage 5 stops down to 0.134 m succeeded), so the ±5 mm window is strict; compare the median errors.
3. **Distance constants** fitted on `dev_tune`, nominal, correct detections, 0.12 to 0.20 m (D66): `k` 16.3331, `k_major` 19.3059; `s7_subpixel`'s stop area 8,266 px² by D43's method (the same tool gives the baseline 12,536 px²). `results/7_calibrate/`.
4. **Tuning** on `dev_tune`, robot r1, every frame, at most 3 settings, target conditions plus nominal: `results/7_tune/run_tuning*.sh`, results `results/7_tune/<name>.csv`, baseline on the same frames `results/7_tune/baseline.csv`.
5. **Offline** on `dev_val`, 6 conditions: `results/7_<name>_offline/` (`7_ellipse_nofill_offline`, `7_ellipse_noconfirm_offline`: the versions before the guards). Table: `results/7_compare/dev_val.csv`.
6. **In the loop** after `preflight` (5/6 PASS; the 6th, "repository", failed only because the Stage 7 changes were not committed yet; every trial ran on a commit, clean): `results/7_ellipse_in_loop/`, `results/7_ellipse_noconfirm_in_loop/`, `results/7_min_area_in_loop/`. Baseline seed 0: `results/5_baseline_degraded/`.

## Limits

- One seed, 8 trials per condition: only large differences show. The stop accuracy difference is large and agrees offline and in the loop; the success difference (6/8 → 7/8) rests on few trials.
- `dev_val` has 10 normal drives per condition, so "100 % in the window" means 10 of 10.
- The `ms` of `7_ellipse_offline` were measured under load (a simulation was running); the valid ones are those of `7_ellipse_noconfirm_offline` (the confirm rule adds no computation): 1.9 ms median, 44.4 ms in `noise_3` (baseline 40.3).
- Tuning used robot r1 only (D65): half of `dev_tune`, every frame.
- `s7_ellipse` measures only the red rim; Phase 1 is unchanged.

## For Stage 8 (control)

- Distance: `s7_ellipse` (`k_major` 19.3059, `min_fill` 0.4, `confirm`, fallback `k` 16.3331), stop at 0.1453 m. Its distance is good within about 1 % between 0.12 and 0.20 m; farther away it is less exact (3.4 cm median over all distances) and should not drive speed decisions without a check.
- **Stop bias by pose:** on the short approaches (D1, D2, D7) it fires 3.5 to 4 mm early, on the long ones (D3, D4) 1 to 2.5 mm late (`dev_val` replay; the loop agrees: D1 r2 stood at 0.1458 m and missed the grasp, D2 and D7 stood at 0.1456 and 0.1457 m and held). A stop threshold slightly below 0.1453 m, or centring longer before the stop on short approaches, is a Stage 8 question, to be tuned on `dev_tune`.
- Centroid and detection: the baseline's. Jitter is already as low as the oracle's in the loop (Stage 5), and the only filter that lowered it more without lag (`s7_kalman`) added false positives in noise.
- Ideas left open: a blue-only minimum area (Phase 1 ends 3 to 4 s sooner in noise); the Kalman filter if Stage 8 needs a velocity estimate (its noise problem would then need `s6_median` in front, Stage 10).

## Done when (Stage 7 plan)

- [x] Each technique tested alone, on the baseline segmentation
- [x] Lag reported for every filter (`lag_frames` in `results/7_tune/*.csv` and `results/7_compare/dev_val.csv`)
- [x] The stop rule based on a distance estimate is compared with the fixed area threshold (stop replay offline, `dim_1` in the loop)
- [x] Stage 8 has a clear set of inputs to build on (above)
- [ ] Offline **and in-loop** results for every technique: replaced by D62 (in-loop only for the winners)
