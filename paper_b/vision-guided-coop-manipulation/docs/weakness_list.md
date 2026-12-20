# Weakness list (Stage 5) - PROPOSAL, not yet agreed by the team

Baseline (`baseline-v1.0`) against the oracle, development data only. Every number is in `results/5_headroom.csv`; figure: `results/5_headroom.png`. In-loop: 8 dev poses, 5 seeds in nominal light, 3 in the degraded conditions (`dim_2`: 1). Offline: `dev_val`.

## Main result

**In nominal light the baseline already equals perfect vision:** 40 of 40 trials succeed for both, and both take 74.9 s. The headroom is in the degraded conditions.

| Condition | Detection rate | Success, baseline | Success, oracle |
|---|---|---|---|
| nominal | 98.4 % | 40/40 | 40/40 |
| warm | 98.4 % | 24/24 | 24/24 |
| dim_1 | 93.4 % | 19/24 | 24/24 |
| blur_2 | 91.4 % | 12/24 | 24/24 |
| blur_3 | 69.3 % | 9/24 | 24/24 |
| dim_2 | 0 % | 0/8 | 8/8 |
| noise_2 (provisional, see below) | 98.1 %, with 71 % false positives | 8/24 | 24/24 |

The oracle was run in nominal light only; its result there stands for all conditions (D46).

## Ranking

| # | Weakness | Measured effect | Cause and evidence | Try first |
|---|----------|-----------------|--------------------|-----------|
| 1 | **Blind in the dark** | `dim_2`, `dim_3`: 0 % detected, no trial gets past Phase 1 | The cues are darker than the fixed limit V ≥ 80, although a person still sees them (`worst_frames/missed`) | Stage 6: adaptive or lower V limit, brightness normalisation, other colour space |
| 2 | **Loses the far rim under motion blur** | `blur_2` 50 %, `blur_3` 38 % success. All 27 failures are Phase 2 timeouts | The thin red ring smears into its surroundings. `blur_2` finds 100 % of the rims up to 0.9 m, 71 % at 0.9 to 1.3 m, 16 % beyond. The robot then turns on the spot and looks for it: it drives forward in only 4 to 7 % of the frames | Stage 6: saturation limit, colour space. Stage 7: tracking over missed frames |
| 3 | **Stops too close in weak light** | `dim_1` 79 % success; 5 failed grasps; stops at 0.110 to 0.143 m (the grasp needs about 0.135 to 0.145 m, D42) | Parts of the rim fall below the V limit, so its area is about 10 % too small at 0.15 m and the area threshold is reached late | Stage 7: ellipse fit or distance estimate instead of area. Stage 6 as in 1 |
| 4 | **False detections in strong noise** (provisional) | `noise_2`: 71 % false positives, 33 % success. `noise_3`: 100 %. Phase 1 does not end, because blue never seems to be absent | Any single speck counts as a detection: there is no minimum size | Stage 6: smoothing, morphology, minimum area. Stage 7: hysteresis |
| 5 | **Slow in strong noise** | `noise_3`: 52 ms median, 87 ms at the 95th percentile; the budget is 66 ms | Thousands of contours per image | Same as 4 |
| 6 | **Can pick the stripe at the wrong end** | Only in detours, with both stripes in view. No failed trial so far | Largest contour wins, without memory or position check (`worst_frames/centroid`) | Stage 6: region of interest. Stage 7: tracking |

No weakness found in `bright_*`, `warm`, `cool`, `low_angle`, `hue_*`, `noise_1` and `blur_1` (detection 98 %). `jpeg_10` (92 %) loses far rims like `blur_2` does; it was not tried in the loop.

## What this means for the plan

- **Nominal task time can hardly improve.** The baseline already drives at the speed limits (0.07 m/s sideways, 0.05 m/s forward), and rule R4 forbids going faster. Speed scheduling (Stage 8) can therefore not shorten Phase 2. What is left in nominal light is Phase 1: it slides until blue has disappeared, 21 s on average.
- Expect the gains in **success rate under degraded conditions** and in the accuracy of the stop, not in nominal seconds. The plan's headroom rules say the same: focus on robustness.
- Centring is no weakness in nominal light: inside ±30 px after 2 s, steady-state error 1.6 px, jitter 0.4 px, the same as the oracle.

## Limits of these numbers

- **Noise conditions are provisional.** The simulated noise reuses one noise picture per seed, so a trial's result depends on the seed: in `noise_2` seed 0 succeeds from all 8 poses, seeds 1 and 2 from none. In an empty scene the baseline's false positive rate is 0 to 100 % depending on seed and robot, but 30 % with fresh noise in every frame. Correcting it is a change of the frozen environment (rule R8).
- 24 trials give a rough success rate only: 12/24 has a 95 % interval of about 31 to 69 %.
- `dev_val` has few far approaches (up to 1.6 m), so offline detection rates look better than the trials from 1.5 to 2.2 m.
- The oracle uses the baseline's controller. It is the upper bound for better vision, not for better control.

## To be agreed by the team

Proposed split, following the plan's owners: Stage 6 takes 1, 4 and 5; Stage 7 takes 2 and 3; 6 is done by whoever finishes first.

- [ ] Ranking agreed
- [ ] Who does what agreed
