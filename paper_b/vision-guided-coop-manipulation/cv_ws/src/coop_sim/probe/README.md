# Stage 0 probe world and suitability checks

Throwaway test world for Stage 0 (tasks 0.4 and 0.5). It is **not** the final world; Stage 1 builds that in `coop_sim/worlds/`.

## What is in the world

| Thing | Details |
|-------|---------|
| `robot1`, `robot2` | Box robots (0.32 × 0.24 × 0.15 m), `VelocityControl` (sideways + rotation), facing the two pipe ends from 1.4 m |
| Cameras (per robot) | RGB `/<robot>/camera/image` and segmentation `/<robot>/seg/labels_map`, same pose, 1280×720, 15 Hz, HFOV 60° |
| `pipe` | White cylinder, 1.2 m × 0.04 m radius, blue stripe near each end, red disk on each end, on a box |
| Labels | body 1, blue stripe 10, red rim 20, support box 30, background 0 |
| `sun` | Named directional light, changeable through `/world/probe/light_config` |
| Detachable joint | `robot1` only (topics `/robot1/attach`, `/robot1/detach`) |
| Reset | `/world/probe/set_pose` (UserCommands system) |

Files: `make_probe_world.py` writes `probe.sdf` and `probe_params.yaml` (edit the script, not the SDF). `probe_bridge.yaml` lists every bridged topic. `checks/` holds the C1–C10 scripts.

## Run

Terminal 1:

```bash
wsl -d CSE429-Ubuntu
cd <repo>/cv_ws/src/coop_sim/probe
ros2 launch ./probe.launch.py                         # Gazebo window + bridge
# ros2 launch ./probe.launch.py gui:=false            # server only, a bit faster
# ros2 launch ./probe.launch.py render_engine:=ogre   # if the window is black
```

Terminal 2 (wait until the Gazebo window shows the robots):

```bash
wsl -d CSE429-Ubuntu
cd <repo>/cv_ws/src/coop_sim/probe/checks
python3 run_all_checks.py --member "Member 1 (Mohamed)"
```

It takes about two minutes, prints PASS/FAIL per check, saves frames to `probe/out/<host>_<time>/`, and appends a section to `docs/suitability_report.md`.

- C8–C10 move the robots and the pipe. To repeat C1–C7, restart the world.
- `--only C1 C5` runs a subset; `--no-append` doesn't touch the report.

## Who runs what

- **Member 1:** all ten checks on their laptop.
- **Members 2 and 3:** at the Stage 5 handover, not before (D18): at least C1–C3 on their own laptops (`--only C1 C2 C3`). C3 decides whether a laptop can run trials (real-time factor ≥ 0.5).

## Look at the pictures, not only the numbers

After a run, open the saved frames (`explorer.exe .` from the output folder opens it in Windows):

- `c1_rgb.png`: the stripe should look blue and the disk red, with no strange tint.
- `c5_colored_map.png`: stripe and rim should be separate colors.
- `c6_projection.png`: the green cross should sit on the red disk.
- `c7_before.png` / `c7_dimmed.png`: the dimmed one should be visibly darker.

## When a check fails

| Check | First things to try |
|-------|---------------------|
| Any: "no image" | `gz topic -l \| grep camera` shows the Gazebo topic? `ros2 topic list` shows the ROS one? If only Gazebo has it, the bridge isn't running. |
| C1 | Read the H values in the output. If blue is ~120 but red is ~5, it's a pass. If both are off, check `c1_rgb.png` for lighting/tint. |
| Gazebo window doesn't open | Under WSLg it sometimes aborts with "Failed to create OpenGL context". The server keeps running, so the checks still work. To get the window back: `gz sim -g` in another terminal. |
| C2 drops frames | Subscribe with *reliable* QoS. Best-effort loses 30-50% of 1280×720 frames (decision D5). |
| C2, C3 | `cv_env_check` says `llvmpipe`? Update the GPU driver, `wsl --shutdown`. Try `gui:=false`. Close other programs. |
| C4 | `ros2 topic echo /model/pipe/pose --once`. Missing? Look for PosePublisher errors in terminal 1. (`/world/probe/dynamic_pose/info` is not used: the bridge drops its names and stamps, decision D4.) |
| C5 | `gz topic -l \| grep seg`. If `labels_map` is missing, the segmentation sensor didn't load: look for errors in terminal 1. Not a blocker. |
| C7 | `gz service -l \| grep light_config`. Missing means the UserCommands system didn't load. |
| C8 | `gz topic -l \| grep robot1`. Look for `attach`/`detach`; if missing, the DetachableJoint plugin failed to load (terminal 1). |

Write every workaround into `docs/suitability_report.md` and, if it changes the setup, a line in `docs/decisions.md`.

## Manual commands (to understand what the script does)

```bash
gz topic -l                                                 # all Gazebo topics
ros2 topic hz /robot1/camera/image                          # C2 (wall clock)
ros2 run rqt_image_view rqt_image_view                      # look at the images
gz service -s /world/probe/light_config --reqtype gz.msgs.Light --reptype gz.msgs.Boolean \
  --timeout 3000 --req 'name: "sun", type: DIRECTIONAL, diffuse: {r: 0.2, g: 0.2, b: 0.2, a: 1}, intensity: 0.2, direction: {x: -0.5, y: 0.1, z: -0.9}'
ros2 topic pub --once /robot1/detach std_msgs/msg/Empty {}  # C8
ros2 topic pub -r 20 /model/robot2/cmd_vel geometry_msgs/msg/Twist '{linear: {y: 0.1}}'   # C9, Ctrl+C to stop
gz service -s /world/probe/set_pose --reqtype gz.msgs.Pose --reptype gz.msgs.Boolean \
  --timeout 3000 --req 'name: "pipe", position: {x: 0, y: 0, z: 0.24}'                    # C10
```

## Tests without Gazebo

```bash
cd checks && python3 -m pytest -q test_vision.py
```
