| stage | name | change | decision | reason |
|---|---|---|---|---|
| 6 | s6_hsv | HSV limits retuned | adopt | Fixes dark light offline and in the loop; fewer false positives in noise_2; no cost. |
| 6 | s6_gamma | adaptive gamma before baseline | reject | Fixes dim_2 only, not dim_1; 105 ms p95 in noise_3, over the 66 ms budget. |
| 6 | s6_lab | Lab thresholds | reject | Fixes dark light but 100 % false positives in noise_2 and 81 ms in noise_3 (over budget). |
| 6 | s6_ycrcb | YCrCb thresholds | reject | Fixes dark light, 93 % in blur_3, but 100 % false positives in noise_2 and 88 ms in noise_3. Candidate for blur in Stage 10. |
| 6 | s6_backproj | H-S ratio-histogram back-projection | reject | Close to s6_hsv but worse in noise_2 (16 % false positives) and noise_3 detection; hsv is simpler. |
| 6 | s6_gaussian | Gaussian blur before baseline | reject | Cuts noise_3 false positives to 15 %, but median does better (3 %). |
| 6 | s6_median | median filter before baseline | adopt | Removes false positives in noise_2 (0 %) and noise_3 (3 %), 7.5 instead of 40 ms in noise_3; in the loop 4 s faster in noise_2. |
| 6 | s6_downscale | baseline on 640x360 | reject | Cheapest (1.5 ms) and 9 % false positives in noise_3, but slightly lower detection everywhere; median is better. |
| 6 | s6_clahe | CLAHE before baseline | reject | dim_2 only 62 % (V) or 25 % (L), worse centroid in nominal, 15 to 25 ms. |
| 6 | s6_grayworld | gray-world white balance | reject | No change in any dark condition: the problem is brightness, not tint. |
| 6 | s6_otsu | Otsu on a* / -b* inside a broad HSV gate | reject | Fixes dim_2 (98 %) but nominal drops to 96.8 % and centroid error to 3.1 px; 15 to 19 ms. |
| 6 | s6_kmeans | k-means on (a*, b*) | reject | Nominal detection drops to 81.6 %; 15 ms. |
| 6 | s6_bilateral | bilateral filter | reject | noise_3 false positives stay 100 %; 15 ms. |
| 6 | s6_morph | opening and closing of the mask | reject | Loses cues (noise_3 detection 90 % or less) and worsens centroids; false positives stay 42 % in noise_3. |
| 6 | s6_contour | contour filter by area | reject | Removes false positives but 129 to 139 ms in noise_3 (over the 66 ms budget) and loses far cues. |
| 6 | s6_roi | search near the last detection | reject | More false positives in noise_2 (37 % vs 19 %); its target (wrong stripe in detours) caused no failed trial. |
| 7 | s7_subpixel | centroid and area from mask pixels (D53) | reject | More rims found in blur_3, but its stops there get worse; centroid error unchanged. |
| 7 | s7_weighted | centroid weighted by colour confidence | reject | At most 9 % less centroid error in blur_3; centroid error is no weakness (Stage 5). |
| 7 | s7_expsmooth | exponential smoothing of cx, cy | reject | Removes jitter only by adding lag; the Kalman filter removes more jitter with no lag. |
| 7 | s7_kalman | constant-velocity Kalman on (cx, area), gating, prediction | reject | Least jitter with no lag, and its area lag does not move the stop (review point checked), but more false positives in noise_2 and over the 66 ms budget in noise_3 (R4). |
| 7 | s7_area_model | d = k / sqrt(area) | reject | Uses the same area as the baseline, so it stops just as late in dim light (weakness 3 unchanged). |
| 7 | s7_ellipse | d = k_major / major axis of fitted ellipse, min_fill 0.4, confirm | adopt | Fixes weakness 3 (stops too close in weak light) offline and in the loop; stop error within 6 mm in every condition it can see. Without min_fill it stopped 0.46 m early in blur_3, without confirm one drive per condition 0.29 m early (D67). |
| 7 | s7_known_size | d = f * D / major axis, nothing fitted | reject | f * D = 18.48 is 4.5 % below the fitted 19.31 (the fitted ellipse is not the rim's outer edge), so every stop is about 5 mm early. |
| 7 | s7_kalman_distance | Kalman on (cx, area, distance), distance from the area model | reject | Early stops in nominal light, and as late as the area model in dim light. |
| 7 | s7_min_area | detections under min_area px^2 count as not detected | reject | Removes every false positive, but also the speckled far red rim, so Phase 2 searches longer; mean time worse. Blue-only minimum area kept as a Stage 10 idea. |
| 7 | s7_hysteresis | N misses to lose a cue, M detections to regain it | reject | No more rims found in blur_3, and repeating the last measurement adds false positives. |
| 7 | s7_confidence | size, shape and colour score, thresholded | reject | Same false-positive gain as min_area, with more lost detections (noise_3 0.78 vs 0.83 on dev_tune). |
| 8 | s8_p_lateral | Phase 1 sideways speed proportional to the pixels left to the stripe's exit edge | reject | About 25 % slower in nominal light with no gain; no blur result. |
| 8 | s8_gain_sched | Kp interpolated by distance (far 0.004, near 0.002) | reject | Matches the reference; no gain in nominal light or blur. |
| 8 | s8_speed_sched | Forward speed interpolated by distance; stop distance 0.1424 m | reject | Slower for no gain; fails most poses in blur_3. |
| 8 | s8_hyst_stop | Stop after 2 consecutive estimates at or below the stop distance | reject | No measurable gain; the blur_3 difference is on D1, a marginal pose for every pipeline (D74). Its protection against a single wrong estimate (D76) is not shown by one event. |
| 8 | s8_combined | Forward speed scaled by the centring error | reject | No gain in nominal light; fails most poses in blur_3. |
| 10 | s10_improved_ellipse | First assembly: s6_median + s6_hsv + s7_ellipse + s8_ref (D85) | reject | Without the ellipse the same pipeline is 8/8 in every condition where it was 7/8, with every stop 0.136 to 0.142 m (D86). |
| 10 | improved | s6_median + s6_hsv + baseline centroid and area + baseline controller rules, area stop 12,700 px² (D86) | adopt | Ablation (D85, D87): without HSV ranges dim_1 6/8 and dim_2 0/8; without the median false positives 100 % in noise_3 offline and fewer stops in the window in noise_2; the ellipse removed (D86). Frozen as vision-final. |
