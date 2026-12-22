# Stage 6: Morphological Opening

## Objective

Remove isolated foreground noise from blue and red
binary masks before calculating detection statistics.

## Processing Flow

Original BGR image
    -> Original HSV segmentation
    -> Separate binary masks
    -> Morphological opening
    -> Existing contour extraction
    -> FrameResult

## Morphological Operation

Opening performs erosion followed by dilation.

The implementation uses cv2.MORPH_OPEN with one iteration
and an elliptical structuring element.

## Configuration

Blue and red kernel sizes are independently configurable.

Supported square kernel sizes:

- 3x3
- 5x5
- 7x7

The initial experiment uses 3x3 for both colors.

## Cue Preservation

Blue stripes and red rims may contain thin structures.

A small kernel is preferred initially to reduce the risk
of removing valid cue regions.

Larger kernels may remove more noise but can also erase
thin stripes, narrow rims, or small valid regions.

Opening cannot guarantee that every valid detection will
remain present.

Kernel sizes must be evaluated using dev_tune images.

## Output Structure

The original HSV thresholds remain unchanged.

Morphological opening preserves binary mask dimensions
and data types.

Centroids, contour areas, detection status and area ratios
are calculated using the processed masks.

The original CueDetection and FrameResult structures
are preserved.

## Processing Time

The existing per-color processing_time_s includes:

- HSV conversion.
- Thresholding.
- Morphological opening.
- Contour extraction and detection statistics.

The total pipeline time covers both colors.

The benchmark compares baseline and opening pipeline times.
Their difference is not an isolated measurement of the
morphological operation because runtime can vary.

## Independence

No Gaussian, median, bilateral, lighting correction,
downscaling, alternative segmentation, or closing
experiments are combined with morphological opening.

## Reference

https://docs.opencv.org/4.x/d9/d61/tutorial_py_morphological_ops.html