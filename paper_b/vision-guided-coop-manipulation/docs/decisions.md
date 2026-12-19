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
