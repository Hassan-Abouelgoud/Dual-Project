# Ground-truth dataset (Stage 3)

570 sequences, 371,612 stored frames, 8.4 GB, in `data/gt/` (not in Git). Recorded on 2026-12-19/20 with `env-v1.0`. The list of sequences is also in `results/3_dataset/manifest.csv`.

## How it was recorded

`ros2 run coop_eval record_gt --set dev` and `--set test`. The oracle drives Phases 1 and 2 in lockstep, and every camera frame (15 Hz) of both robots is saved until that robot stops. Recording it again takes about 9 hours with two workers.

- 2 seeds per start pose in each of 9 lightings (nominal, dim 1 to 3, bright 1 and 2, warm, cool, low angle).
- **Detours:** one more drive per start pose (seed 10, nominal light) away from the normal path. The robot weaves about 11° to each side, backs off first, gets as close as 9 cm and backs away again. `evaluate` reports them as `nominal_detour`.
- **Image conditions** (noise, blur, hue, JPEG, and the gain of `dim_*`) are not stored. They are applied when a frame is read, with the same code and seed as in the simulation (D33).

## Layout

`data/gt/<split>/<pose>_s<seed>_<light>_<robot>/`

| File | Content |
|------|---------|
| `rgb/<frame>.png` | Camera image before the degrader, without noise. Read it with `coop_eval.dataset.Sequence`, not directly |
| `seg/<frame>.png` | True label of each pixel (labels in `env_params.yaml`) |
| `frames.csv` | Per frame: cue of the phase, visibility, true centroid and area, true distance (m), projected 3D centre, poses of camera and pipe |
| `meta.json` | Pose, seed, light, robot, number of frames, environment version |

`true_*` refer to the cue of the current phase: blue in Phase 1, red in Phase 2, at the robot's own end of the pipe.

## Splits (D35)

One drive (pose and seed) is in one split, with all its lightings and both robots. Fixed in `coop_eval/dataset.py`.

| Split | Sequences | Stored frames | Frames per condition | Use |
|-------|-----------|---------------|----------------------|-----|
| `dev_tune` | 210 | 154,699 | 16,370 (and 7,383 detour frames) | choosing thresholds and parameters |
| `dev_val` | 94 | 47,637 | 4,885 (and 3,663 detour frames) | deciding whether a technique helps |
| `test` | 266 | 169,276 | 17,779 (and 9,260 detour frames) | **Stage 11 only** (rule R2) |

`dev_val` contains the drives D1 seed 0, D2 seed 1, D3 seed 1, D4 seed 1, D6 seed 10 (detour), D7 seed 0, D8 seed 10 (detour).

Frames per condition are the same for all 20 degraded conditions and for `nominal` without detours, to within a few frames.

## Limits

- D5 is only in `dev_tune`, and D6 and D8 are in `dev_val` only as detours. The longest normal approach in `dev_val` is 1.6 m.
- In about 4 % of the frames the cue has only 1 to 49 pixels (edge of the image, or far away). They are not scored (D36).

