# Stage 2. Task Skeleton, Interfaces, Experiment Runner and Environment Freeze

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 1 | Member 3 (interfaces), Member 2 (conditions and logging) | Stage 1 | Stage 3 |

## Objective

Run the full seven-phase task end to end with **oracle vision** (true positions from the simulator), define the interfaces every vision pipeline will plug into, build the automatic experiment runner, define the start poses and the degraded conditions, then **freeze** the environment.

## Why this stage matters

After this stage, the only thing that may change is the vision. This stage builds everything else and checks it with perfect vision, so a failure later is known to come from the vision. The oracle also becomes the upper bound for every comparison.

## Requirements

- Stage 1 environment
- Paper Section 3.2 and 3.3 (phases, barriers, timeouts, speeds)
- Python `threading`, rclpy `MultiThreadedExecutor`

## Instructions

### 2.1 Interfaces (`coop_vision/interfaces.py`)

Every pipeline, from the baseline to the learned detector, implements the same interface:

```python
@dataclass
class Measurement:
    detected: bool
    cx: float = float('nan')      # centroid x (px)
    cy: float = float('nan')
    area: float = 0.0             # mask area (px^2)
    distance: float = float('nan')# estimated distance to the rim (m), if the pipeline has one
    mask: np.ndarray | None = None# binary mask, for offline evaluation
    proc_ms: float = 0.0          # wall-clock processing time

class VisionPipeline:
    def __init__(self, config: dict): ...
    def reset(self): ...                               # clears filters and memory between trials
    def process(self, bgr: np.ndarray, cue: str, stamp: float) -> Measurement: ...
        # cue is 'blue' (Phase 1) or 'red' (Phase 2)

class ApproachController:
    def __init__(self, config: dict): ...
    def phase1(self, m: Measurement, stamp: float) -> tuple[Twist, bool]: ...   # (command, finished)
    def phase2(self, m: Measurement, stamp: float) -> tuple[Twist, bool]: ...
```

A pipeline is selected by a YAML file in `configs/pipelines/`, for example `baseline.yaml` names the classes and their parameters. No pipeline code is called any other way.

### 2.2 Oracle pipeline (`coop_vision/oracle.py`)

Implements `VisionPipeline` from ground truth: centroid and area from the segmentation image (or from projecting the true 3D cue position), true distance from the poses. Use it with the baseline controller for now. It is the "perfect vision" reference.

### 2.3 Phase state machine and barriers (`coop_task/`)

One thread per robot, on one host, as in the paper:

| Phase | Action | Exit |
|-------|--------|------|
| 1 Blue lateral alignment | `controller.phase1(...)` | controller reports finished |
| 2 Red rim approach | `controller.phase2(...)` | controller reports finished |
| 3A Grip | arm to grasp pose, gripper to 60%, set `gripped`, wait at the **grip barrier** | both flags set (timeout 300 s) |
| 3B Lift | arm to lift height, set `lifted`, wait at the **lift barrier** | both set (timeout 300 s) |
| 4 Transport | both translate 1.0 m sideways at 0.1 m/s | distance reached |
| 5A Place | lower to placement height, pause 1.5 s, set `placed`, wait at the **placement barrier** | both set (timeout 180 s) |
| 5B Release | grippers to 50%, detach | done |

Implement each barrier with two `threading.Event` flags. A timeout ends the trial as a failure with the reason logged. Use sim time for all waits and timestamps.

Add an automatic **safety check** to every trial: lift must never start before both robots have set `gripped`. A violation is logged as a failure.

### 2.4 Speed limits (fairness rule R4)

Write the maximum speeds into `configs/limits.yaml`: lateral 0.07 m/s (paper Phase 1), forward approach speed, maximum yaw rate. The paper's main text doesn't give the Phase 2 forward speed (it is in its supplementary Table S2), so pick a value, record it in `docs/decisions.md`, and apply it to every pipeline. The task node clips every command to these limits, whatever the pipeline asks for.

### 2.5 Start poses (`configs/start_poses.yaml`)

Two separate sets (rule R2):

