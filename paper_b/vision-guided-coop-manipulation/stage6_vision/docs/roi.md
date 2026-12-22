# Stage 6: Region of Interest Experiment

## Objective

Reduce HSV segmentation processing time by searching
near the latest valid cue detection.

## Tracking State

Blue and red cues maintain independent previous centroids.

The first frame of every trial uses full-frame detection.

Every trial must start with pipeline.reset(), or use
a newly constructed ROI pipeline instance.

Tracking state is stored inside the pipeline instance.
It is not global or shared with the original baseline.

Use one instance per chronological frame sequence.

## ROI Configuration

Each color has independent width and height fractions.

The ROI is centered near the latest valid centroid
and clipped to remain inside the original image.

## Full-Frame Fallback

Full-frame detection is performed when:

- No previous valid detection exists.
- The target is not detected inside the ROI.
- Foreground touches an internal ROI boundary.
- The original image resolution changes.

When ROI detection fails, the entire current frame
is searched before returning the detection result.

## Stale Detection Prevention

Previous centroids are used only to choose search regions.

Previous masks or detection results are never returned
as current detections.

If full-frame detection fails, that cue's stored
position is cleared.

Invalid frames and processing errors clear tracking state.

## Coordinate Restoration

Original x = ROI centroid x + ROI starting x
Original y = ROI centroid y + ROI starting y

The input image is cropped, not resized.

Therefore, contour areas remain in original pixel units.

ROI masks are restored to original image dimensions.
Pixels outside the searched ROI are zero.

## Limitations

Only recently detected regions are searched during ROI
tracking, so other same-color objects outside the ROI
may not appear in the returned mask.

HSV-based tracking does not provide object identity.
A matching distraction within the window may be selected
instead of the intended target.

Large or partially clipped cues can trigger full-frame
fallback frequently, reducing the potential speed benefit.

## Processing Time

Per-color timing includes ROI search, coordinate
restoration and any full-frame retry.

Total processing time includes both colors.

The video benchmark excludes video decoding time.

Full-frame initialization is included in trial timing.

## Independence

The original HSV baseline is unchanged.

No additional preprocessing, morphology, K-Means,
downscaling, or alternative color-space segmentation
is combined with ROI tracking.
