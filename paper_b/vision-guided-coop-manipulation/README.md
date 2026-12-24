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
git clone https://github.com/Mohamed-AhmedThe/vision-guided-coop-manipulation.git ~/cse429-coop-vision
cd ~/cse429-coop-vision/cv_ws
colcon build --symlink-install
```

`setup_wsl.sh` makes every new terminal load this workspace and Gazebo's model path from `~/cse429-coop-vision`. Clone it elsewhere and you have to change `CSE429_REPO` in `~/.bashrc`. Run all commands of the stages from `~/cse429-coop-vision`.

Before a long batch of trials: `ros2 run coop_eval preflight` (about 6 minutes).

## Result

The final vision is `configs/pipelines/improved.yaml` (tag `vision-final`): median filter 5×5, HSV thresholds S ≥ 100 and V ≥ 20, the paper's centroid, area and controller. It equals the paper's baseline and perfect vision in nominal light and succeeds in dark light and noise where the baseline fails. Report: [`docs/report.md`](docs/report.md); demo video: [`results/12_demo/demo.mp4`](results/12_demo/demo.mp4); stage summaries: `docs/stage6_results.md`, `stage7_results.md`, `stage10_results.md`, `stage11_results.md`.

Pinned versions: environment **`env-v1.1`** (replaced `env-v1.0`, D48), vision **`vision-final`**.

## Reproduce

```bash
cd ~/cse429-coop-vision && source cv_ws/install/setup.bash
# one trial in the simulator (window-less), development pose D1
ros2 run coop_task run_experiment --launch --pipeline configs/pipelines/improved.yaml --poses D1 --conditions nominal --seeds 0 --out results/try
# Stage 10 ablation runs (development poses), e.g. the improved pipeline in dim_2
ros2 run coop_eval run_parallel --workers 2 --seeds 0 --pipeline configs/pipelines/improved.yaml --conditions dim_2 --out results/10_improved_in_loop
# Stage 11 (test set, checkout vision-final first): E2, E3, E4 and E1
git checkout vision-final
ros2 run coop_eval run_parallel --workers 2 --final --pipeline configs/pipelines/improved.yaml --poses fixed --conditions nominal --seeds 0-4 --out results/11_final/E2_improved
ros2 run coop_eval run_parallel --workers 2 --final --pipeline configs/pipelines/improved.yaml --poses T6 T7 T8 T9 T10 T11 --conditions nominal --seeds 0 --out results/11_final/E3_improved
ros2 run coop_eval run_parallel --workers 2 --final --pipeline configs/pipelines/improved.yaml --poses fixed --conditions dim_1 dim_2 noise_2 noise_3 blur_2 blur_3 --seeds 0 --out results/11_final/E4_improved
ros2 run coop_eval evaluate --final --pipeline configs/pipelines/improved.yaml --split test --conditions all --workers 6 --out results/11_final/E1_improved
# statistics and every report figure and table (results/12_report/)
python3 -m coop_eval.final_stats trials --runs results/11_final/E2_baseline results/11_final/E2_improved --a baseline --b improved --out results/11_final/stats/e2.csv
python3 -m coop_eval.report.make_all
# demo video (needs the 4 trials of results/12_demo recorded with --bag; see coop_eval/report/demo.py)
python3 -m coop_eval.report.demo
```

Replace `improved` by `baseline` or `oracle` for the other pipelines. The exact command of every result folder is in its `config/command.txt`. Offline scoring (`evaluate`) and figures F2 and F4 need the recorded dataset `data/gt/` (8.4 GB, not in git; on Member 1's laptop).

## Stage 0 suitability checks

See [`cv_ws/src/coop_sim/probe/README.md`](cv_ws/src/coop_sim/probe/README.md).

## Rules

See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`docs/decisions.md`](docs/decisions.md).
