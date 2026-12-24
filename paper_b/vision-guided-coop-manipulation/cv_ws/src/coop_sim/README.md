# coop_sim: the simulation environment (Stage 1)

```bash
cd cv_ws && colcon build --symlink-install && source install/setup.bash
ros2 launch coop_sim sim.launch.py              # with window; gui:=false for server only
ros2 run coop_task reset_trial                  # always once after starting: it detaches the pipe
ros2 run coop_task env_check --out /tmp/check   # Stage 1 acceptance checks, about 7 minutes
```

| File | Content |
|------|---------|
| `config/env_params.yaml` | Every number of the environment. Edit only this, then run `scripts/make_models.py` and rebuild |
| `scripts/make_models.py` | Writes `worlds/coop.sdf` and `models/cylinder/` (generated, do not edit) |
| `urdf/robot.urdf.xacro` | Both robots (`ns:=r1` / `r2`) |
| `config/bridge.yaml`, `launch/sim.launch.py` | ROS bridge and launch |
| `probe/` | Stage 0 test world, separate from this |

World frame: pipe axis along x, robots start at y < 0 facing +y. `r1` handles the left end (x = -0.6 m), `r2` the right.

| Topic (per robot) | Use |
|-------|-----|
| `/<ns>/camera/image`, `/<ns>/camera/camera_info` | what the vision sees (noise and degraded conditions added by `image_degrader`, reliable QoS) |
| `/<ns>/seg/labels_map` | ground truth only: 1 left blue, 2 right blue, 3 left red, 4 right red, 5 body, 6 box |
| `/<ns>/cmd_vel`, `/<ns>/odom`, `/<ns>/joint_states` | base and joints |
| `/<ns>/arm/{shoulder,elbow,wrist}/cmd`, `/<ns>/gripper/{left,right}/cmd` | joint targets; use `coop_task.sim_control` |
| `/r1/attach`, `/r1/detach`, `/r1/attach_state` | pipe attachment (robot 1 only) |

True poses: `/model/{cylinder,r1,r2}/pose`.
