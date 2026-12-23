# A request for Phase 08 (Stage 8, vision-based control)

Written by Nouran (with Claude), 2026-12-22; updated 2026-12-23 after Stage 7's results were merged (PR #13). Branch `phase-08`. This file lists what the Stage 8 code still needs from the team and from the dataset, and the checks nobody could run yet. Nothing in it is a result.

## 1. What is on this branch

| Item | Where | State |
|---|---|---|
| Five control variants and the reference controller | `cv_ws/src/coop_vision/coop_vision/s8_control.py` | written, unit-tested |
| Six YAMLs (`s8_ref`, `s8_p_lateral`, `s8_gain_sched`, `s8_speed_sched`, `s8_hyst_stop`, `s8_combined`) | `configs/pipelines/` | written, one controller change each (R1) |
| Analysis tool: `report`, `caps`, `plot` | `cv_ws/src/coop_vision/coop_vision/s8_tools.py` | written, unit-tested on synthetic logs |
| Decisions | `docs/decisions.md` D57 to D61 (Stage 8 code), D70 (measures), D71 (estimator) | D58 (controller values) is still a placeholder. Stage 7's D65 to D69 are Member 1's; my measures line was D65 and is now D70 |
| Tests | `cv_ws/src/coop_vision/test/` | 148 pass (Stage 6 + 7 + 8; checked 2026-12-23 with a `geometry_msgs` stub and `PYTHONPATH=cv_ws/src/coop_vision`), synthetic data only |

