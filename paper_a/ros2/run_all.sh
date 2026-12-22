#!/usr/bin/env bash
# One-shot test and measurement for the paper_a_detector package.
# Needs: tb3 running in another terminal, with play pressed in Gazebo.
# Does not use sudo. Writes everything to ~/ros2_ws/run_report.txt

WS="$HOME/ros2_ws"
VENV="$HOME/yolo_env"
REPORT="$WS/run_report.txt"
cd "$WS" || { echo "~/ros2_ws not found"; exit 1; }
export PYTHONUNBUFFERED=1   # make ros2 CLI output survive being piped and timed out
: > "$REPORT"

log()  { echo -e "$*" | tee -a "$REPORT"; }
stage(){ log "\n=============== $* ==============="; }
run()  { "$@" 2>&1 | tee -a "$REPORT"; return "${PIPESTATUS[0]}"; }
src()  { set +u; source "$1"; set -u 2>/dev/null; set +u; }

# ---------- Stage 0: simulation check ----------
stage "0. Simulation check"
src /opt/ros/lyrical/setup.bash
log "python: $(python3 --version)"
log "gpu: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'no NVIDIA GPU')"
if ! ros2 topic list 2>/dev/null | grep -q '^/camera/image_raw$'; then
  log "STOP: /camera/image_raw not found. Start the simulation with 'tb3' first and press play in Gazebo."
  exit 1
fi
HZ=$(timeout 12 ros2 topic hz /camera/image_raw --window 20 2>&1 | grep 'average rate' | tail -1)
log "camera: ${HZ:-NO FRAMES. Press play in Gazebo and run this script again.}"
[ -z "$HZ" ] && exit 1

# ---------- Stage 1: build ----------
stage "1. Clean and build"
find src -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
rm -rf build/paper_a_detector install/paper_a_detector
run colcon build --packages-select paper_a_detector
if [ ! -f install/paper_a_detector/lib/paper_a_detector/detector_node ]; then
  log "STOP: build failed. Send run_report.txt to the other chat."; exit 1
fi
log "shebang: $(head -1 install/paper_a_detector/lib/paper_a_detector/detector_node)"
src install/setup.bash

# ---------- Stage 2: placeholder ----------
stage "2. Placeholder detector (20 s)"
timeout 20 ros2 run paper_a_detector detector_node --ros-args -p detector:=placeholder -p use_sim_time:=true > /tmp/ph_node.log 2>&1 &
sleep 8
log "$(timeout 10 ros2 topic hz /detections/image --window 30 2>&1 | grep 'average rate' | tail -1)"
wait
log "--- node log (last lines):"; tail -6 /tmp/ph_node.log | tee -a "$REPORT"

# ---------- Stage 3: venv ----------
stage "3. Python environment"
if [ ! -d "$VENV" ]; then
  python3 -m venv --system-site-packages "$VENV" 2>&1 | tee -a "$REPORT"
  if [ ! -d "$VENV" ]; then
    log "STOP: venv could not be created. If the error mentions ensurepip, run: sudo apt install python3-venv  then run this script again."
    exit 1
  fi
fi
source "$VENV/bin/activate"
run pip install --upgrade pip | tail -2
if ! python -c "import torch" 2>/dev/null; then
  run pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu | tail -5
fi
if ! python -c "import ultralytics" 2>/dev/null; then
  run pip install ultralytics | tail -5
fi
src /opt/ros/lyrical/setup.bash
src install/setup.bash
log "--- import checks:"
python -c "import ultralytics, rclpy, cv_bridge; print('imports OK')" 2>&1 | tee -a "$REPORT"
python -c "import numpy, cv2, torch; print('numpy', numpy.__version__, numpy.__file__); print('cv2', cv2.__file__); print('torch', torch.__version__)" 2>&1 | tee -a "$REPORT"
python -c "import numpy as np; from cv_bridge import CvBridge; b=CvBridge(); print('cv_bridge round trip shape', b.imgmsg_to_cv2(b.cv2_to_imgmsg(np.zeros((4,4,3),np.uint8),'bgr8')).shape)" 2>&1 | tee -a "$REPORT"
log "--- loading YOLOv10-N (downloads weights the first time):"
python -c "from ultralytics import YOLO; m=YOLO('$WS/yolov10n.pt'); print('model loaded:', type(m.model).__name__)" 2>&1 | tail -4 | tee -a "$REPORT"

# ---------- Stage 4: YOLOv10 ----------
stage "4. YOLOv10-N detector (45 s)"
timeout 45 ros2 launch paper_a_detector detector.launch.py detector:=yolov10 model:=$WS/yolov10n.pt > /tmp/yolo_node.log 2>&1 &
sleep 20
log "$(timeout 15 ros2 topic hz /detections/image --window 30 2>&1 | grep 'average rate' | tail -1)"
wait
log "--- YOLOv10 timing lines:"; grep -E 'FPS|inference|ERROR|Traceback' /tmp/yolo_node.log | tail -6 | tee -a "$REPORT"

# ---------- Stage 5: baseline ----------
stage "5. Placeholder baseline via launch file (25 s)"
timeout 25 ros2 launch paper_a_detector detector.launch.py detector:=placeholder > /tmp/ph2_node.log 2>&1 &
sleep 10
log "$(timeout 10 ros2 topic hz /detections/image --window 30 2>&1 | grep 'average rate' | tail -1)"
wait
log "--- baseline timing lines:"; grep -E 'FPS|inference|ERROR|Traceback' /tmp/ph2_node.log | tail -4 | tee -a "$REPORT"

stage "DONE"
log "Report saved to $REPORT"
log "Also write down the Gazebo real-time factor (bottom right of the Gazebo window)."
