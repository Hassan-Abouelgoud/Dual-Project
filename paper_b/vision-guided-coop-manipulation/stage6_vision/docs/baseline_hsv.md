# Baseline HSV Pipeline

`BaselineHsvPipeline` (`src/stage6_vision/baseline_hsv.py`) implements the common
`VisionPipeline` interface. Configuration: `configs/baseline_hsv.yaml`.

## Processing steps
1. Validate the input (BGR `uint8`, HxWx3).
2. Convert BGR -> HSV (`cv2.cvtColor`, OpenCV ranges: H 0-179, S/V 0-255).
3. **Blue stripe:** `cv2.inRange` with the configured blue range(s).
4. **Red rim:** union (`bitwise_or`) of the configured red ranges. Two ranges are
   used because red hue wraps around the ends of the hue axis.
5. Each color has its own binary mask (`uint8`, 0/255, same size as the input).
6. External contours are extracted from each mask. The **largest contour** gives
   `area_px` (`cv2.contourArea`) and `centroid_px` (image moments).
7. `detected = area_px >= min_area_px`. Otherwise `detected=False`,
   `centroid_px=None`. Missing detections never raise.

No preprocessing and no alternative segmentation methods are included. The
pipeline rejects configs that request them.

## ASSUMED values (must be verified)

The original research baseline settings were not available. Every value below is
a generic starting point, **not** taken from the research implementation.

| Parameter | Assumed value | Notes |
|---|---|---|
| Blue H range | 100 - 130 | typical OpenCV "blue" band |
| Blue S range | 120 - 255 | rejects washed-out/grey pixels |
| Blue V range | 70 - 255 | rejects very dark pixels |
| Red H range 1 | 0 - 10 | low-hue side of the wrap |
| Red H range 2 | 170 - 179 | high-hue side of the wrap |
| Red S range | 120 - 255 | both ranges |
| Red V range | 70 - 255 | both ranges |
| `min_area_px` (blue, red) | 50 | arbitrary noise floor, resolution dependent |

## Other assumptions in the implementation
- **Largest external contour only.** Other blobs are ignored for area/centroid
  (they remain in the mask). The original may combine blobs, merge them, or use
  a different criterion.
- **Contour area, not pixel count.** `area_px` is the area enclosed by the contour
  outline: slightly below the pixel count of a solid blob, and for a ring-shaped
  rim it includes the hole (about the filled disk). If the original counts mask
  pixels, change `largest_contour_stats` or compare with `np.count_nonzero(mask)`.
- **Single `min_area_px` per color** applies to the selected contour area.
- **No morphological cleanup** (open/close), so speckle noise stays in the masks.
- **Input is BGR.** An RGB image would swap the red and blue results.

## Verification checklist
- [ ] Compare each HSV bound with the research implementation.
- [ ] Confirm the hue convention (OpenCV 0-179 vs 0-360 / 0-255 scales).
- [ ] Confirm how the red wrap is handled in the original (two ranges vs other).
- [ ] Confirm the area definition (contour area vs pixel count) and holes handling.
- [ ] Confirm blob selection (largest vs sum vs filtered) and minimum area.
- [ ] Tune on real images from the robot camera under realistic lighting.
