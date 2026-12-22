# Stage 6: Downscaling Experiment

## Purpose

Reduce the input image resolution before HSV segmentation
to potentially reduce computational cost.

## Configuration

The scale parameter controls image resolution.

- Scale 0.5: 1280x720 becomes 640x360.
- Scale 0.25: 1280x720 becomes 320x180.
- Scale 1.0: original resolution.

## Interpolation

INTER_AREA is used for image downscaling because it
uses pixel-area relationships and reduces aliasing.

INTER_NEAREST is used to restore binary masks to the
original resolution without introducing intermediate values.

## Coordinate Restoration

factor_x = original_width / resized_width
factor_y = original_height / resized_height

Pixel-center coordinate conversion:

original_x = (resized_x + 0.5) * factor_x - 0.5
original_y = (resized_y + 0.5) * factor_y - 0.5

Contour area conversion:

original_area = round(resized_area * factor_x * factor_y)

Actual image dimensions are used to handle rounding
when the original width or height is odd.

The restored contour area is an estimate. Information
lost during downscaling cannot be recovered exactly.

## Detection Thresholds

The original HSV ranges are unchanged.

The minimum contour-area threshold is applied after
conversion back to original-image area units.

## Processing Time

preprocessing_time_s measures image resizing.

total_time_s includes resizing, HSV segmentation,
coordinate restoration, area scaling and mask restoration.

Per-color processing_time_s measures HSV segmentation
on the resized image.

## Trade-offs

Advantages:
- Potentially faster segmentation.
- Reduced number of pixels processed by HSV segmentation.

Disadvantages:
- Loss of fine image details.
- Small objects may become difficult to detect.
- Contour area and centroid accuracy may decrease.
- Restoring full-resolution masks adds processing overhead.

Downscaling is evaluated independently from Gaussian blur,
median filtering, bilateral filtering and lighting correction.