# Stage 1. Simulation Environment

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 1 | Member 3 (camera model), Member 2 (labels for ground truth) | Stage 0 passed | Stage 2 |

## Objective

Build the world, the cylinder and two robots that match the paper's setup closely enough that the paper's vision pipeline makes sense in it.

## Why this stage matters

The vision only sees what this stage renders. The camera's resolution, field of view, mount height and noise decide what the baseline sees, so they must be chosen once, carefully, and then never changed.

## Requirements

- Stage 0 report (which capabilities work, which need workarounds)
- The paper: Section 3.1 (hardware), 3.3 (phases), Figures 3 and 4 (layout and camera view), Table 2 (start distances)
- Tools: Gazebo Harmonic, xacro, ros_gz_bridge, robot_state_publisher

## Instructions

### 1.1 World (`coop_sim/worlds/coop.sdf`)

1. Flat floor with a matte light-grey material (the paper used a tile floor).
2. One named directional light (`sun`) plus soft ambient light. This is the **nominal** lighting.
3. A box under the cylinder, so the cylinder sits at the gripping height.
4. Physics: fixed step size (for example 1 ms) and a fixed `real_time_factor`. Choose the factor from the slowest laptop's C3 result in Stage 0 (for example 0.5 if needed). All official runs use it.

### 1.2 Cylinder model (`coop_sim/models/cylinder/`)

1. White hollow cylinder, 1.2 m long. Measure the diameter from the paper's images or pick a value that fits the gripper, then record it in `docs/decisions.md`.
2. A **blue band** near each end (the Phase 1 cue) as separate visual links.
3. A **red rim** at each end (the Phase 2 cue). A ring looks like the paper's hollow tube and makes ellipse fitting (Stage 7) meaningful. SDF has no ring shape, so generate a ring mesh (OBJ) with a short Python script, or approximate it with a thin red disk with a smaller white disk in front.
4. Give each cue a `Label` plugin with its own value, for example 1 = left blue, 2 = right blue, 3 = left red, 4 = right red. Check in Stage 0 whether labels can be set per visual or need separate links or models.
5. Realistic mass and friction. It must not roll off the box when untouched.

### 1.3 Robot model (`coop_sim/urdf/robot.urdf.xacro`)

One xacro, spawned twice with the prefixes `r1` and `r2` (separate namespaces and topics).

1. **Base:** a box about the size of the RoboMaster EP. Move it with Gazebo's `VelocityControl` system (it applies `linear.x`, `linear.y` and `angular.z` directly). This gives the Mecanum's sideways motion without modelling wheels, which are part of the fixed environment, not the project.
2. **Arm:** two revolute joints (shoulder and elbow) and a two-finger gripper, driven by `JointPositionController` systems (simpler) or by `gz_ros2_control` (more realistic). Pick one, record it.
3. **RGB camera:** 1280×720, 15 Hz, Gaussian noise with a fixed small standard deviation (for example 0.007). Set the horizontal field of view to the RoboMaster EP camera's value from DJI's specifications, and the mount height and tilt to match the view in the paper's Figure 4.
4. **Segmentation camera:** same pose, resolution, field of view and rate as the RGB camera. Used only for ground truth, never by the vision pipelines.
5. **Odometry:** publish the base pose (the `OdometryPublisher` system) for trajectories like the paper's Figure 6.

### 1.4 Bridge and launch (`coop_sim/config/bridge.yaml`, `coop_sim/launch/sim.launch.py`)

Bridge, for each robot: `cmd_vel`, `odom`, the RGB image, the segmentation image, `camera_info`, the arm and gripper commands, the attach and detach topics. Bridge once: `/clock` and the true poses. Use `use_sim_time:=true` for every node.

The launch file starts Gazebo with the world, spawns both robots and the cylinder, starts the bridge and both `robot_state_publisher` nodes.

### 1.5 Grasp (attach-on-close)

The paper confirms a grip when the gripper-close command completes, not by sensing contact. Simulate that the same way:
1. Close the gripper fingers to 60%.
2. When **both** robots have closed, attach the cylinder with a `DetachableJoint`.

**Important constraint:** DetachableJoint needs a tree, so the cylinder can be attached to only **one** gripper. Attaching it to both forms a closed loop, which is not supported. So:
- attach the cylinder to Robot 1's gripper link,
- Robot 2 closes its fingers around its end and moves with exactly the same commands during lift, transport and placement,
- detach at Phase 5B (gripper open to 50%).

Record this choice in `docs/decisions.md`. It affects only the fixed manipulation part, not the vision.

### 1.6 Trial reset

Write a `reset_trial(start_pose)` function (service or Python helper) that:
1. pauses the simulation,
2. detaches the cylinder if attached,
3. puts both robots and the cylinder at the given poses with `/world/<name>/set_pose`,
4. opens the grippers and moves the arms to the start pose,
5. resumes, and waits 1 s of sim time for everything to settle.

Test it 20 times in a row. The cylinder must end up at the same pose every time (within 1 mm).

## Outputs

- `coop_sim` package: world, cylinder model, robot xacro, bridge config, launch file
- the reset function
- camera parameters written in `docs/decisions.md`

## Milestone

**Two robots spawn, move sideways and rotate on command, move their arms, close and open their grippers; each publishes its own RGB, segmentation and camera_info; trials reset repeatably.**

## Done when

- [ ] `ros2 launch coop_sim sim.launch.py` starts everything with no errors
- [ ] `/r1/...` and `/r2/...` topics are separate, and commanding one robot never moves the other
- [ ] Both RGB images look like the paper's Figure 4: blue band visible from the start pose, red rim visible during the approach
- [ ] Segmentation images show each cue with its label
- [ ] The attach-on-close sequence lifts the cylinder without it falling or jittering
- [ ] 20 resets in a row give the same poses

## Common problems

| Problem | Fix |
|---------|-----|
| The robot slides or drifts when commanded zero | VelocityControl holds the commanded velocity; send an explicit zero twist at the end of each motion |
| The cylinder jumps when attached | Close the fingers first, then attach; make sure the gripper's collision shape doesn't overlap the cylinder at the moment of attaching |
| Colors look washed out | Use diffuse colors with lower specular values; avoid pure white ambient light |
| The segmentation image is all black | Labels missing, or label on the wrong element; check with the Stage 0 probe world |
