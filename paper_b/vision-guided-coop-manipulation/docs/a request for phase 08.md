# A request for Phase 08 (Stage 8, vision-based control)

Written by Nouran (with Claude), 2026-12-22. Branch `phase-08`. This file lists what the Stage 8 code still needs from the team and from the dataset, and the checks nobody could run yet. Nothing in it is a result.

## 1. What is on this branch

| Item | Where | State |
|---|---|---|
| Five control variants and the reference controller | `cv_ws/src/coop_vision/coop_vision/s8_control.py` | written, unit-tested |
| Six YAMLs (`s8_ref`, `s8_p_lateral`, `s8_gain_sched`, `s8_speed_sched`, `s8_hyst_stop`, `s8_combined`) | `configs/pipelines/` | written, one controller change each (R1) |
| Analysis tool: `report`, `caps`, `plot` | `cv_ws/src/coop_vision/coop_vision/s8_tools.py` | written, unit-tested on synthetic logs |
| Decisions | `docs/decisions.md` D57 to D61, D65 | D57 and D58 are placeholders |
| Tests | `cv_ws/src/coop_vision/test/` | 137 pass (Stage 6 + 7 + 8), synthetic data only |

Stage 7 is merged into `main` (PR #11). Its code is there, its results are not.

## 2. What is missing, and who can supply it

| # | Missing | Why Stage 8 needs it | Who |
|---|---|---|---|
| 1 | The dev dataset (`data/gt`, `cse429_gt_dev.tar`) on Nouran's laptop | Stage 7 tuning and scoring, and the `calibrate` and `stop-area` runs | Member 1 (generating it now) |
| 2 | The chosen Stage 7 estimator and its tuned parameters | D57: every `s8_*.yaml` uses `s7_kalman_distance` as a placeholder, and its `k` is still `null`, so no Stage 8 YAML runs yet | Nouran, after Stage 7 results (short protocol D62) |
| 3 | `k`, `k_major` and the `s7_subpixel` stop area, from `s7_tools calibrate` / `stop-area` | The distance variants refuse to run without them | Nouran, needs item 1 |
| 4 | `results/technique_log.csv` rows for Stage 7 | The plan and Member 1's note ask for them; Stage 8 builds on the winner | Nouran |
| 5 | Tuned Stage 8 values (all of D58 is a starting guess) | Tune on dev poses, nominal light (plan 8.2) | Nouran, needs items 1 to 3 |
| 6 | In-loop runs of every variant against `s8_ref` | Phase times, grip latency, stop error, settling, success (plan 8.3). Short protocol D62: seed 0, 8 dev poses, baseline vision, target conditions (blur first) | Nouran, simulator on her WSL |
| 7 | The check under the degraded conditions of Stage 5 | A variant that is fast in nominal light but fails in dim light or blur is not an improvement (plan 8.2) | Nouran |
| 8 | The winner, or a combination of two non-interfering variants, with evidence | Plan 8.4, `docs/decisions.md` | Nouran, then review by Member 1 |
| 9 | Figure-2-style plots and `results/8_*` | Plan outputs | Nouran, via `s8_tools plot` |

Not possible in the cloud session that wrote this branch: no dataset, no ROS 2 simulator, no GPU. Everything under items 2 to 9 has to run on a team laptop.

## 3. Commands once the dataset and the Stage 7 winner exist

```bash
ros2 run coop_eval preflight
python3 -m coop_vision.s7_tools calibrate --pipeline configs/pipelines/s7_area_model.yaml --write
python3 -m coop_vision.s8_tools caps --runs results/8_ref results/8_<variant>
python3 -m coop_vision.s8_tools report --runs results/8_ref results/8_<variant> --out results/8_report.csv
python3 -m coop_vision.s8_tools plot --runs results/8_ref results/8_<variant> --pose D7 --seed 0 --out results/8_fig2_D7.png
```

In-loop runs use `run_parallel` as in the handover note. Never `--split test` or `--final` (R2).

## 4. Decisions and values that need a human check

- **D57** (placeholder estimator): replace the `pipeline:` block of all six `s8_*.yaml` in one commit when Stage 7 picks its estimator, and run `s8_ref` first.
- **D58** (all controller values untuned): `kp_lateral 0.0002`, `min_speed 0.015`; `kp_far 0.004`, `kp_near 0.002`; `speed_near 0.02`; `band 0.005`, `confirm_frames 2`; `error_full 300`, `min_scale 0.3`.
- **D59**: Phase 1 P-control slows near the exit edge (Nouran's choice). The rule "keep the last speed while the stripe is absent" is an open choice by Claude: confirm or change it.
- **D65**: cut-off 1.0 m, Stage 5 formulas, stop target 0.14 m. Written from the team's answer, still marked "Nouran to confirm".
- The baseline controller's yaw gain can already ask for more than 1.0 rad/s (`kp 0.003` times 640 px). The task clips it. `gain_sched` raises Kp far away (0.004), so it will be clipped more. Check this in the logs before reading too much into its result.
- Variants 1 to 5 are untested in combination. Plan 8.4 allows a combination of two that do not interfere: that check is open.

## 5. Open questions for the team

- Is the in-loop part feasible on Nouran's laptop (speed, RAM)? `preflight` will show it.
- Who reviews Stage 8 (the handover says Member 1)? Who approves the PR into the protected `main`?
