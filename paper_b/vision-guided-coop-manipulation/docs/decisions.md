# Decisions log

Every choice that affects results (thresholds, speeds, number of trials, environment changes, TA answers) gets one line here: date, stage, decision, reason, who. Newest at the bottom. Never edit an old line; add a new line that replaces it and say which one.

| # | Date | Stage | Decision | Reason | By |
|---|------|-------|----------|--------|----|
| D1 | 2026-12-16 | 0 | Repository layout follows the project README, section 7. The Stage 0 probe world and check scripts live in `cv_ws/src/coop_sim/probe/` and are run from the source tree, not installed. | The probe is a throwaway test world (Stage 0, task 0.4), so it is kept apart from the final world in `coop_sim/worlds/`. | Member 1 |
| D2 | 2026-12-16 | 0 | Probe camera: 1280×720, 15 Hz, horizontal FOV 1.047 rad (60°), RGB and segmentation cameras at the same pose. | Paper's resolution (1280×720) and rule R5 (15 Hz). The FOV is a placeholder; the RoboMaster's real FOV is fixed in Stage 1 and the 13,000 px² threshold is recalibrated in Stage 4. | Member 1 |
| D3 | 2026-12-16 | 0 | Probe labels: white body 1, blue stripes 10, red rim 20, support box 30, background 0. | One label value per visual cue so C5 can tell the stripe and the rim apart. | Member 1 |
| D4 | 2026-12-19 | 0 | True poses come from a `PosePublisher` system on each moving model (50 Hz), bridged from `/model/<name>/pose`. `/world/<name>/dynamic_pose/info` is not used. | The bridge drops the model names and time stamps of `dynamic_pose/info` (empty `child_frame_id`, stamp 0), so C4 failed with it. | Member 1 (with Claude) |
| D5 | 2026-12-19 | 0 | Every image subscriber uses reliable QoS. | Best-effort lost 32–48% of the 1280×720 frames; reliable lost 0% (Member 1's laptop, four streams). Lost frames would lower every pipeline's effective camera rate (R5). | Member 1 (with Claude) |
| D6 | 2026-12-19 | 0 | The Gazebo server runs as its own process with `--headless-rendering`; the window is a separate, optional process. | Under WSLg the window sometimes aborts when creating its OpenGL context, which used to stop the simulation too. | Member 1 (with Claude) |
| D7 | 2026-12-19 | 0 | C3's real-time factor is sim time over wall time from the image stamps, over 20 s with all four streams received. | The gz stats value is a noisy snapshot (0.06 to 1.07 within one run). | Member 1 (with Claude) |
| D8 | 2026-12-19 | 1 | **Working ahead:** Stage 1 starts before Stage 0's milestone (Members 2 and 3's laptops, TA approval). `real_time_factor: 0.5` is a PLACEHOLDER until all three laptops ran C3. | User's decision. 0.5 is the plan's example and Stage 0's pass limit; Member 1's laptop sustains 0.70 to 0.76. | Member 1 (with Claude) |
| D9 | 2026-12-19 | 1 | Camera: HFOV 120° (2.0944 rad), 1280×720, 15 Hz, 0.185 m above the floor, 0.16 m in front of the body centre, no tilt, fixed to the base. Replaces D2's placeholder 60°. | DJI lists FOV 120° without naming the axis; horizontal fits the paper: Fig. 4a→4b (58 px for 6.15 cm) gives a 0.39 m pipe distance and predicts a 0.83 m Phase 1 slide (Fig. 6: 0.6 to 0.85 m). The blue band renders at (491.6, 302.4); the paper has (490, 303). Height and tilt are fitted to cy, not published. At the start of Phase 2 the rim is at cx 1227; the paper's example frame has 1110. | Member 1 (with Claude) |
| D10 | 2026-12-19 | 1 | Cylinder: 1.2 m, outer diameter 50 mm, inner 38 mm, 0.4 kg; blue bands 120 mm, red ring rims 12 mm. Labels: 1 left blue, 2 right blue, 3 left red, 4 right red, 5 body, 6 box (replaces D3 for the real world). Box 0.40 × 0.25 × 0.22 m, pipe axis at 0.245 m. | Band length and diameter measured from Fig. 4 with D9's camera (126 mm, about 45 mm) and from Fig. 3 (about 57 mm). Mass, rim length, inner diameter and box size are estimates. | Member 1 (with Claude) |
| D11 | 2026-12-19 | 1 | Camera noise (std 0.007) is added by the ROS node `camera_noise`, seeded by (seed, robot, frame stamp), not by Gazebo. Gazebo publishes `/<ns>/camera/image_raw`; vision uses `/<ns>/camera/image`. | Gazebo's noise was wrong here (asked 1.79 grey levels, got 0.01; asked 25.5, got 4.9) and cannot be seeded per trial, which R6 needs. Measured now: 1.80. Stage 2's image degrader should include this node. | Member 1 (with Claude) |
| D12 | 2026-12-19 | 1 | The cylinder is attached to robot 1's gripper only; robot 2 closes on its end and moves with the same commands. | DetachableJoint cannot form a closed chain (plan, Stage 1, 1.5). | Member 1 (with Claude) |
| D13 | 2026-12-19 | 1 | Gripper: 120 mm fully open, short fingers (50 mm). Grip = 60 % closed (48 mm, stops earlier on contact). **Release = fully open, not the paper's 50 %.** | The robots arrive 30 to 42° off the pipe axis (Fig. 6). At that angle a 50 % opening (60 mm) kept the pipe wedged between the fingers. The paper does not say what its percentages measure. | Member 1 (with Claude) |
| D14 | 2026-12-19 | 1 | Base moved by `VelocityControl`; arm and fingers by `JointPositionController` in velocity mode; a third wrist joint only keeps the gripper level. | Simpler than gz_ros2_control and no droop under load. The real arm keeps its gripper level with a parallel linkage. | Member 1 (with Claude) |
| D15 | 2026-12-19 | 1 | Lighting: `sun` from behind the robots, soft ambient light (0.35), plus two weak shadowless lights `fill_left` and `fill_right`, one facing each rim. | The rims face sideways, so a single sun would light one end more than the other, or neither. Stage 2's dim and tint conditions must change all three lights. | Member 1 (with Claude) |
| D16 | 2026-12-19 | 1 | Nominal start pose: robots at x = ∓0.38 m, y = −0.55 m, facing the pipe side-on, both on the same side. | Reproduces Fig. 4a. Stage 2 defines the development and test poses. | Member 1 (with Claude) |
| D17 | 2026-12-19 | 1 | `reset_trial` detaches after pausing, not before: it first attaches the cylinder to the standing robot 1. | `set_pose` keeps a model's velocity, so a moving cylinder rolled away again after the reset (up to 426 mm off). Now 20 resets agree within 0.1 mm. | Member 1 (with Claude) |
| D18 | 2026-12-19 | 0–5 | Everything before Stage 5 is built and run on Member 1's laptop only. Members 2 and 3 get the finished repository at Stage 5 and run nothing before that. Their Stage 0 checks (`cv_env_check`, `gz sim shapes.sdf`, C1 to C3, 0.3 exercise) move to that handover, together with `env_check`. Replaces the part of D8 that waits for their laptops. | User's decision. | Member 1 |
| D19 | 2026-12-19 | 1 | `real_time_factor: 0.5` is final, no longer a placeholder (replaces that part of D8). A laptop that cannot hold 0.5 at the Stage 5 handover does analysis and runs no trials; the factor is not changed for it. | Follows from D18. Member 1's laptop sustains 0.70 to 0.76 in the probe world and holds 0.49 to 0.50 in the Stage 1 world. Lowering the factor after `env-v1.0` would be an environment change (R8); the analysis role is Stage 0's own fallback. | Member 1 (with Claude) |

## TA answers (Stage 0, task 0.7)

Fill in after the meeting. One line per open decision from README section 10.

| # | Question | TA answer | Date |
|---|----------|-----------|------|
| T1 | Approve the new focus (vision improvement, baseline vs. oracle) | | |
| T2 | ROS 2 Jazzy + Gazebo Harmonic as the simulator | | |
| T3 | Include Stage 9 (learned detector) | | |
| T4 | Barrier ablation (run without synchronization) | | |
| T5 | Success criterion: reproduce the "grip latency grows with asymmetry" trend | | |
| T6 | Number of trials (proposed: 20 seeds fixed position, 5 seeds per T6–T11, per pipeline) | | |
| T7 | Deadline and deliverables (report, demo, presentation, code) | | |
