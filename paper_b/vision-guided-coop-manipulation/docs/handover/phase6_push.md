# Stage 6: load the bundle and push it (for Mariam)

Stage 6 was finished on Member 1's laptop on the branch `phase-6` (see `docs/stage6_results.md`). You receive it as one file, `phase-6.bundle`, and push it from your laptop.

`main` is now protected: every pull request needs one approving review from another member before it can be merged. Don't merge your own pull request.

## 1. Copy the file

Put `phase-6.bundle` in your Windows Downloads folder (USB drive or shared drive).

## 2. Load the branch (WSL terminal)

```bash
cd ~/cse429-coop-vision                  # your copy of the repository
git status                               # must say "nothing to commit"; if not, commit or stash first
git fetch origin
git bundle verify /mnt/c/Users/<windows-user>/Downloads/phase-6.bundle    # must end with "is okay"
git fetch /mnt/c/Users/<windows-user>/Downloads/phase-6.bundle phase-6:phase-6
git switch phase-6
git log --oneline -5                     # the newest commits start with "Stage 6:"
```

## 3. Check it (about 2 minutes)

```bash
cd cv_ws && colcon build --symlink-install && source install/setup.bash && cd ..
python3 -m pytest -q cv_ws/src/coop_vision/test          # all must pass
```

## 4. Push and open the pull request

```bash
git push -u origin phase-6
```

Then on GitHub, open a pull request from `phase-6` into `main`, titled "Stage 06 preprocessing and segmentation", and ask Nouran or Mohamed to review it.

## Notes

- Your earlier draft (`stage6_vision/`, PR #6) was reverted from `main` (PR #7) because it was merged without a review and did not use the project's baseline, dataset or `coop_vision` interface. It is still on the branch `mariam/stage6-vision`. Its ideas (Gaussian, median, bilateral, CLAHE, Lab, k-means, morphology, ROI, downscaling) are all in `phase-6`, now tested on our data.
- `results/technique_log.csv` is also created by Stage 7. When both are merged, keep both sets of rows under the one header.
- Decision numbers: Stage 6 uses D62 to D64; Stages 7 and 8 use D53 to D61. If `docs/decisions.md` conflicts, keep all lines in number order.
