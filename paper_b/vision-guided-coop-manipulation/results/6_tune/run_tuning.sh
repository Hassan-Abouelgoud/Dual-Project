#!/bin/bash
# Stage 6 tuning, short protocol (D62): dev_tune only, every 6th frame (ROI: every 2nd, it has memory),
# at most 3 settings, only the technique's target conditions plus nominal.
# Output: results/6_tune/<technique>.csv. Run from the repository root with the workspace sourced.
set -e
DIM="nominal dim_1 dim_2"            # weakness 1 and 3: dark frames
NOISE="nominal noise_2 noise_3"      # weakness 4 and 5: noise, false detections, cost
T="python3 -m coop_vision.s6_tools tune --workers 7 --stride 6"
P=configs/pipelines
run() { n=$1; shift; [ -s results/6_tune/$n.csv ] && { echo "skip $n"; return; }; echo "== $n"
        "$@" --out results/6_tune/$n.csv.part && mv results/6_tune/$n.csv.part results/6_tune/$n.csv; }

run baseline $T --conditions nominal dim_1 dim_2 noise_2 noise_3 --pipeline $P/baseline.yaml   # reference, same frames

# brightness and colour: dark frames
run hsv $T --conditions $DIM --pipeline $P/s6_hsv.yaml --settings '[
 {"blue": [[[90,80,40],[130,255,255]]], "red": [[[0,80,40],[10,255,255]],[[160,80,40],[179,255,255]]]},
 {"blue": [[[90,100,20],[130,255,255]]], "red": [[[0,100,20],[10,255,255]],[[160,100,20],[179,255,255]]]},
 {"blue": [[[95,120,15],[125,255,255]]], "red": [[[0,120,15],[12,255,255]],[[160,120,15],[179,255,255]]]}]'
run gamma     $T --conditions $DIM --pipeline $P/s6_gamma.yaml     --grid '{"pre.target": [100, 140]}'
run clahe     $T --conditions $DIM --pipeline $P/s6_clahe.yaml     --grid '{"pre.channel": ["v", "l"]}'
run grayworld $T --conditions $DIM --pipeline $P/s6_grayworld.yaml
run lab $T --conditions $DIM --pipeline $P/s6_lab.yaml --settings '[
 {"blue": [[[0,115,0],[255,145,112]]], "red": [[[0,150,120],[255,255,200]]]},
 {"blue": [[[0,115,0],[255,145,117]]], "red": [[[0,143,120],[255,255,200]]]},
 {"blue": [[[0,115,0],[255,145,121]]], "red": [[[0,137,118],[255,255,200]]]}]'
run ycrcb $T --conditions $DIM --pipeline $P/s6_ycrcb.yaml --settings '[
 {"blue": [[[0,0,145],[255,125,255]]], "red": [[[0,155,0],[255,255,125]]]},
 {"blue": [[[0,0,138],[255,128,255]]], "red": [[[0,145,0],[255,255,128]]]},
 {"blue": [[[0,0,133],[255,130,255]]], "red": [[[0,138,0],[255,255,130]]]}]'
run otsu $T --conditions $DIM --pipeline $P/s6_otsu.yaml --settings '[
 {"gate": {"blue": [[[85,60,20],[135,255,255]]], "red": [[[0,60,20],[15,255,255]],[[155,60,20],[179,255,255]]]}},
 {"gate": {"blue": [[[85,100,15],[135,255,255]]], "red": [[[0,100,15],[15,255,255]],[[155,100,15],[179,255,255]]]}}]'
run kmeans   $T --conditions $DIM --pipeline $P/s6_kmeans.yaml
run backproj $T --conditions $DIM --pipeline $P/s6_backproj.yaml --grid '{"threshold": [64, 128, 192]}'
# filters and clean-up: noise
run gaussian  $T --conditions $NOISE --pipeline $P/s6_gaussian.yaml  --grid '{"pre.ksize": [3, 5]}'
run median    $T --conditions $NOISE --pipeline $P/s6_median.yaml    --grid '{"pre.ksize": [3, 5]}'
run bilateral $T --conditions $NOISE --pipeline $P/s6_bilateral.yaml
run morph   $T --conditions $NOISE --pipeline $P/s6_morph.yaml --settings '[{"open":3,"close":0},{"open":3,"close":3},{"open":5,"close":5}]'
run contour $T --conditions $NOISE --pipeline $P/s6_contour.yaml --grid '{"min_area": [10, 20, 40]}'
run downscale $T --conditions $NOISE --pipeline $P/s6_downscale.yaml
run roi python3 -m coop_vision.s6_tools tune --workers 7 --stride 2 --conditions $NOISE --pipeline $P/s6_roi.yaml
echo DONE
