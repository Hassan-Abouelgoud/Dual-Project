# Next steps after Stage 6 (for everyone)

From Member 1, 2026-12-22. Stage 6 is done (`docs/stage6_results.md`, decisions D62 to D64). This note says what it changes for Stages 7 to 12. Read it before you continue your stage.

## 1. What Stage 6 left us

| Weakness (Stage 5) | State after Stage 6 | Who takes it next |
|---|---|---|
| 1. Blind in the dark (`dim_2`, `dim_3`) | **Fixed by `s6_hsv`** in `dim_1` and `dim_2` (0/8 → 8/8 trials). `dim_3` not measured. | Stage 10: measure `dim_3` once |
| 2. Loses the far rim under motion blur | **Still open.** No adopted technique helps in `blur_3` (about 69 % detection). | **Stage 7 (main target)**, Stage 8 |
| 3. Stops too close in weak light | **Fixed by `s6_hsv`** in `dim_1` (stop 0.136 to 0.141 m, all grasps succeed) | Stage 7 distance estimate is no longer needed for this, but still for blur |
| 4. False detections in noise | **Fixed by `s6_median`** (`noise_3` false positives 100 % → 3 %) | — |
| 5. Slow in strong noise | **Fixed by `s6_median`** (40 → 7.5 ms per frame in `noise_3`) | — |
| 6. Stripe at the wrong end | Not fixed (`s6_roi` rejected); still no failed trial from it | Stage 7 tracking, only if cheap |

**Adopted:** `configs/pipelines/s6_hsv.yaml` (HSV S ≥ 100, V ≥ 20) and `configs/pipelines/s6_median.yaml` (5×5 median filter before the thresholds). **Lead for blur:** `s6_ycrcb` found 93 % in `blur_3` (baseline 69 %), but it was rejected for 100 % false positives in noise. With `s6_median` in front of it, that problem may go away: worth one test in Stage 10.

## 2. Rules that now apply to every stage

- **Short test protocol (D62)** for Stages 7 to 11, instead of the plan's full protocol:
  1. tune with small grids (at most 3 settings) on `dev_tune`, every 6th frame, target conditions plus `nominal`;
  2. reject techniques that don't improve their target on `dev_tune`;
  3. score the rest offline on `dev_val` in `nominal dim_1 dim_2 noise_2 noise_3 blur_3`;
  4. in the loop only the 1 or 2 winners: 8 dev poses, seed 0, their target conditions only;
  5. every tested technique gets a row in `results/technique_log.csv`.
  Stage 11's number of trials is still the TA's decision (T6).
- **Don't run the baseline in the loop in `noise_3`.** It runs at about 1/30 of real time, about 2 hours per trial (D64). Compare in `noise_3` offline, or with a pipeline that has the median filter.
- **Tools you can reuse** (`cv_ws/src/coop_vision/coop_vision/s6_tools.py`):
  - `python3 -m coop_vision.s6_tools tune --pipeline <yaml> --settings '[{...}, {...}]' --conditions ... --out results/<n>_tune/<name>.csv`: tuning with `evaluate`'s own scoring, on `dev_tune` only.
  - `python3 -m coop_vision.s6_tools calibrate --pipeline <yaml>`: the stop area at 0.1453 m, the D43 way. Run it for every pipeline whose mask or area changes. If the result is more than about 2 % from 12,618 px², the stop threshold must be recalibrated.
- **`main` is protected**: every pull request needs one approving review from another member. Never merge your own pull request.
- **Decision numbers:** Stages 7 and 8 use D53 to D61, Stage 6 uses D62 to D64. **Next free number: D65.** When branches meet in `docs/decisions.md`, keep every line, in number order.
- **`results/technique_log.csv`:** Stage 6 has 16 rows. Stage 7's branch creates the same file with the header only. When merging, keep one header and all rows.

## 3. Stage by stage

### Stage 7, feature estimation (Nouran, branch `stage-07-feature-estimation`)

- Keep testing on the **baseline segmentation**, as the plan says (R1). Don't build on `s6_hsv` or `s6_median` here.
- Your `s7_*.yaml` parameters are untuned starting values (D56). Tune them with the short protocol.
- **Main target is now weakness 2 (blur):** `blur_3` and `blur_2`, far rims. Weakness 3 is already fixed by Stage 6, so a distance estimate is useful mainly where blur shrinks the rim's area.
- Add your rows to `results/technique_log.csv` after merging `main` (see section 2).

### Stage 8, vision-based control (Nouran, branch `stage-08-control`)

- It waits for Stage 7's chosen estimator (D57 uses a placeholder).
- Target conditions: blur, where the robot turns on the spot looking for the rim (Stage 5: forward motion in only 4 to 7 % of frames).
- Its in-loop tests run on the baseline vision. Short protocol: seed 0, 8 dev poses.

### Stage 9, learned detector (Member 2, only if the TA approves T3)

- Compare with **`s6_hsv`** as "best classical (Stage 6)" in the plan's table 9.4, and with `s6_median` in noise.
- The bar is high: `s6_hsv` already finds 98.5 % in `nominal`, `dim_1` and `dim_2` at about 2 ms per frame. A learned detector is worth it only if it helps in **blur**.

### Stage 10, combined pipeline (everyone, Member 3 leads as in the plan)

- Assemble `configs/pipelines/improved.yaml`: **median 5×5 → HSV S ≥ 100, V ≥ 20** → Stage 7 estimator → Stage 8 controller. Both Stage 6 parts are simple to combine: a class that applies the median filter, then `ColourSpace` with the new limits (`coop_vision/s6.py`).
- Check the interaction first: the median filter was only tested with the paper's thresholds, and the new HSV limits only without a filter. Score the pair offline on `dev_val` (6 conditions) before anything else, especially `dim_2` (cue pixels are dark and thin) and `noise_3` (the lower V limit lets in more noise).
- Run `s6_tools calibrate` on the combined pipeline (stop area).
- Try `s6_ycrcb` with the median filter once, for blur (section 1).
- Measure `dim_3` once, offline.
- Ablation (10.3) with the short protocol: seed 0, 8 dev poses.
- Cost (10.4): Stage 6's numbers come from Member 1's laptop. Check the final pipeline on the slowest laptop.

### Stage 11, final evaluation

- Uses only `vision-final`. The trial numbers wait for the TA (T6).
- The baseline cannot be run in the loop in `noise_3` (D64). Decide before Stage 11 how to report that condition: offline only, or a time limit per trial.

### Stage 12, report

- Stage 6's results for the report: `docs/stage6_results.md` (tables), `results/technique_log.csv` (all 16 techniques with reasons), in-loop data in `results/6_*_in_loop/`.
- The strongest single result so far: in `dim_2` the baseline completes 0 of 8 trials, `s6_hsv` 8 of 8, at nominal speed.

## 4. Still open for the team

- [ ] TA answers T1 to T7 (`docs/decisions.md`)
- [ ] Agreement on the Stage 5 weakness ranking and roles
- [ ] Review and merge Stage 6's pull request
- [ ] Members 2 and 3: the dataset copy (`data/gt/` dev part), if not done yet
