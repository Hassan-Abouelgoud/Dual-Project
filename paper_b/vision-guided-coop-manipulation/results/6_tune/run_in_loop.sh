#!/bin/bash
# Stage 6 in-loop tests, short protocol (D62): 8 dev poses, seed 0, winners in their target conditions.
# The baseline's seed-0 trials in dim_1 and dim_2 exist (results/5_baseline_degraded, 5_baseline_dim_2);
# it was never run in noise_3, so it is run here. Rerun the script to continue an interrupted batch.
set -e
R="ros2 run coop_eval run_parallel --workers 2 --seeds 0"
$R --pipeline configs/pipelines/s6_hsv.yaml      --conditions dim_1 dim_2     --out results/6_hsv_in_loop
$R --pipeline configs/pipelines/s6_median.yaml   --conditions noise_2 noise_3 --out results/6_median_in_loop
$R --pipeline configs/pipelines/baseline.yaml    --conditions noise_3         --out results/6_baseline_noise_3
echo DONE
