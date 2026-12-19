# CSE 429: Vision for cooperative grasp-and-transport

Rebuild of Aljohani, Abdel-Nasser and Mysorewala (JURI) in ROS 2 Jazzy + Gazebo Harmonic, then improve task performance by changing only the vision module. The full plan and the fairness rules R1–R8 are in [`docs/plan/README.md`](docs/plan/README.md); each stage has its own instructions file in [`docs/plan/stages/`](docs/plan/stages/). The paper is in [`docs/paper/`](docs/paper/). Installers are in [`setup/`](setup/). Instructions for Claude Code are in [`CLAUDE.md`](CLAUDE.md).

Team: Mohamed Ahmed, Nouran Wael, Mariam Mohamed.

## Layout

```
cv_ws/src/
  coop_sim/      worlds, models, launch files, bridge config
    probe/       Stage 0 probe world and the C1–C10 suitability checks
  coop_task/     phase state machine, barriers, trial reset, experiment runner, logging
  coop_vision/   VisionPipeline interface, oracle, baseline, techniques, controllers
  coop_eval/     ground-truth recorder, offline evaluation, statistics, plots
configs/         start_poses.yaml, conditions.yaml, pipelines/
data/            (git-ignored) bags, frames, ground truth
results/         CSV logs and figures, one folder per experiment
docs/            plan/ (overview + stage files), paper/, suitability report, decisions log, report drafts
setup/           setup_windows.bat, setup_wsl.sh
```

## Build

```bash
wsl -d CSE429-Ubuntu
cd ~/cv_ws          # or wherever you cloned this repo's cv_ws/
colcon build --symlink-install
source install/setup.bash
```

## Stage 0 suitability checks

See [`cv_ws/src/coop_sim/probe/README.md`](cv_ws/src/coop_sim/probe/README.md).

## Rules

See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`docs/decisions.md`](docs/decisions.md).
