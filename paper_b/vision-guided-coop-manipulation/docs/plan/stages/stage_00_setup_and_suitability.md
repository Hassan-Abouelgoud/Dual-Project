# Stage 0. Setup, Simulator Suitability and TA Sign-off

| Owner | Support | Needs | Unlocks |
|-------|---------|-------|---------|
| Member 1 (lead) | Everyone installs on their own laptop | Nothing | Stage 1 |

## Objective

Give every member the same working toolchain, prove that ROS 2 + Gazebo can support a color-based vision project with ground truth, and get the TA's approval of the new focus before building anything.

## Why this stage matters

Everything later assumes four things that may not hold in simulation: colors render as expected, two 1280×720 cameras run fast enough, the simulator can give the true object position and mask, and the lighting can be changed. If one of them fails, it's cheaper to find out now than in Stage 5.

## Requirements

- Windows 11, 16 GB RAM recommended (8 GB minimum), about 30 GB free on C:, virtualization enabled in BIOS
- Internet connection (several GB of downloads)
- `setup/setup_windows.bat` and `setup/setup_wsl.sh` in the same folder

## Instructions

### 0.1 Install (every member)

1. Update the GPU driver from the vendor's site (NVIDIA, AMD or Intel). WSL2 uses it for Gazebo's 3D rendering.
2. Double-click `setup_windows.bat` and accept the administrator prompt.
3. **First run:** it installs WSL2 (if needed) and a **separate** Ubuntu 24.04 instance named `CSE429-Ubuntu`, then stops. Any other WSL instance you already have (for example `Ubuntu-24.04` from another course) is not touched.
   - Restart if Windows asks.
   - Create a username (lowercase) and password when asked. If you weren't asked, run `wsl -d CSE429-Ubuntu` in a terminal. Then type `exit`.
4. **Second run:** it installs ROS 2 Jazzy, Gazebo Harmonic and the CV stack (20 to 60 minutes). Answer **N** to PyTorch unless the TA has approved Stage 9 (you can add it later with `setup_windows.bat --with-torch`).
5. If anything fails, read the last lines, fix the cause (internet, disk) and run the `.bat` again. The full log is at `/var/log/cv_project_setup.log` inside Ubuntu.

### 0.2 Verify the install (every member)

Open a terminal, run `wsl -d CSE429-Ubuntu`, then run:

```bash
cv_env_check                      # every line must say OK
gz sim shapes.sdf                 # a Gazebo window with shapes opens; close it
ros2 run demo_nodes_cpp talker    # in a second Ubuntu window: ros2 run demo_nodes_py listener
```

`cv_env_check` also prints the **OpenGL renderer**. If it says `llvmpipe`, Gazebo is using the CPU for rendering and will be slow. Update the GPU driver on Windows, run `wsl --shutdown` in a Windows terminal, and check again. If the Gazebo window doesn't open, try `gz sim shapes.sdf --render-engine ogre`.

Write down for each laptop: CPU, RAM, GPU, OpenGL renderer. You need it for the suitability report.

### 0.3 ROS 2 and Gazebo basics (every member, about one sitting)

Do these on your own laptop so that everyone can debug later stages:
1. Create a Python package in `~/cv_ws/src`, write a publisher and a subscriber, build with `colcon build --symlink-install`, run both.
2. Start a Gazebo example that has a camera (`gz sim sensors_demo.sdf`), bridge the camera to ROS 2, and view it:
   ```bash
   gz topic -l                                  # find the camera image topic
   ros2 run ros_gz_bridge parameter_bridge <gz_topic>@sensor_msgs/msg/Image[gz.msgs.Image
   ros2 run rqt_image_view rqt_image_view
   ```
3. Write a node that subscribes to the image, converts it with `cv_bridge` to an OpenCV BGR image, and prints the mean HSV value of the image center.
4. Record 10 s of the topic with `ros2 bag record` and play it back.

### 0.4 Probe world (Member 1)

Build a small test world, not the final one, containing:
- one simple box-shaped robot that can move sideways and rotate, with an RGB camera at 1280×720 and 15 Hz,
- a segmentation camera at the same pose and resolution as the RGB camera,
- a white cylinder with a blue band and a red end ring, each carrying a `Label` plugin,
- the sun light, named, so it can be changed.

