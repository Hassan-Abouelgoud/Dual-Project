# Stage 0 suitability report

**Project:** CSE 429, cooperative grasp-and-transport, vision improvement
**Simulator under test:** ROS 2 Jazzy + Gazebo Harmonic on Ubuntu 24.04 (WSL2, instance `CSE429-Ubuntu`)
**Probe world:** `cv_ws/src/coop_sim/probe/` (decisions D1–D3)
**Status:** DRAFT. Laptop sections below are appended by `run_all_checks.py`.

## 1. Summary (fill in last)

| | Member 1 | Member 2 | Member 3 |
|---|---|---|---|
| `cv_env_check` all OK | ☐ | ☐ | ☐ |
| `gz sim shapes.sdf` opens | ☐ | ☐ | ☐ |
| OpenGL renderer (GPU, not `llvmpipe`) | | | |
| 0.3 ROS 2 exercise done | ☐ | ☐ | ☐ |
| C3 real-time factor (two cameras) | | | |
| Role | runs trials / analysis | runs trials / analysis | runs trials / analysis |

**Decision: GO / NO-GO** (circle one)

Decision gate (Stage 0): NO-GO if C1 (colors), C3 (two cameras) or C4 (true poses) fails with no workaround. C5 failing is not a blocker (IoU is dropped; centroid error uses projected positions).

## 2. Capabilities (best laptop; detail per laptop in section 4)

| # | Capability | How tested | Pass if | Result | Workaround (if not pass) |
|---|------------|------------|---------|--------|--------------------------|
| C1 | Colors | Median HSV of the blue stripe and red rim pixels (segmentation mask) in OpenCV | Blue H ≈ 100–125, red H ≈ 0–10 or 170–179 (OpenCV units) | | |
| C2 | Camera rate | Header stamps of `/robot1/camera/image` over 10 s | ≈ 15 Hz (sim time), < 5% dropped | | |
| C3 | Two cameras at once | Both robots, RGB + segmentation, all bridged; RTF from `/world/probe/stats` | RTF ≥ 0.5 on every laptop | | |
| C4 | True poses | `/world/probe/dynamic_pose/info` → `tf2_msgs/TFMessage` | Pipe and robot poses in ROS 2 with timestamps | | |
| C5 | True masks | `/robot1/seg/labels_map` | Stripe (10) and rim (20) have their own values | | |
| C6 | Camera intrinsics | `camera_info` → `image_geometry.PinholeCameraModel`; project the rim centre | fx matches the FOV; point lands on the rim | | |
| C7 | Lighting control | `/world/probe/light_config` on `sun` while running | Mean image V drops ≥ 10 | | |
| C8 | Attach/detach | `DetachableJoint` on robot1; attach, drive 20 cm, detach, drive 20 cm | Pipe follows when attached, stays when detached | | |
| C9 | Sideways motion | `VelocityControl`, `linear.y = 0.1` | ≥ 25 cm sideways, < 2 cm forward drift, < 1° yaw | | |
| C10 | Reset | `/world/probe/set_pose` for both robots and the pipe | Back within 2 cm and 2° | | |

## 3. Observations for later stages

Write here anything a later stage needs to know, for example:
- how clean the colors look (does the baseline risk never failing? see rule R7),
- the measured real-time factor, which decides whether Stage 11 uses a lowered real-time factor for every run (rule R5),
- which laptop runs the trials,
- anything about the segmentation label encoding (`labels_map` channels).

## 4. Per-laptop results

<!-- run_all_checks.py appends one section per run below this line -->
