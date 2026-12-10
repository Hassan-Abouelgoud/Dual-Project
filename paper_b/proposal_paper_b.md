# Project Proposal: Vision-Guided Cooperative Grasping and Transport of a Cylindrical Object with Two Mobile Manipulators in Simulation

**Course:** CSE 429, Computer Vision and Pattern Recognition  
**Team (Paper B):** Mohamed Ahmed (120230118), Nouran Wael (120230140), Mariam Mohamed (120230034)

## Problem Statement

**Goal:** Study the vision-guided cooperative manipulation framework of Aljohani, Abdel-Nasser and Mysorewala (JURI), which uses color-based visual servoing and an event-driven synchronization mechanism, and test whether it works in simulation with two mobile manipulators.

- **Input:** The RGB camera stream of each of two simulated mobile manipulators, and a 1.2 m white cylinder with a blue stripe at each end and a red rim.
- **Output:** Velocity commands and arm and gripper commands for each robot, which together carry out alignment, grasp, lift, transport and release of the cylinder, plus a log of phase timings and grip synchronization latency.

## Approach

1. **Review and understand** the paper: the seven sub-phases (blue lateral alignment, red rim approach, synchronized gripping, cooperative lifting, sideways transport, coordinated placement, gripper release), HSV color detection with proportional control, and the barrier-based synchronization between two threads on a single host, with no robot-to-robot messaging.
2. **Build the simulation:** two mobile manipulators with a four-wheel Mecanum chassis, a two-joint arm, a gripper and an onboard RGB camera (1280×720), in a world with the cylinder resting on a box at a fixed gripping height.
3. **Implement the pipeline:** per-robot perception and control (blue lateral alignment, red rim approach, grasp, lift, transport, placement, release) and the three bilateral barriers (grip, lift, placement) with safety timeouts.
4. **Compare** our simulated results with the results reported in the paper.

## Experiments and Results

**Simulation**
- **Simulator:** ROS 2, if it proves suitable for simulating the two mobile manipulators.
- **Scene:** a flat floor, a box supporting the 1.2 m cylinder, and fixed lighting, with the blue end stripes and the red rim as the visual cues.
- **Robots:** two mobile manipulators with the same sensing and actuation as the paper's platform (camera, Mecanum base, two-joint arm, gripper), each controlled by its own software thread on one host computer.
- **Trial protocol:** a fixed-position campaign (repeated trials from the same starting poses) and a generalization campaign (six starting configurations, symmetric and asymmetric in the two robots' approach distances to the cylinder). Lighting and HSV thresholds are varied for the parameter study.
- **Logged data:** phase durations, time to both gripped, grip synchronization latency, task completion time, centering error, chassis trajectories, success or failure.

**Existing code used:** the simulator and its robot and camera interfaces, OpenCV, and Python threading.

**Implemented by us:** the simulated world and robot setup, the HSV perception, the proportional controllers, the phase state machine, the barrier synchronization, and the logging and analysis scripts.

**Experiments**

| # | Experiment | Metrics |
|---|------------|---------|
| 1 | Fixed-position repeatability (5 trials) | Success rate, task time (mean, SD, CV), grip latency |
| 2 | Generalization to six starting configurations | Success rate, task time, grip latency |
| 3 | Approach-distance asymmetry vs. grip latency | Latency, correlation with asymmetry |
| 4 | Parameter study: HSV thresholds, controller gain, red-rim area threshold, lighting | Success rate, centering error |
| 5 | Qualitative analysis of successes and failures | Example figures, trajectories |

**Success** means that:
- both simulated robots complete all seven phases for the cylinder in the repeatability and generalization trials,
- the barriers ensure that lifting never starts before both robots have gripped,
- task times are of the same order as the paper's (about 51 to 87 s across configurations).

**Expected and uncertain outcomes.** We expect the color-based alignment and approach to work in simulation, and the asymmetry-latency trend to appear, since it follows from the barrier design. We are unsure how well the simulated grasp physics match the real gripper, whether the cylinder slips or rolls during lifting and transport, and how closely simulated colors and lighting match the thresholds tuned on the real robots. Grasp confirmation in the paper means the gripper-close command completed, not physical contact, so we expect to need extra checks in simulation.