| Set | Poses | Used in |
|-----|-------|---------|
| **test** | the fixed position, and T6 to T11 with the paper's approach distances d(R1), d(R2) from Table 2 | Stage 11 only |
| **dev** | about 8 other poses: different distances (0.2 to 2.2 m), both symmetric and asymmetric, none equal to a test pose | Stages 3 to 10 |

**Seeded jitter:** each trial adds a small random offset to the start pose (for example ±2 cm and ±2°) from a seed. The same seed always gives the same offset. Without this, repeated simulation trials are identical and statistics mean nothing.

### 2.6 Conditions (`configs/conditions.yaml`) (rule R7)

Define the conditions once. Two kinds:

**Scene conditions** (changed in Gazebo through the light configuration service): sun intensity at several levels (very dim to very bright), a warm and a cool color tint, a low-angle light that causes strong shading.

**Image conditions** (applied by an `image_degrader` node between the camera and the vision, seeded): extra Gaussian noise at several levels, motion blur at several lengths, a color shift (hue offset) at several levels, JPEG compression.

Give each a short name, for example `nominal`, `dim_2`, `bright_1`, `warm`, `noise_2`, `blur_3`, `hue_+5`. All vision pipelines receive their images through the degrader, which passes images unchanged in `nominal`.

### 2.7 Logging (`coop_task/logger.py`)

Two CSV files per trial, plus an optional bag:

- **trials.csv** (one row per trial): `trial_id, pipeline, condition, pose_set, pose_id, seed, success, failure_reason, t_phase{1,2,3A,3B,4,5A,5B}_{r1,r2}, grip_latency, total_time, stop_distance_{r1,r2}, safety_ok, env_version, vision_version`
- **frames.csv** (one row per processed frame): `trial_id, robot, phase, stamp, detected, cx, cy, area, distance, error_px, cmd_vx, cmd_vy, cmd_wz, proc_ms`
- **bag** (MCAP, optional per run): images, true poses, segmentation images, commands. Turn on for debugging and for the demo, off for long batches (they are large).

### 2.8 Experiment runner (`coop_task/run_experiment.py`)

```bash
ros2 run coop_task run_experiment \
    --pipeline configs/pipelines/oracle.yaml \
    --poses dev --conditions nominal --seeds 0-4 \
    --out results/2_oracle_check
```

For every (pose, condition, seed): reset the trial, set the condition, reset the pipeline, run, log, and continue with the next trial even if this one failed or timed out. At the end, print the success rate and mean task time.

### 2.9 Check, then freeze

1. Run the oracle on all dev poses, nominal condition, 5 seeds each.
2. Check that the timings are reasonable (task times in tens of seconds, similar order to the paper's 50 to 87 s) and that `safety_ok` is always true.
3. Freeze: tag the repository `env-v1.0`. From now on, the world, models, phases, barriers, limits, start poses and conditions do not change (rule R8). Write the tag into every log row (`env_version`).

## Outputs

- `coop_task` package: state machine, barriers, logger, runner, reset, image degrader
- `coop_vision/interfaces.py` and the oracle pipeline
- `configs/limits.yaml`, `start_poses.yaml`, `conditions.yaml`
- oracle check results in `results/2_oracle_check/`
- Git tag `env-v1.0`

## Milestone

**The oracle completes the full task automatically on every dev pose, with the safety check always passing; environment tagged `env-v1.0`.**

## Done when

- [ ] Oracle success rate is 100% (or every failure is explained and fixed) on dev poses, nominal, 5 seeds
- [ ] `safety_ok` is true in every trial
- [ ] Running the same seed twice gives the same start pose, and different seeds give different ones
- [ ] Every condition visibly changes the image, and `nominal` leaves it unchanged
- [ ] A batch of trials runs unattended from one command
- [ ] Tag `env-v1.0` exists

## Common problems

| Problem | Fix |
|---------|-----|
| Barriers deadlock | Each robot must set its own flag **before** waiting for the partner's |
| Timings differ between laptops | Use sim time everywhere (`use_sim_time:=true`) |
| The oracle fails at the grasp | It's an environment problem, fix it now (Stage 1, section 1.5), before freezing |
| Light changes don't apply | Check the light's name in the world and the service name with `gz service -l` |
