# Stage 12. Analysis, Report and Demo

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 3 (lead) | Everyone writes their own stages' sections | Stage 11 | Final submission |

## Objective

Turn the results into a clear report and a demo, and make the repository reproducible.

## Requirements

- Stage 11 results, `results/technique_log.csv`, ablation (Stage 10), `docs/decisions.md`
- the deadline and the required deliverables from the TA (README, section 10)

## Instructions

### 12.1 Figures and tables

| # | Content | From |
|---|---------|------|
| F1 | System overview: environment, the vision module, where each technique sits | — |
| F2 | Example frames: baseline vs. improved masks under several conditions | E1 |
| F3 | Perception metrics per condition, baseline vs. improved vs. oracle | E1 |
| F4 | Area (and ellipse) vs. true distance, with the stop threshold | Stages 4 and 7 |
| F5 | Centering error over time, both robots (like the paper's Figure 2) | E2 |
| F6 | Phase-duration breakdown (like the paper's Figure 5) | E2 |
| F7 | Grip latency vs. asymmetry \|Δd\| (like the paper's Figure 8) | E3 |
| F8 | Robustness curves | E4 |
| T1 | Repeatability table (like the paper's Table 1), both pipelines | E2 |
| T2 | Generalization table (like the paper's Table 2), both pipelines | E3 |
| T3 | Per-technique results (from the technique log) | Stages 6 to 9 |
| T4 | Ablation | Stage 10 |
| T5 | Cost per laptop | E5 |

Generate every figure and table with scripts in `coop_eval/report/`, from the logs, so they can be rebuilt with one command.

### 12.2 Report structure

1. **Introduction:** the paper, its HSV limitation, the goal of improving the task through vision.
2. **Environment:** the simulation and what was fixed, including every difference from the paper (from `docs/decisions.md`).
3. **Method:** baseline, oracle, the techniques in each group, the fairness rules and the dev/test split.
4. **Experiments:** E1 to E5, metrics, statistics.
5. **Results:** perception, servoing, task, robustness, cost, ablation.
6. **Discussion:** what helped and why, what didn't, how close to the oracle, sim-to-real limits.
7. **Limitations and future work:** from the failure catalogue.

### 12.3 Demo

1. Record one trial from an asymmetric start (for example T6) with the baseline and with the improved pipeline, same seed, bags on.
2. Make a side-by-side video with ffmpeg: both robots' camera views with the mask, centroid and ±30 px band drawn on, plus the Gazebo view, plus a timer.
3. Add one degraded condition (for example `dim_2`) where the baseline struggles and the improved pipeline doesn't, if E4 shows one.

### 12.4 Reproducibility

1. README with: setup (`setup/`), how to build, how to run one trial, how to run each experiment, how to rebuild every figure.
2. Pin the tags `env-v1.0` and `vision-final` in the README.
3. Ask one team member who didn't write a part to reproduce one table from a clean checkout.
4. Tag the final version `v1.0-submission`.

## Outputs

- report, demo video, presentation (if required)
- figure and table scripts
- tagged, documented repository

## Milestone

**Report, demo and code complete; another person can reproduce the results from the repository.**

## Done when

- [ ] Every claim in the report points to a table or figure built from the logs
- [ ] Every difference from the paper is stated
- [ ] The demo shows baseline and improved side by side, same start and seed
- [ ] A team member reproduced at least one table from a clean checkout
- [ ] Tag `v1.0-submission` exists
