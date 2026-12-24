# Paper B: Vision-Guided Cooperative Manipulation

**Vision-Guided Cooperative Manipulation Framework for Synchronized Grasping and Transport of Cylindrical Objects Using Dual Mobile Manipulators** (JURI, 2026)

- **Paper:** [DOI 10.64589/juri/231576](https://doi.org/10.64589/juri/231576)
- **Official code:** not listed in the paper
- **Team:** Mohamed Ahmed, Nouran Wael, Mariem Mohamed
- **Our code:** [`vision-guided-coop-manipulation/`](vision-guided-coop-manipulation/), imported from [Mohamed-AhmedThe/vision-guided-coop-manipulation](https://github.com/Mohamed-AhmedThe/vision-guided-coop-manipulation) with its full history (see [Repository History](../README.md#repository-history); old and new commit hashes: [`import_commit_map.txt`](import_commit_map.txt))
- **Proposal:** [proposal_paper_b.md](proposal_paper_b.md)

## Method

Two mobile manipulators find a cylindrical object with HSV color thresholding, approach it with a proportional controller, and grasp, lift, transport and place it together. Event-based barriers (grip, lift, place) keep the two robots synchronized without direct robot-to-robot messaging.

Our work rebuilds this in ROS 2 Jazzy and Gazebo Harmonic, keeps the paper's vision as the **baseline**, uses true simulator poses as the **oracle**, and improves task performance by changing only the vision module.

## Status

Complete through the final evaluation: stages 1 to 8, 10, 11 and 12 are done on one team member's laptop (Stage 9, a learned detector, was skipped by the team). The vision pipeline is frozen as `vision-final`, it was run once on the held-out test set, and a [report](vision-guided-coop-manipulation/docs/report.md) and a [demo video](vision-guided-coop-manipulation/results/12_demo/demo.mp4) exist. Still open in the imported project's own notes: the Stage 0 sign-off (team GO/NO-GO and the TA answers), a reproduction by another team member, and the vision cost measured on other laptops. Main results are in the [root README](../README.md#experiments-and-results-1) and in [`docs/stage11_results.md`](vision-guided-coop-manipulation/docs/stage11_results.md).

## How to Run

The simulation needs **Ubuntu 24.04 with ROS 2 Jazzy and Gazebo Harmonic**, set up in WSL2 on Windows by the scripts in [`vision-guided-coop-manipulation/setup/`](vision-guided-coop-manipulation/setup/) (`setup_windows.bat`, then `setup_wsl.sh` inside WSL).

```bash
cd paper_b/vision-guided-coop-manipulation/cv_ws
colcon build --symlink-install
source install/setup.bash
ros2 run coop_eval preflight        # about 6 minutes, before every long batch
```

Notes:
- The imported repository's own README and scripts assume it is the repository root and that it is cloned to `~/cse429-coop-vision`. `setup_wsl.sh` sets `CSE429_REPO` for that path. Here the folder is `paper_b/vision-guided-coop-manipulation`, so either set `CSE429_REPO` in `~/.bashrc` to it, or clone the original repository for the setup.
- Keep the repository in the WSL home folder, not on `/mnt/c/...`.
- The ground-truth dataset (8.4 GB) is not in Git. See [`docs/dataset.md`](vision-guided-coop-manipulation/docs/dataset.md).
- The imported README's commands use the tags `env-v1.1` and `vision-final`. In this repository they are named `paper-b-env-v1.1` and `paper-b-vision-final`.
- Stage instructions, fairness rules R1 to R8 and the decision log are in [`docs/`](vision-guided-coop-manipulation/docs/).

## Other files in this folder

`model.py` and `train.py` are placeholders from the shared project template. Paper B uses no trained model, so the simulation code does not use them.