### 0.5 Check every capability

Fill in this table in `docs/suitability_report.md`:

| # | Capability | How to test | Pass if |
|---|------------|-------------|---------|
| C1 | Colors | Read the HSV of the blue band and red ring in OpenCV | Blue hue roughly 100–125, red near 0–10 or 170–179 (OpenCV units) |
| C2 | Camera rate | `ros2 topic hz` on the image topic | About 15 Hz |
| C3 | Two cameras at once | Duplicate the robot; run both cameras | Real-time factor (shown in Gazebo) ≥ 0.5 on every laptop |
| C4 | True poses | Bridge `/world/<name>/dynamic_pose/info` or use the PosePublisher system | Cylinder and robot poses readable in ROS 2 with timestamps |
| C5 | True masks | Bridge the segmentation camera | Stripe and ring appear with their own label values |
| C6 | Camera intrinsics | Bridge `camera_info` | `image_geometry.PinholeCameraModel` loads it; a projected 3D point lands on the object |
| C7 | Lighting control | Change the sun intensity or color through the `/world/<name>/light_config` service | The image brightness changes while the simulation runs |
| C8 | Attach/detach | Add a `DetachableJoint` and publish on its attach and detach topics | The object follows the robot when attached and drops when detached |
| C9 | Sideways motion | `VelocityControl` system with `linear.y` | The robot moves sideways without turning |
| C10 | Reset | `/world/<name>/set_pose` service | Robot and cylinder return to a given pose |

### 0.6 Repository

1. Create one Git repository (GitHub or GitLab, private) with the layout from the README, section 7.
2. Add a `.gitignore` for `build/ install/ log/ data/ *.mcap *.db3`.
3. Agree on rules: one branch per stage, merge by pull request, at least one review by another member.
4. Add `docs/decisions.md`. Every choice that affects results (thresholds, speeds, number of trials) gets one line here with the date and reason.

### 0.7 TA meeting

Take the suitability report and the open decisions (README, section 10). Ask for approval of the new focus. After the meeting:
1. Update the proposal file (`proposal_paper_b.md`) to the new focus: vision improvement, baseline and oracle, fixed environment, the experiments of Stage 11.
2. Record every answer in `docs/decisions.md`.

## Outputs

- toolchain installed and verified on all three laptops
- `docs/suitability_report.md` with C1 to C10, laptop specs and a go / no-go decision
- Git repository with the agreed layout
- updated proposal and TA decisions in `docs/decisions.md`

## Milestone

**Suitability report accepted and the new focus approved by the TA.**

## Done when

- [ ] `cv_env_check` passes on all three laptops, and `gz sim shapes.sdf` opens on all three
- [ ] Every member completed the 0.3 exercise
- [ ] C1 to C10 are all *pass* or have a written workaround
- [ ] The TA approved the focus, and the proposal file matches it
- [ ] The repository exists and everyone can push to it

**Decision gate:** if C1 (colors), C3 (two cameras) or C4 (true poses) fails with no workaround, stop and discuss another simulator with the TA. C5 (true masks) failing is not a blocker: IoU is then dropped and centroid error uses projected positions.

## Common problems

| Problem | Fix |
|---------|-----|
| You have several WSL instances | Always open this project's one with `wsl -d CSE429-Ubuntu`; `wsl --set-default CSE429-Ubuntu` makes plain `wsl` open it; in VS Code use "WSL: Connect to WSL using Distro..." |
| `wsl --install ... --name` is not recognized | Run `wsl --update` in an administrator terminal, then run the `.bat` again |
| `wsl --install` fails with a virtualization error | Enable Intel VT-x / AMD SVM in BIOS |
| Gazebo window is black or crashes | `--render-engine ogre`; update GPU driver; `wsl --shutdown` |
| Gazebo GUI opens but shows nothing from the server | `GZ_IP=127.0.0.1` must be set (the installer adds it to `.bashrc`; open a new terminal) |
| WSL uses too much memory | Create `C:\Users\<you>\.wslconfig` with `[wsl2]` and `memory=10GB`, then `wsl --shutdown` |
| Real-time factor below 0.5 | Close other programs; this laptop then runs analysis, while the fastest laptop runs the trials |
