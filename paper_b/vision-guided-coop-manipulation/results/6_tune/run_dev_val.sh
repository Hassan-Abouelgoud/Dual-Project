#!/bin/bash
# Stage 6 offline scores on dev_val (D62): the techniques that survived tuning, 6 conditions.
set -e
C="nominal dim_1 dim_2 noise_2 noise_3 blur_3"
for n in hsv gamma lab ycrcb backproj gaussian median downscale; do
  [ -s results/6_${n}_offline/metrics.csv ] && { echo "skip $n"; continue; }
  echo "== $n $(date +%T)"
  ros2 run coop_eval evaluate --pipeline configs/pipelines/s6_$n.yaml --split dev_val --conditions $C \
      --workers 7 --out results/6_${n}_offline > /dev/null
done
echo DONE $(date +%T)
