# coop_task: the task, the trials and the experiment runner (Stage 2)

Run everything from the repository's root folder.

```bash
ros2 run coop_task run_experiment --launch --pipeline configs/pipelines/oracle.yaml \
    --poses dev --conditions nominal --seeds 0-4 --out results/<name>
```

`--launch` starts the simulation without a window and restarts it every 8 trials (D31). To watch, start `ros2 launch coop_sim sim.launch.py` yourself and leave it out. `--resume` continues an interrupted batch, `--bag` also records to `data/bags/`. Trials take about 3 to 4 times their simulated duration.

| File | Content |
|------|---------|
| `run_experiment.py` | The batch runner. Refuses test poses without `--final` (rule R2) |
| `trial.py` | Phases 1 to 5B, barriers, grip and safety checks, lockstep (D27) |
| `logger.py` | `trials.csv`, `frames.csv`, environment and vision versions |
| `start_poses.py`, `conditions.py` | Start poses with seeded jitter; light conditions |
| `image_degrader.py` | Node between camera and vision: camera noise and image conditions |
| `sim_control.py` | Arms, grippers, attach, reset |
| `env_check.py`, `condition_check.py` | Checks of the Stage 1 environment and of the conditions |

**Adding a pipeline:** implement `VisionPipeline` (and, if needed, `ApproachController`) from `coop_vision/interfaces.py`, and add a YAML file in `configs/pipelines/` that names the classes and their parameters.

**Simulation problems** (server does not start, images stop coming) are not vision failures: the runner restarts the simulation, repeats the trial and notes it in `sim_problems.txt`. Single lost images are counted in `frames_lost`.

**Logs:** times are simulated seconds. `t_phase*` include waiting at the barrier. `stop_distance` is the true camera-to-rim distance after Phase 2 (target 0.14 m). `approach` is the distance driven in Phase 2. `env_version` ends in `+modified` if frozen files differ from the `env-v*` tag. In `frames.csv`, `cmd_*` is the command computed from that frame; it takes effect one frame later. The oracle's `proc_ms` includes waiting for the true mask, so it is not a vision cost.
