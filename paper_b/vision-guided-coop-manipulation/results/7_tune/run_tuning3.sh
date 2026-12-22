#!/bin/bash
# Stage 7 tuning, remaining grids, cut down for time (D62 rule, D65): dev_tune, robot r1, every frame,
# noise_3 only where it is the target.
set -e
cd "$(git rev-parse --show-toplevel)"
source /opt/ros/jazzy/setup.bash; source cv_ws/install/setup.bash
T="python3 -m coop_vision.s7_tools tune --workers 10 --sequences _r1"
P=configs/pipelines
$T --pipeline $P/s7_confidence.yaml --settings '[{"threshold":0.3},{"threshold":0.5},{"threshold":0.7}]' --conditions nominal noise_2 noise_3 --out results/7_tune/confidence.csv
$T --pipeline $P/s7_area_model.yaml --settings '[{}]' --conditions nominal dim_1 --out results/7_tune/area_model.csv
$T --pipeline $P/s7_ellipse.yaml --settings '[{}]' --conditions nominal dim_1 --out results/7_tune/ellipse.csv
$T --pipeline $P/s7_known_size.yaml --settings '[{}]' --conditions nominal dim_1 --out results/7_tune/known_size.csv
$T --pipeline $P/s7_kalman.yaml --settings '[{"r.0":4},{"r.0":25},{"r.0":100}]' --conditions nominal noise_2 blur_3 --out results/7_tune/kalman.csv
$T --pipeline $P/s7_kalman_distance.yaml --settings '[{"r.2":0.0001},{"r.2":0.0004},{"r.2":0.0016}]' --conditions nominal dim_1 --out results/7_tune/kalman_distance.csv
$T --pipeline $P/s7_hysteresis.yaml --settings '[{"lose_after":2,"regain_after":2},{"lose_after":3,"regain_after":2},{"lose_after":5,"regain_after":3}]' --conditions nominal blur_3 --out results/7_tune/hysteresis.csv
$T --pipeline $P/s7_expsmooth.yaml --settings '[{"alpha":0.3},{"alpha":0.5},{"alpha":0.7}]' --conditions nominal noise_2 --out results/7_tune/expsmooth.csv
$T --pipeline $P/s7_weighted.yaml --settings '[{"weights.blue.half":10,"weights.red.half":10},{"weights.blue.half":40,"weights.red.half":40}]' --conditions nominal blur_3 --out results/7_tune/weighted.csv
$T --pipeline $P/s7_subpixel.yaml --settings '[{}]' --conditions nominal blur_3 --out results/7_tune/subpixel.csv
echo ALL DONE
$T --pipeline $P/s7_ellipse.yaml --settings '[{"min_fill":0.4},{"min_fill":0.6},{"min_fill":0.8}]' --conditions nominal dim_1 blur_3 --out results/7_tune/ellipse_min_fill.csv  # added after dev_val showed early stops in blur_3 (D66)
$T --pipeline $P/s7_ellipse.yaml --settings '[{"confirm":true}]' --conditions nominal dim_1 blur_3 --out results/7_tune/ellipse_confirm.csv  # check of the confirm rule (D67)
