# CLAUDE.md

Instructions for Claude Code in this repository. Read this file fully at the start of every session.

## What this project is

CSE 429 (Computer Vision and Pattern Recognition) course project. Team: Mohamed Ahmed, Nouran Wael, Mariam Mohamed.

We rebuild the two-robot grasp-and-transport task from Aljohani, Abdel-Nasser and Mysorewala, "Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators" (JURI), in ROS 2 Jazzy + Gazebo Harmonic. Then we **improve task performance by changing only the vision module**. The paper's vision (HSV thresholds, largest contour, centroid and area, proportional yaw control) is the **baseline**. The **oracle** (true poses from the simulator) is the upper bound.

## Read before doing anything

The plan, the paper and the constraints come first. Do not search the web or invent an approach before checking them. Their instructions take priority over your own defaults.

1. `docs/plan/README.md`: the overview. Scope (section 2), fairness rules R1 to R8 (section 3), metrics (section 4), stage order (section 5), repository layout (section 7), risks (section 9), open TA decisions (section 10).
2. `docs/plan/stages/stage_NN_*.md`: the instructions for the stage being worked on. Follow its steps, outputs, milestone and "Done when" list.
3. `docs/paper/Vision-Guided-Cooperative.pdf`: the paper. Stage files cite its sections, figures and tables. Read the cited parts before building anything that should match the paper.
4. `docs/decisions.md`: every decision made so far. It overrides placeholders in the stage files.
5. `CONTRIBUTING.md`: branches, reviews, commits and tags.

If the plan, the paper and the code disagree, stop and tell the user. Do not pick one silently.

## Hard rules

