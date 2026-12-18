# paper_a_detector

ROS 2 (Lyrical) node for CSE 429 Paper A. It subscribes to the TurtleBot3
camera (`/camera/image_raw`), runs a detector and publishes the annotated
image on `/detections/image`.

Detector interface (shared with Person 1):

    detect(frame_bgr) -> list of (x1, y1, x2, y2, label, score)

Two detectors are in `paper_a_detector/detector.py`:

- `PlaceholderDetector`: one fixed box, for testing the pipeline
- `YoloV10Detector`: YOLOv10-N through `ultralytics`, CPU inference

## Parameters

| Parameter      | Default              | Meaning                                    |
|----------------|----------------------|--------------------------------------------|
| `detector`     | `yolov10`            | `yolov10` or `placeholder`                 |
| `model`        | `yolov10n.pt`        | weights file (use an absolute path)        |
| `conf`         | `0.25`               | confidence threshold                       |
| `use_sim_time` | `true` in the launch file | use Gazebo's `/clock` (needed for the end-to-end delay) |
| `image_topic`  | `/camera/image_raw`  | input                                      |
| `output_topic` | `/detections/image`  | output                                     |

Every 2 s the node logs FPS, average inference time, average callback time
and the average end-to-end delay (image stamp to publish, in sim time).

## One-time setup: Python environment (CPU-only, no sudo)

```bash
python3 -m venv --system-site-packages ~/yolo_env
source ~/yolo_env/bin/activate
pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install ultralytics
# download the weights once into the workspace
cd ~/ros2_ws && python -c "from ultralytics import YOLO; YOLO('yolov10n.pt')"
```

`--system-site-packages` lets the venv see `rclpy` and `cv_bridge` from
`/opt/ros/lyrical`. `setup.cfg` sets the node's shebang to
`/usr/bin/env python3`, so the node runs on whichever `python3` comes first
on PATH. That is the venv's python once the venv is activated.

## Build

```bash
source /opt/ros/lyrical/setup.bash
source ~/yolo_env/bin/activate
cd ~/ros2_ws
colcon build --packages-select paper_a_detector
```

## Run (simulation already running with `tb3`, play pressed)

Every new terminal needs these three lines, in this order:

```bash
source /opt/ros/lyrical/setup.bash
source ~/ros2_ws/install/setup.bash
source ~/yolo_env/bin/activate
```

Then:

```bash
# YOLOv10-N
ros2 launch paper_a_detector detector.launch.py model:=$HOME/ros2_ws/yolov10n.pt

# placeholder box
ros2 launch paper_a_detector detector.launch.py detector:=placeholder

# without the launch file
ros2 run paper_a_detector detector_node --ros-args \
  -p use_sim_time:=true -p detector:=yolov10 -p model:=$HOME/ros2_ws/yolov10n.pt -p conf:=0.25
```

## Test

```bash
ros2 topic hz /detections/image --window 30      # output rate
ros2 run rqt_image_view rqt_image_view /detections/image   # view boxes
```

The node logs lines like:

    FPS 9.8 | inference 72.4 ms | callback 80.1 ms | end-to-end 95.3 ms | detections 2

## Using a different model

```bash
ros2 launch paper_a_detector detector.launch.py model:=/path/to/best.pt conf:=0.25
```

- `model` takes an absolute path (or `~/...`) to any weights file, or a bare
  name such as `yolov10s.pt`, which is looked up in the workspace root
  (`~/ros2_ws`). If a bare name is not there, ultralytics tries to download it.
- The weights must load with `ultralytics.YOLO(path)` and return COCO-style
  boxes (`xyxy`, class id, score, with class names in `model.names`).
- Weights (`*.pt`) are never committed; share them outside git.

## Demo

The plain TurtleBot3 world has nothing YOLO recognizes (only pillars and
walls), so a photo billboard (the ultralytics `bus.jpg` sample photo,
showing a bus and people) stands in for real objects. It is in
`paper_a/ros2/sim_assets/`.

The demo photo is the sample image `bus.jpg` from the Ultralytics package
(AGPL-3.0, https://github.com/ultralytics/ultralytics/blob/main/LICENSE) and
is used only as a test image; `spawn_billboard.sh` copies it from the
installed package at run time, so it is not stored in this repo. Screenshots
in `assets/` show detections on it.

```bash
# 1. start the simulation with `tb3` and press play
# 2. spawn the billboard ~2 m in front of the robot's camera
source /opt/ros/lyrical/setup.bash
paper_a/ros2/sim_assets/spawn_billboard.sh
# 3. run the detector (three source lines from "Run" first)
ros2 launch paper_a_detector detector.launch.py
# 4. view and check the output
ros2 run rqt_image_view rqt_image_view /detections/image
ros2 topic echo /detections --once
```

Expected: one `bus` and a few `person` detections, as in
`assets/gazebo_detection_demo.png`. Timings are slow when another heavy job
is running on the CPU (about 1 FPS, around 1 s per inference, was measured
that way).

## .gitignore

    build/
    install/
    log/
    __pycache__/
    *.pyc
    *.pt
    yolo_env/
    venv/
    .venv/
    runs/
