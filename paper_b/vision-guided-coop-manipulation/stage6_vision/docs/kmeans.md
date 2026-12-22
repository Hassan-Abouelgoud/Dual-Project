# Task 7: Improved K-Means Color Segmentation

## Objective

Reduce processing time while maintaining separate blue
and red cue detections at the original image resolution.

## Algorithm

1. Resize the fitting image using the configured fit_scale.
2. Perform exactly one seeded K-Means fit per frame.
3. Retain the returned cluster labels and centers.
4. Identify clusters using the existing HSV ranges.
5. Consider both cluster-center and member-color evidence.
6. Build localized binary candidate masks.
7. Map candidate regions to the original image resolution.
8. Validate original pixel colors within the candidate regions.
9. Calculate contour statistics using the existing helper.
10. Return the unchanged FrameResult structure.

## Handling Mixed Clusters

A cluster center matching a cue color does not prove that
every cluster member represents that color.

Center-matching clusters provide candidate regions.

If a cluster center fails but some fitting pixels match
the cue ranges, only those matching fitting cells are
included instead of selecting the entire mixed cluster.

Actual original-resolution pixels must also satisfy the
configured HSV ranges before appearing in the final mask.

There is no independent HSV fallback segmentation.

## Downscaling and Boundaries

The fitting image uses INTER_AREA interpolation.

Candidate membership is mapped to the original image
using pixel-center nearest-neighbor coordinates.

Nearest-neighbor mapping alone cannot preserve thin
stripe or rim boundaries exactly.

Original-resolution color refinement rejects unwanted
pixels introduced by coarse candidate regions.

However, refinement cannot recover cue pixels outside
the candidate region, or cues completely lost during
fitting downscaling.

At fit_scale=1.0, this permissive candidate policy and
pixel-color refinement are equivalent to the configured
HSV threshold masks. Clustering adds computational cost
in that case without changing the final masks.

## Centroids and Areas

The final masks have the original image dimensions.

Contour extraction can be restricted to the candidate ROI.

Centroid coordinates are converted to original-image
coordinates by adding the ROI offset.

Contour areas are already in original-image units and
do not require multiplication by a scaling factor.

## Detailed Timing

process() retains the common VisionPipeline interface.

process_with_timing() returns:

- FrameResult
- KMeansProfile

KMeansProfile records:

- fit_time_s: resizing, fitting and label preparation.
- mask_time_s: candidate selection and mask refinement.
- contour_time_s: contour extraction and detection results.
- total_time_s: complete internal processing time.

The manual benchmark also measures caller wall-clock time.

Shared fitting and shared color conversion are not
duplicated inside the per-color timing fields.

## Experimental Independence

No additional preprocessing or segmentation pipeline
is applied.

The original HSV baseline, configuration, result classes,
and validation functions remain unchanged.

The configured cluster count, seed, HSV ranges and fitting
scale are preserved.

The optional command-line fitting-scale override does not
modify the YAML configuration.

Choose experimental parameters using dev_tune only.
Do not optimize parameters based on dev_val or test results.

## Limitations

- Fitting speed depends on the number of sampled pixels,
  number of clusters, iterations, and hardware.
- Mixed clusters can still lead to large candidate regions.
- Aggressive fitting downscaling can remove small cues.
- Incorrect HSV ranges cannot be corrected by clustering alone.
- The target of below 66 ms must be verified on the actual
  target hardware and representative input images.