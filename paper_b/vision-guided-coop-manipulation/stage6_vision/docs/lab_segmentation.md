# Stage 6: Lab Color-Space Segmentation

## Purpose

Detect blue and red cues using Lab instead of HSV,
while separating lightness from chromatic information.

## OpenCV Color Conversion

The input image uses BGR uint8 format.

Conversion:

lab = cv2.cvtColor(image, cv2.COLOR_BGR2Lab)

## Lab Channel Ranges

For OpenCV uint8 images:

- L: 0 to 255, represents lightness.
- a: 0 to 255, represents the green-red color axis.
- b: 0 to 255, represents the blue-yellow color axis.

The standard CIE Lab encoding is converted to uint8:

L_encoded = L_standard * 255 / 100
a_encoded = a_standard + 128
b_encoded = b_standard + 128

A value near 128 represents neutral chromaticity
on the a and b channels.

## Blue Detection

Blue generally has a lower b-channel value.

Initial experimental range:

Lower: [30, 145, 0]
Upper: [255, 255, 115]

## Red Detection

Red generally has an elevated a-channel value.
The selected b range helps separate red from blue.

Initial experimental range:

Lower: [30, 150, 145]
Upper: [255, 255, 255]

These thresholds are assumed starting values.
They are not verified research settings.

Other colors with similar Lab values may also be
detected until thresholds are tuned on real images.

## Segmentation

1. Receive a BGR uint8 image.
2. Convert BGR to Lab.
3. Apply configurable Lab thresholds.
4. Generate separate blue and red binary masks.
5. Extract contours using the existing base segmenter.
6. Calculate centroid and contour area.
7. Return the common FrameResult.

## Processing Time

CueDetection.processing_time_s measures the processing
time of each color segmenter.

FrameResult.total_time_s measures the total pipeline time.

## Advantages

- Separates lightness from chromatic information.
- Can reduce sensitivity to some intensity variations.
- Supports separate configurable color ranges.

## Limitations

- Still affected by changes in illumination color.
- Color conversion introduces computational overhead.
- Thresholds require validation using real images.

## Experiment Independence

No Gaussian, median, bilateral, CLAHE, downscaling,
or other preprocessing techniques are applied.

The original HSV baseline remains unchanged.

## Reference

OpenCV Color Conversions:
https://docs.opencv.org/4.x/de/d25/imgproc_color_conversions.html