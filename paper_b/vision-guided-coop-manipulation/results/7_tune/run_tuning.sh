#!/bin/bash
# Stage 7 tuning on dev_tune (D62 short protocol): at most 3 settings, target conditions + nominal, every frame, robot r1 only (D65).
set -e
cd "$(git rev-parse --show-toplevel)"
source /opt/ros/jazzy/setup.bash; source cv_ws/install/setup.bash
T="python3 -m coop_vision.s7_tools tune --workers 9 --sequences _r1"
P=configs/pipelines
$T --pipeline $P/baseline.yaml --settings '[{}]' --conditions nominal dim_1 noise_2 noise_3 blur_3 --out results/7_tune/baseline.csv
$T --pipeline $P/s7_min_area.yaml --settings '[{"min_area.blue":50,"min_area.red":50},{"min_area.blue":150,"min_area.red":100},{"min_area.blue":400,"min_area.red":200}]' --conditions nominal noise_2 noise_3 --out results/7_tune/min_area.csv
$T --pipeline $P/s7_confidence.yaml --settings '[{"threshold":0.3},{"threshold":0.5},{"threshold":0.7}]' --conditions nominal noise_2 noise_3 --out results/7_tune/confidence.csv
$T --pipeline $P/s7_hysteresis.yaml --settings '[{"lose_after":2,"regain_after":2},{"lose_after":3,"regain_after":2},{"lose_after":5,"regain_after":3}]' --conditions nominal noise_2 blur_3 --out results/7_tune/hysteresis.csv
$T --pipeline $P/s7_expsmooth.yaml --settings '[{"alpha":0.3},{"alpha":0.5},{"alpha":0.7}]' --conditions nominal noise_3 --out results/7_tune/expsmooth.csv
$T --pipeline $P/s7_kalman.yaml --settings '[{"r.0":4},{"r.0":25},{"r.0":100}]' --conditions nominal noise_3 blur_3 --out results/7_tune/kalman.csv
$T --pipeline $P/s7_weighted.yaml --settings '[{"weights.blue.half":10,"weights.red.half":10},{"weights.blue.half":20,"weights.red.half":20},{"weights.blue.half":40,"weights.red.half":40}]' --conditions nominal dim_1 blur_3 --out results/7_tune/weighted.csv
echo ALL DONE
