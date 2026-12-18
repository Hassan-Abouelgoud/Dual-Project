#!/usr/bin/env bash
# Spawn the bus-photo billboard into the running TurtleBot3 Gazebo world.
#
# Usage (simulation already running with `tb3` and play pressed):
#   source /opt/ros/lyrical/setup.bash
#   ./spawn_billboard.sh [world_name]      # world_name defaults to "default"
#
# The billboard is a static 0.02 x 2.0 x 2.667 m box textured with bus.jpg,
# placed at (0.2, -0.5, 0.16): about 2 m in front of the robot's camera at
# the default spawn pose (-2, -0.5), just behind the x=0 pillars.
# Remove it with:
#   gz service -s /world/default/remove --reqtype gz.msgs.Entity \
#     --reptype gz.msgs.Boolean --timeout 5000 --req 'name: "bus_billboard" type: MODEL'
set -euo pipefail

WORLD="${1:-default}"
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/bus_billboard" && pwd)"
SDF="$(mktemp --suffix=.sdf)"
trap 'rm -f "$SDF"' EXIT

# The photo is not in the repo: copy the sample bus.jpg from the installed
# ultralytics package (AGPL-3.0). Set YOLO_PY to use another python.
YOLO_PY="${YOLO_PY:-$HOME/yolo_env/bin/python}"
SRC="$("$YOLO_PY" -c 'import pathlib, ultralytics; print(pathlib.Path(ultralytics.__file__).parent / "assets" / "bus.jpg")')"
if [ ! -f "$SRC" ]; then
  echo "bus.jpg not found at $SRC (is ultralytics installed in $YOLO_PY?)" >&2
  exit 1
fi
cp "$SRC" "$DIR/bus.jpg"

# Gazebo needs an absolute texture path, so fill it in for this checkout.
sed "s|@BILLBOARD_DIR@|$DIR|" "$DIR/model.sdf" > "$SDF"

# create/blocking returns only after the entity exists, so the temp SDF
# is still there when Gazebo reads it.
gz service -s "/world/$WORLD/create/blocking" \
  --reqtype gz.msgs.EntityFactory --reptype gz.msgs.Boolean --timeout 10000 \
  --req "sdf_filename: \"$SDF\" name: \"bus_billboard\" pose: {position: {x: 0.2, y: -0.5, z: 0.16}}"