Stage 7 is merged into `main` (PRs #11 and #13) with its results (`docs/stage7_results.md`, D65 to D69). **The estimator is chosen: `s7_ellipse`** (D69). Since 2026-12-23 all six `s8_*.yaml` use it (D71).

## 2. What is missing, and who can supply it

| # | Missing | Why Stage 8 needs it | Who |
|---|---|---|---|
| 1 | The dev dataset (`data/gt`) on Nouran's laptop | Not needed to tune the controller (Stage 8 is measured in the loop, in the simulator); needed only for offline checks and `preflight`. Run `ros2 run coop_eval preflight` on her laptop to see | Member 1 |
| 2 | ~~The chosen Stage 7 estimator~~ | Done: `s7_ellipse` (D69, D71). | - |
| 3 | ~~`k`, `k_major`~~ | Done by Member 1 (D66): `k_major` 19.3059, `k` 16.3331, already in the YAMLs. | - |
| 4 | ~~`technique_log.csv` rows for Stage 7~~ | Done by Member 1 (11 rows). Stage 8 rows (stage = 8, one per variant) are still to add after the runs | Nouran |
| 5 | Tuned Stage 8 values (all of D58 is a starting guess) | Tune on dev poses, nominal light (plan 8.2) | Nouran, in the simulator |
| 6 | ~~In-loop runs of every variant against `s8_ref`~~ Done in nominal light (D73, D74). | Phase times, grip latency, stop error, settling, success (plan 8.3). Short protocol D62: seed 0, 8 dev poses, baseline vision, target conditions (blur first) | Nouran, simulator on her WSL |
| 7 | **Partly done.** `blur_3` on 3 pipelines and 4 poses (D75). Still open: `blur_2` / `blur_1`, `dim_*`, `noise_*`, and the other three variants | A variant that is fast in nominal light but fails in dim light or blur is not an improvement (plan 8.2) | Nouran |
| 8 | The winner, or a combination of two non-interfering variants, with evidence | Plan 8.4, `docs/decisions.md` | Nouran, then review by Member 1 |
| 9 | Figure-2-style plots and `results/8_*` | Plan outputs | Nouran, via `s8_tools plot` |

Not possible in the cloud session that wrote this branch: no dataset, no ROS 2 simulator, no GPU. Everything under items 5 to 9 has to run on a team laptop with the simulator.

## 3. Commands on a team laptop with the simulator

Same form as Member 1's Stage 7 in-loop runs (`results/7_ellipse_in_loop/config/command.txt`). Run `ros2 run coop_eval preflight` first (6 checks) and the reference before any variant.

```bash
ros2 run coop_eval preflight
ros2 run coop_eval run_parallel --workers 2 --seeds 0 --pipeline configs/pipelines/s8_ref.yaml --conditions blur_3 --out results/8_ref_blur_3
ros2 run coop_eval run_parallel --workers 2 --seeds 0 --pipeline configs/pipelines/s8_speed_sched.yaml --conditions blur_3 --out results/8_speed_sched_blur_3
python3 -m coop_vision.s8_tools caps --runs results/8_ref_blur_3 results/8_speed_sched_blur_3
python3 -m coop_vision.s8_tools report --runs results/8_ref_blur_3 results/8_speed_sched_blur_3 --out results/8_report_blur_3.csv
python3 -m coop_vision.s8_tools plot --runs results/8_ref_blur_3 results/8_speed_sched_blur_3 --pose D7 --seed 0 --out results/8_fig2_D7.png
```

Check the exact `run_parallel` call against `command.txt` of a Stage 7 run before using it: it is copied from there, not run here. Conditions other than `blur_3` (and `nominal`) are the team's choice for each variant's target. Never `--split test` or `--final` (R2). Commit only code, YAMLs, `docs/` and `results/technique_log.csv` rows; never edit old decision lines.

## 4. Decisions and values that need a human check

- **D57/D71** (estimator): done, `s7_ellipse`. Run `s8_ref` first: every variant is compared with it, not with `baseline.yaml`.
- **D58** (all controller values untuned): `kp_lateral 0.0002`, `min_speed 0.015`; `kp_far 0.004`, `kp_near 0.002`; `speed_near 0.02`; `band 0.005`, `confirm_frames 2`; `error_full 300`, `min_scale 0.3`.
- **D59**: Phase 1 P-control slows near the exit edge (Nouran's choice). The rule "keep the last speed while the stripe is absent" is an open choice by Claude: confirm or change it.
- **D70**: cut-off 1.0 m, Stage 5 formulas, stop target 0.14 m. Written from the team's answer, still marked "Nouran to confirm".
- The baseline controller's yaw gain can already ask for more than 1.0 rad/s (`kp 0.003` times 640 px). The task clips it. `gain_sched` raises Kp far away (0.004), so it will be clipped more. Check this in the logs before reading too much into its result.
- Variants 1 to 5 are untested in combination. Plan 8.4 allows a combination of two that do not interfere: that check is open.

## 5. What Stage 7 hands over (`docs/stage7_results.md`, section "For Stage 8")

- The distance of `s7_ellipse` is good within about 1 % between 0.12 and 0.20 m, and 3.4 cm median over all distances. **`s8_speed_sched` (0.25 to 0.6 m) and `s8_gain_sched` (0.3 to 1.0 m) use it far away, where it is less exact.** Check this before trusting those two variants. This disagreement between the Stage 8 plan (schedule on the distance estimate) and the Stage 7 note is reported, not resolved.
- Stop bias by pose: it fires 3.5 to 4 mm early on short approaches (D1, D2, D7) and 1 to 2.5 mm late on long ones (D3, D4); D1 r2 missed its grasp at 0.1458 m. A threshold a little below 0.1453 m, or centring longer before the stop, is a Stage 8 question to tune on `dev_tune`. It is not applied here: it would be a second change in `s8_hyst_stop` (R1), so it needs its own YAML if the team wants it.
- Centroid and detection are the baseline's; no Stage 7 filter or detection rule was adopted. A velocity estimate would need the Kalman filter, which needs `s6_median` in front (Stage 10).
- Member 1's note: Stage 8's in-loop tests run on the baseline vision, short protocol (D62): seed 0, 8 dev poses, target conditions (blur first; Stage 6's `s6_hsv` and `s6_median` are not in these runs). Baseline seed-0 results to compare with: `results/5_baseline_degraded/`.

## 6. Open questions for the team

- Is the in-loop part feasible on Nouran's laptop (speed, RAM)? `preflight` will show it.
- Who reviews Stage 8 (the handover says Member 1)? Who approves the PR into the protected `main`?

## 7. Checked without data or simulator (2026-12-23, main tip 7ff0b91)

Main has no newer Stage 7, Stage 8 or data commits than the ones merged on 2026-12-23 (PR #13); `phase-08` already contains it. Done now:

- **Tests:** 148 pass. Run: `PYTHONPATH=<stub dir with geometry_msgs>:cv_ws/src/coop_vision python3 -m pytest -q cv_ws/src/coop_vision/test` (without ROS 2, a stub `geometry_msgs.msg.Twist` is enough).
- **Estimator blocks:** all six `s8_*.yaml` carry `s7_ellipse`'s block (D69, D71) and differ from `s8_ref` only in `controller:` (a test checks this).
- **Stage 5 formulas:** `s8_tools.error_metrics` matches `coop_eval/headroom.py` `servoing` line by line (band 30 px, settled until the end of Phase 2, undetected frames outside, overshoot against the first seen sign, steady-state and jitter from the settling frame).
- **`s8_tools` on real logs:** `report` and `caps` run on `results/7_ellipse_in_loop` and `results/5_baseline_degraded`; the Stage 8 CLI flags (`--runs --out --pose --seed`) match what section 3 uses. `run_parallel` flags match `results/7_ellipse_in_loop/config/command.txt`.
- **Caps in the controllers:** a test drives every variant and checks vx at most 0.05 and vy at most 0.07 before clipping (`configs/limits.yaml`).

### Where the plan, the rules and the code disagree (reported, not resolved)

1. **The caps check on logged commands cannot fail.** Plan "Done when" says "check the logged commands", and `s8_tools caps` does. But `coop_task/trial.py` logs the command after `clip()` (R4 is enforced there), so the log never exceeds 0.05, 0.07, 1.0: on the real logs `cmd_wz` is exactly 1.0, which is the clip, not the request. The evidence that no variant asks for more is the pre-clip unit test (vx, vy) only. For yaw, the baseline rule `kp 0.003` times 640 px already asks for 1.92 rad/s at the image edge, and `gain_sched` raises it further. Changing the logger would be an `[ENV CHANGE]` (frozen at `env-v1.1`), so it is not done here. Decision for the team: accept "pre-clip unit test plus post-clip log" as the check, or log the raw command (ENV CHANGE, baseline and oracle re-run, R8).
2. **Distance-scheduled variants use the estimate where it is weakest.** Plan 8.1 schedules on the distance estimate; Stage 7 says `s7_ellipse` is good only within about 1 % from 0.12 to 0.20 m (3.4 cm median overall). `s8_speed_sched` (0.25 to 0.6 m) and `s8_gain_sched` (0.3 to 1.0 m) sit outside that range. Read their results with that in mind.
3. **`s8_hyst_stop` against the plan's wording.** The plan's variant is "distance stop instead of an area threshold", but `s8_ref` already stops on distance (Stage 7's estimator). The variant therefore tests only the hysteresis and confirmation on top of it. The estimator's stop bias by pose (3.5 to 4 mm early on D1, D2, D7; late on D3, D4) is a separate change and would need its own YAML (R1).
4. **Degraded-condition check (plan 8.2) has limits in the loop.** Baseline segmentation is blind in `dim_2` (0/8, D62) and the baseline is about 1/30 of real time in `noise_3` (D64), so those two cannot give a controller comparison in the loop. Practical set: `nominal`, `dim_1`, `noise_2`, `blur_3` (blur is the target, `blur_3` first). The team should confirm this set (it is a choice, so it needs a decision line when it is made).
5. **Short protocol vs plan 8.3.** D62 (seed 0, 8 dev poses) gives 2 asymmetric poses (D7, D8) and 6 symmetric ones. The symmetric/asymmetric split rests on very few trials; report counts next to every mean.

## 8. Results so far (2026-12-23, Nouran's laptop, dev split, seed 0 unless stated)

Raw runs are in `results/8_*` on her laptop (decisions D73 to D76 hold the numbers). What was found:

- **Nominal light, 8 dev poses (D73):** `s8_ref`, `p_lateral`, `gain_sched`, `hyst_stop` 8/8; `combined` and `speed_sched` 7/8 (D1 r2). No variant beats the reference. `p_lateral` is about 25 % slower; `speed_sched` is 6 to 7 s slower per trial; `gain_sched` and `hyst_stop` match the reference (`hyst_stop` stops about 3 mm closer, 1 mm from the lower edge of the grasp window on D8 r1 and D3).
- **D1 r2 is marginal for every pipeline (D74):** the reference also missed it (seed 2). Do not read D1 as a variant effect. Stop distance alone does not predict the grip overlap on this pose.
- **`blur_3` (D75):** 4 poses, 3 pipelines. D7 r2 times out in all of them (target hardly detected), so blur 41 cannot separate controllers. No winner.
- **Estimator finding for Member 1 (D76):** `s7_ellipse` returned 0.0 m for a tiny blob and fired a stop at 0.646 m. Not changed here.

### Still to do (needs the simulator)

1. `blur_2` (21 px) then `blur_1` for `s8_ref`, `s8_hyst_stop`, `s8_gain_sched` on D2 D3 D7 D8, then the other degraded conditions of the plan; the full 8-pose set where time allows (D62).
2. Tune the D58 values on dev poses (still untuned), only for a variant that shows a gain.
3. Pick a winner or a non-interfering pair with evidence (plan 8.4); add rows with stage = 8 to `results/technique_log.csv`; `results/8_*` figures via `s8_tools plot`.
4. Commit the `results/8_*` folders from Nouran's laptop (not in this branch yet).
5. Decide with Member 1 whether `s7_ellipse` should return no measurement for tiny blobs (D76); that would change Stage 7.
6. Confirm the Stage 5 formulas and the 0.14 m stop target of D70 (D81). Rerun `s8_p_lateral` nominal if its results are to be cited: they used the old D59 rule.

PR #12 stays a draft until there is a winner.
