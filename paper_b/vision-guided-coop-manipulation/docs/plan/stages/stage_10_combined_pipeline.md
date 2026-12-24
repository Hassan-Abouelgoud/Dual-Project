# Stage 10. Combined Pipeline, Ablation and Vision Freeze

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Everyone (Member 3 leads) | — | Stages 6, 7, 8 (and 9 if done) | Stage 11 |

## Objective

Assemble the adopted techniques into one improved pipeline, prove that each part still helps when combined, and freeze the vision before the final test.

## Why this stage matters

Techniques can interfere. For example, a filter chosen on the baseline masks in Stage 7 may be unnecessary, or even harmful, on the cleaner masks from Stage 6. The ablation shows what each part contributes in the final system, which is the core result of the report.

## Requirements

- adopted techniques and their parameters from `docs/decisions.md`
- runner, `evaluate.py`, dev data only

## Instructions

### 10.1 Assemble

Build `configs/pipelines/improved.yaml`: best preprocessing → best segmentation → best estimators → best controller. If Stage 9 was done and the learned segmenter beat the classical one, build `improved_learned.yaml` as a second candidate.

### 10.2 Re-tune lightly

Some parameters may need small adjustments now that the inputs are cleaner (for example the Kalman noise values). Re-tune **only** on `dev_tune` and dev poses, and only the parameters that clearly need it. Log every change.

### 10.3 Ablation (leave one out)

Remove one part at a time and run each version offline on `dev_val` and in the loop on dev poses, same seeds:

| Version | Preproc. | Segm. | Estimation | Control | Results |
|---------|----------|-------|------------|---------|---------|
| Baseline | — | — | — | — | |
| Improved (all) | ✓ | ✓ | ✓ | ✓ | |
| − preprocessing | | ✓ | ✓ | ✓ | |
| − segmentation | ✓ | | ✓ | ✓ | |
| − estimation | ✓ | ✓ | | ✓ | |
| − control | ✓ | ✓ | ✓ | | |
| Oracle | perfect | perfect | perfect | ✓ (improved) | |

If removing a part makes no difference, drop it: a simpler pipeline is better. The oracle row with the improved controller shows how much of the remaining gap is perception and how much is control.

### 10.4 Cost check

Measure ms per frame of the final pipeline on the **slowest** team laptop. It must fit in the 66 ms budget. If not, remove or simplify the most costly part with the smallest ablation effect.

### 10.5 Freeze the vision

1. Final check on dev poses: the improved pipeline completes the task at least as reliably as the baseline in nominal and degraded conditions.
2. Tag the repository `vision-final`. From here on, no vision parameter changes. Stage 11 only measures.

## Outputs

- `configs/pipelines/improved.yaml` (and `improved_learned.yaml` if any)
- ablation table and figure in `results/10_ablation/`
- Git tag `vision-final`

## Milestone

**The improved pipeline and its ablation are measured on dev data, the pipeline fits the frame budget, and the vision is frozen as `vision-final`.**

## Done when

- [ ] Every remaining part of the pipeline has a measured contribution in the ablation
- [ ] Parts with no effect have been removed
- [ ] ms per frame fits the budget on the slowest laptop
- [ ] Tag `vision-final` exists, and no test poses have been used so far

## Common problems

| Problem | Fix |
|---------|-----|
| The combination is worse than one part alone | A pair of techniques interferes; ablate pairs, keep the better one |
| Tempted to "just check" the test poses before freezing | Don't. It breaks rule R2 and weakens every claim in the report |