- **Stage order.** Stages 0 to 5 are strictly sequential (see the plan's section 5). Do not start a stage until the one before it has met its milestone, unless the user explicitly says to work ahead. If they do, mark every value that depends on the unfinished stage as a placeholder in `docs/decisions.md`.
- **Fixed vs. variable.** Everything in the plan's section 2 "fixed environment" is frozen after the `env-v1.0` tag (end of Stage 2). After that, only `coop_vision` changes. Any change to the fixed environment needs `[ENV CHANGE]` in the PR title and a re-run of baseline and oracle (R8). Tell the user before making one.
- **Fairness rules R1 to R8** apply to every stage. The ones most easily broken by accident:
  - R1: test one technique at a time against the baseline.
  - R2: tune only on development start poses and frames. The fixed position and configurations T6 to T11 are the test set, used only in Stage 11.
  - R3: split frames by sequence, never at random.
  - R4: no pipeline may exceed the baseline's speed limits.
  - R5: all task timings in sim time (`use_sim_time:=true` on every node), camera at 15 Hz. Vision cost is measured in wall-clock ms.
- **Log every decision.** Any choice that affects results (a threshold, a camera parameter, a speed, a workaround, a number of trials) gets one new line in `docs/decisions.md` in the same change: number, date, stage, decision, reason, who. Never edit an old line; add a new line that replaces it and name the one it replaces.
- **TA decisions are not ours.** Items T1 to T7 in `docs/decisions.md` (from the plan's section 10) are decided by the TA. Do not assume an answer. Use the plan's proposed default only if the user says to, and log it as a placeholder.
- **The plan is reference material.** Do not edit `docs/plan/` or `docs/paper/` unless the user asks. Record deviations in `docs/decisions.md` instead.

## Environment

- WSL2 instance `CSE429-Ubuntu`, Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic from `ros-jazzy-ros-gz`. Installed by `setup/setup_windows.bat` (Windows side) and `setup/setup_wsl.sh` (inside WSL). `cv_env_check` reports whether the install is complete and whether the GPU or software rendering (`llvmpipe`) is used.
- Keep the repo in the WSL home folder (for example `~/cse429-coop-vision`), not on `/mnt/c/...`. Building on the Windows/OneDrive side is slow and sync can corrupt build files.
- Build and source:

  ```bash
  cd cv_ws
  colcon build --symlink-install
  source install/setup.bash
  ```

- Gazebo opens a window through WSLg. Launching a simulation blocks the terminal, so run it in the background or a separate terminal, and stop the processes you started when done.
- Package layout (plan section 7): `coop_sim` (worlds, models, launch, bridge), `coop_task` (state machine, barriers, reset, runner, logging), `coop_vision` (pipelines, controllers), `coop_eval` (ground truth, evaluation, statistics, plots). Configs in `configs/`. `data/` is git-ignored. Results go to `results/<experiment>/` together with the config that produced them.

## Git

- `main` is protected. Work on the stage branch (`stage-00-setup`, `stage-01-sim-env`, ...). Merge by pull request with at least one review from another member.
- Small commits, present-tense messages. Never commit `data/`, bags (`*.mcap`, `*.db3`) or `build/ install/ log/`.
- Ask before pushing, opening PRs, or creating tags (`env-v1.0`, `vision-final`).

## Current status (update this section as stages finish)

- **Stage 0: in progress.** C1 to C10 all pass on Member 1's laptop (2026-12-19, RTF 0.70 with window, 0.76 headless). See `docs/suitability_report.md` and decisions D4 to D7 (PosePublisher for true poses, reliable QoS for images, server and window as separate processes).
  - Still open: the team's GO/NO-GO; the TA answers (T1 to T7); the proposal update (`proposal_paper_b.md` is not in the repo); Member 1's 0.3 exercise.
  - Moved to the Stage 5 handover (D18): Members 2 and 3's installs, `cv_env_check`, `gz sim shapes.sdf`, C1 to C3, 0.3 exercise, and `env_check`. Do not ask for their laptops before Stage 5.
  - Known behaviour: `DetachableJoint` starts attached, so publish `detach` first. The Gazebo window sometimes crashes under WSLg; the server keeps running.
- **Stage 1: built, all checks pass on Member 1's laptop (2026-12-19), working ahead of Stage 0 (D8).** Branch `stage-01-sim-env`. See `cv_ws/src/coop_sim/README.md`, decisions D8 to D17 and `results/1_env_check/`.
  - All environment numbers are in `cv_ws/src/coop_sim/config/env_params.yaml`; run `scripts/make_models.py` after changing it.
  - `real_time_factor` is 1.0 (D27 replaces D19): trials run in lockstep, so the speed of the laptop does not matter.
- **Stage 2: done on Member 1's laptop (2026-12-19), environment frozen as `env-v1.0`, since 2026-12-20 `env-v1.1` (D48, D49).** Branch `stage-02-skeleton`. See `cv_ws/src/coop_task/README.md`, decisions D20 to D32, `results/2_oracle_check/` (40 of 40 oracle trials succeeded, 41 to 109 s), `results/2_oracle_conditions/` and `results/2_condition_check/`.
  - Frozen: everything in `ENV_PATHS` of `coop_task/logger.py`. The runner writes `+modified` into the logs if it differs from the tag.
  - Before every long batch run `ros2 run coop_eval preflight` (D50).
  - Repeated trials differ by up to 0.2 s and 3.4 mm (D32). Vision reads `/<ns>/camera/image`, never `image_raw`.
- **Stage 3: done (2026-12-20).** Branch `stage-03-ground-truth`. See `docs/dataset.md`, `cv_ws/src/coop_eval/README.md`, decisions D33 to D37. The dataset is only on Member 1's laptop (`data/gt/`, 8.4 GB): it has to be copied at the Stage 5 handover.
- **Stage 4: done (2026-12-20), baseline frozen as `baseline-v1.0`.** Branch `stage-04-baseline`. Decisions D38 to D44, `results/4_*`. The grasp works only if the robot stops 0.135 to 0.145 m from the rim (D42).
- **Stage 5: measured (2026-12-21) on `env-v1.1`.** Branch `stage-05-measurement`. `docs/weakness_list.md`, `results/5_headroom.csv`, decisions D45 to D50. Still open: the team's agreement on the ranking and on who does what; the handover to Members 2 and 3 (copy `data/gt/`; they already installed with `setup/`).
- **Stage 6: done (2026-12-22) on Member 1's laptop, short protocol (D62).** Branch `phase-6`. What it means for the later stages: `docs/next_steps_after_stage6.md`. Adopted `s6_hsv` (dark light) and `s6_median` (noise); 14 techniques rejected. See `docs/stage6_results.md`, `results/technique_log.csv`, D62 to D64. Mariam's first draft (PR #6) was merged without review and reverted (PR #7); `main` is now protected (1 review, no force-push).
- **Stage 7: done (2026-12-23) on Member 1's laptop, short protocol (D62, D65).** Code by Nouran (PR #11, merged unfinished); fixed and finished on branch `stage-07-finish`. Adopted `s7_ellipse` (distance from the fitted ellipse, stop at 0.1453 m: `dim_1` 7/8, baseline 6/8, stops 0.138 to 0.146 m); 10 techniques rejected, no centroid or detection technique adopted. See `docs/stage7_results.md` (with the inputs for Stage 8), `results/technique_log.csv`, D65 to D69. 
- **Stage 8: done (2026-12-23) by Nouran, merged (PR #12).** No control variant adopted; Stage 10 uses `s8_ref` (D78). Decisions D57 to D61, D70 to D81.
- **Stage 9: skipped by the team (D84, D90).**
- **Stage 10: done (2026-12-24) on Member 1's laptop, vision frozen as `vision-final`.** Branch `stage-10-combined`. `improved.yaml` = `s6_median` + `s6_hsv` + baseline centroid/area + baseline controller rules with the area stop; the Stage 7 ellipse was dropped after the ablation (D85, D86). In the loop: 8/8 in nominal, dim_1, dim_2, noise_2, noise_3; 4/8 in blur_2 (baseline 8, 6, 0, 8, -, 4). See `docs/stage10_results.md`, D82 to D87. After `vision-final` no vision parameter may change. Not checked: frame time on the slowest laptop.
- **Stage 11: done (2026-12-24) on Member 1's laptop, short protocol (D88, final per D90).** Branch `stage-11-final-eval`. 44 trials + offline test frames, all at `vision-final` (390830d). Nominal: improved = baseline = oracle; degraded (E4): improved 6/6, baseline 3/5; perception gains in dark light and noise, small loss under blur. See `docs/stage11_results.md`.
- **Stage 12: cut for time (D89).** Branch `stage-12-report`. Figures and tables: `python3 -m coop_eval.report.make_all` → `results/12_report/`; report `docs/report.md`; README updated; demo video `results/12_demo/demo.mp4` by `python3 -m coop_eval.report.demo` (D91). Not done: reproduction by another member, cost on other laptops, tag `v1.0-submission`. Next free decision number: D92.
- **Stages 3 to 5:** the user asked to do them one after another on Member 1's laptop: commit and push each stage on its own branch, then start the next. Tags `env-v1.0` and `baseline-v1.0` are approved once their checks pass.

## How to work with the user

- Start each task by naming the stage and the step in its file that you are working on.
- After building something, run it and check it against the stage's "Done when" list. Report what passed, what failed and what is still unchecked. Do not report a check as passed without running it.
- When a step needs a choice the plan leaves open, give the options with one line on each, recommend one, and log the answer in `docs/decisions.md`.
