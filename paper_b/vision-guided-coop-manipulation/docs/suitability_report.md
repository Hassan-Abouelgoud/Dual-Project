# Stage 0 suitability report

**Project:** CSE 429, cooperative grasp-and-transport, vision improvement
**Simulator under test:** ROS 2 Jazzy + Gazebo Harmonic on Ubuntu 24.04 (WSL2, instance `CSE429-Ubuntu`)
**Probe world:** `cv_ws/src/coop_sim/probe/` (decisions D1–D3)
**Status:** DRAFT. Laptop sections below are appended by `run_all_checks.py`.

## 1. Summary (fill in last)

| | Member 1 | Member 2 | Member 3 |
|---|---|---|---|
| `cv_env_check` all OK | ☑ (13/13) | ☐ | ☐ |
| `gz sim shapes.sdf` opens | ☑ (3 of 3 starts) | ☐ | ☐ |
| OpenGL renderer (GPU, not `llvmpipe`) | D3D12 (NVIDIA RTX 3050 6GB Laptop) | | |
| 0.3 ROS 2 exercise done | ☐ | ☐ | ☐ |
| C3 real-time factor (two cameras) | 0.70 with window, 0.76 headless | | |
| Role | runs trials / analysis | runs trials / analysis | runs trials / analysis |

**Decision: GO / NO-GO** (circle one): *to be decided by the team.* Member 1's laptop: all ten checks pass. Members 2 and 3 run their checks at the Stage 5 handover (D18); until then all work runs on Member 1's laptop.

Decision gate (Stage 0): NO-GO if C1 (colors), C3 (two cameras) or C4 (true poses) fails with no workaround. C5 failing is not a blocker (IoU is dropped; centroid error uses projected positions).

## 2. Capabilities (best laptop; detail per laptop in section 4)

| # | Capability | How tested | Pass if | Result | Workaround (if not pass) |
|---|------------|------------|---------|--------|--------------------------|
| C1 | Colors | Median HSV of the blue stripe and red rim pixels (segmentation mask) in OpenCV | Blue H ≈ 100–125, red H ≈ 0–10 or 170–179 (OpenCV units) | **Pass.** Blue H=120, red H=0 |  |
| C2 | Camera rate | Header stamps of `/robot1/camera/image` over 10 s | ≈ 15 Hz (sim time), < 5% dropped | **Pass.** 15.00 Hz sim time, 0% dropped | Subscribe with reliable QoS (D5) |
| C3 | Two cameras at once | Both robots, RGB + segmentation, all bridged; sim time / wall time from the image stamps over 20 s (D7) | RTF ≥ 0.5 on every laptop | **Pass on Member 1's laptop; the others at Stage 5 (D18).** RTF 0.70 with window, 0.76 headless |  |
| C4 | True poses | `/model/<name>/pose` (PosePublisher) → `tf2_msgs/TFMessage` | Pipe and robot poses in ROS 2 with timestamps | **Pass** with PosePublisher | `dynamic_pose/info` loses names and stamps in the bridge; use PosePublisher per model (D4) |
| C5 | True masks | `/robot1/seg/labels_map` | Stripe (10) and rim (20) have their own values | **Pass.** Labels 1, 10, 20, 30 all present |  |
| C6 | Camera intrinsics | `camera_info` → `image_geometry.PinholeCameraModel`; project the rim centre | fx matches the FOV; point lands on the rim | **Pass.** fx=1108.8 as expected; point on the rim |  |
| C7 | Lighting control | `/world/probe/light_config` on `sun` while running | Mean image V drops ≥ 10 | **Pass.** Mean V 188.6 → 139.1 → 188.6 |  |
| C8 | Attach/detach | `DetachableJoint` on robot1; attach, drive 20 cm, detach, drive 20 cm | Pipe follows when attached, stays when detached | **Pass.** Attached 21.1/21.1 cm; detached 20.3/0.0 cm | Publish `detach` first: the joint starts attached |
| C9 | Sideways motion | `VelocityControl`, `linear.y = 0.1` | ≥ 25 cm sideways, < 2 cm forward drift, < 1° yaw | **Pass.** 30.5 cm sideways, 0.0 cm drift, 0.00° |  |
| C10 | Reset | `/world/probe/set_pose` for both robots and the pipe | Back within 2 cm and 2° | **Pass.** 0.0 cm, 0.0° off |  |

## 3. Observations for later stages

Write here anything a later stage needs to know, for example:
- how clean the colors look (does the baseline risk never failing? see rule R7),
- the measured real-time factor, which decides whether Stage 11 uses a lowered real-time factor for every run (rule R5),
- which laptop runs the trials,
- anything about the segmentation label encoding (`labels_map` channels).

Findings from Member 1's laptop, 2026-12-19:

