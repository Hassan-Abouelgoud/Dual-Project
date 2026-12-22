# Stage 6 results: preprocessing and segmentation

Short test protocol (D62). Every technique is the frozen baseline (`baseline-v1.0`) with one change (R1), on `env-v1.1`. Code: `cv_ws/src/coop_vision/coop_vision/s6.py`; one YAML per technique in `configs/pipelines/s6_*.yaml`. Every row: `results/technique_log.csv`. Decisions: D62 (short protocol), D63 (offline), D64 (adoption).

## Result

**Two techniques adopted:**

| Technique | Change | Fixes | In the loop (8 dev poses, seed 0) |
|---|---|---|---|
| `s6_hsv` | HSV limits S ≥ 100, V ≥ 20 instead of the paper's 80 and 80 | weakness 1 (blind in the dark) and 3 (stops too close in weak light) | `dim_1` 8/8 (baseline 6/8), `dim_2` 8/8 (baseline 0/8), 75.0 s, the same as nominal light |
| `s6_median` | 5×5 median filter before the baseline | weakness 4 (false detections in noise) and 5 (slow in strong noise) | `noise_2` 8/8 in 75.1 s (baseline 79.2 s), `noise_3` 8/8 in 76.3 s (baseline: run stopped, see below) |

They are combined only in Stage 10. Neither helps against motion blur (weakness 2): `blur_3` stays at about 69 % detection. The best hint for blur is `s6_ycrcb` (93 % in `blur_3`), rejected here because of noise.

## Offline, `dev_val` (detection rate / false positive rate; baseline in brackets)

| | nominal | dim_1 | dim_2 | noise_2 | noise_3 | blur_3 | ms, nominal / noise_3 |
|---|---|---|---|---|---|---|---|
| baseline | 0.984 / 0 | 0.934 / 0 | 0 / 0 | 0.982 / 0.56 | 0.972 / 1.00 | 0.692 / 0 | 2.3 / 40.3 |
| **hsv** | 0.985 / 0 | **0.985** / 0 | **0.985** / 0 | 0.984 / **0.04** | 0.982 / 1.00 | 0.695 / 0 | 2.1 / 21.2 |
| gamma | 0.984 / 0 | 0.934 / 0 | 0.985 / 0 | 0.982 / 0.56 | 0.972 / 1.00 | 0.692 / 0 | 4.8 / 59.4 |
| lab | 0.985 / 0 | 0.985 / 0 | 0.985 / 0 | 0.983 / 1.00 | 0.751 / 1.00 | 0.812 / 0 | 2.5 / 81.2 |
| ycrcb | 0.985 / 0 | 0.985 / 0 | 0.985 / 0 | 0.981 / 1.00 | 0.949 / 1.00 | 0.929 / 0 | 1.7 / 87.8 |
| backproj | 0.985 / 0 | 0.985 / 0 | 0.985 / 0 | 0.984 / 0.16 | 0.958 / 1.00 | 0.747 / 0 | 2.3 / 23.5 |
| gaussian | 0.983 / 0 | 0.933 / 0 | 0.028 / 0 | 0.981 / 0 | 0.978 / 0.15 | 0.673 / 0 | 2.4 / 2.6 |
| **median** | 0.984 / 0 | 0.934 / 0 | 0 / 0 | 0.981 / **0** | 0.979 / **0.03** | 0.661 / 0 | 6.9 / **7.5** |
| downscale | 0.981 / 0 | 0.925 / 0 | 0 / 0 | 0.978 / 0 | 0.973 / 0.09 | 0.656 / 0 | 1.5 / 1.9 |

Rejected already on `dev_tune` (no gain on their target, or worse in nominal, or over the 66 ms budget): clahe, grayworld, otsu, kmeans, bilateral, morph, contour, roi. Their reasons are in `results/technique_log.csv`.

## How it was done

1. **Tuning** on `dev_tune` only, every 6th frame, at most 3 settings, target conditions plus nominal: `results/6_tune/run_tuning.sh`, results `results/6_tune/<name>.csv` (baseline on the same frames: `baseline.csv`). Tool: `python3 -m coop_vision.s6_tools tune`.
2. **Offline** on `dev_val`, 6 conditions, with `coop_eval evaluate`: `results/6_tune/run_dev_val.sh`, results `results/6_<name>_offline/`.
3. **Stop threshold** checked with the D43 method (`s6_tools calibrate`): hsv 12,600 px², median 12,629 px², baseline 12,618 px² at 0.1453 m, so both keep 12,700 px².
4. **In the loop:** `results/6_tune/run_in_loop.sh` after `preflight` (6/6 PASS), results `results/6_hsv_in_loop/`, `results/6_median_in_loop/`, `results/6_baseline_noise_3/`. Baseline seed 0 for `dim_1` and `noise_2`: `results/5_baseline_degraded/`; `dim_2`: `results/5_baseline_dim_2/`. The baseline's `noise_3` run was stopped after 36 minutes without a finished trial: with thousands of false specks per frame its simulation ran at about 1/30 of real time and Phase 1 could not end (D64, `results/6_baseline_noise_3/STOPPED.txt`). In `noise_3` the baseline is compared offline only.

## Limits

- One seed: 8 trials per condition, which shows only large differences. The ones found here are large (0/8 → 8/8 in `dim_2`).
- `ms` from `evaluate` were measured while nothing else ran; the `ms` in `results/6_tune/` were measured under load and are only rough.
- `dim_3` was not part of the short protocol. Its cues have V of about 26 to 35 (Stage 6 pixel statistics), above the new limit of 20, but it was not measured.
- The tuning grids were small (D62). Better settings may exist, especially for backproj and ycrcb.

## Done when (Stage 6 plan)

- [x] Every technique was tested alone (one change against the baseline)
- [x] Tuning used `dev_tune` only, decisions used `dev_val` and dev poses only
- [x] Each technique has its ms per frame
- [x] Rejected techniques are logged with a reason
- [ ] Offline **and in-loop** results for every technique: replaced by D62 (in-loop only for the 2 winners)
