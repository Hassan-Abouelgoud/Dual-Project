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