- **Image subscriptions must be reliable (D5).** With best-effort QoS, 32–48% of the 1280×720 frames were lost between the bridge and the subscriber, although Gazebo rendered a steady 15 Hz. With reliable QoS, all four streams arrived with 0% loss.
- **Real-time factor:** 0.70 sustained with the window, 0.76 headless, measured with four 1280×720 cameras. The gz stats value is a noisy snapshot (0.06 to 1.07 in the same run), so don't use it alone. Stage 1 uses 0.5 (D19).
- **Memory:** WSL sees 7 GB of the laptop's 16 GB.
- **Colors are very clean** (S=255, exact hues), so the baseline may never fail in nominal conditions; rule R7's degraded conditions matter. The red rim is fairly dark (V=119 against the paper's threshold of 80), so it has less margin than the blue stripe (V=211).
- **Segmentation labels:** one `Label` plugin per visual works. `labels_map` has three equal channels, so channel 0 is the label.
- **DetachableJoint starts attached,** so every trial reset must publish `detach` first.
- **The Gazebo window is unreliable under WSLg:** 2 of 6 starts of the probe world aborted with "Failed to create OpenGL context". Run the server as its own process (D6), and prefer headless for official trials.

## 4. Per-laptop results

<!-- run_all_checks.py appends one section per run below this line -->

## Laptop: Member 1 (Mohamed) (Mohamed), 2026-12-19 10:50

| Item | Value |
|------|-------|
| CPU | 12th Gen Intel(R) Core(TM) i5-12450HX (12 threads visible to WSL) |
| RAM | 16 GB in Windows, 7 GB visible to WSL |
| GPU (Windows) | Intel(R) UHD Graphics, NVIDIA GeForce RTX 3050 6GB Laptop GPU |
| OpenGL renderer (WSL) | D3D12 (NVIDIA GeForce RTX 3050 6GB Laptop GPU) |
| WSL distro | CSE429-Ubuntu, kernel 6.18.58.1-microsoft-standard-WSL2 |
| ROS | jazzy; Gazebo: 8.15.0 |

| # | Capability | Result | Measured | Notes |
|---|------------|--------|----------|-------|
| C1 | Colors | PASS | blue H=120.0 S=255 V=211 (808 px); red H=0.0 S=255 V=119 (15156 px) | pixels from segmentation mask; paper's S,V>=80 met |
| C2 | Camera rate | PASS | 15.00 Hz sim time, 12.88 Hz wall clock, 0.0% frames dropped | R5: sim-time rate is what counts; wall rate = sim rate x real-time factor |
| C3 | Two cameras at once | PASS | sustained RTF 0.70 over 20 s; frames: robot1/rgb=210, robot2/rgb=210, robot1/seg=209, robot2/seg=210 | 2 RGB + 2 segmentation cameras at 1280x720, 15 Hz, all bridged; gz stats snapshots 0.06, 1.07, 1.04, 0.78, 0.09 |
| C4 | True poses | PASS | pipe (-0.000, -0.000, 0.240) yaw 0.0 deg t=34.34s; robot1 (0.000, -1.400, 0.075) yaw 90.0 deg t=34.46s; robot2 (0.000, 1.400, 0.075) yaw -90.0 deg t=34.62s | PosePublisher system per model, /model/<name>/pose bridged to tf2_msgs/TFMessage, sim-time stamps |
| C5 | True masks | PASS | label pixel counts {0: 779462, 1: 8606, 10: 1852, 20: 16388, 30: 115292}; stripe=1852 px, rim=16388 px | channels equal |
| C6 | Camera intrinsics | PASS | fx=1108.8 (expected 1108.8 from HFOV), cx=640.0, cy=360.0; rim centre projects to (640, 504), on the rim label mask (+5 px) | image_geometry.PinholeCameraModel; see c6_projection.png |
| C7 | Lighting control | PASS | mean V 188.6 -> 139.1 (dimmed) -> 188.6 (restored); service ok=True | the scene's ambient light stays on, so the image never goes fully dark |
| C8 | Attach/detach | PASS | attached: robot moved 21.1 cm, pipe 21.1 cm; detached: robot moved 20.3 cm, pipe 0.0 cm | pipe rests on the support box, so 'drops' shows as 'stays behind'. Only robot1 has the joint (two joints on one pipe = closed chain, README risk table) |
| C9 | Sideways motion | PASS | sideways 30.5 cm, forward drift 0.0 cm, yaw change 0.00 deg | VelocityControl, linear.y = 0.1 m/s in the robot frame |
| C10 | Reset | PASS | robot1: 0.0 cm, 0.0 deg off; robot2: 0.0 cm, 0.0 deg off; pipe: 0.0 cm, 0.0 deg off; service ok={'robot1': True, 'robot2': True, 'pipe': True} | /world/probe/set_pose (UserCommands system) |

**This laptop: GO.** all ten capabilities pass on this laptop.

Raw output: `cv_ws/src/coop_sim/probe/out/Mohamed_20261219_104923`
