# Stage 6 Architecture

## Data flow
```
BGR uint8 image ──► [Preprocessor]* ──► [ColorSegmenter per color] ──► FrameResult
                     (same H x W)         (mask, area, centroid, time)   {color: CueDetection}
```

## Layers
| Module | Responsibility |
|---|---|
| `results.py` | `CueColor`, `CueDetection`, `FrameResult` (self-validating dataclasses) |
| `pipeline.py` | `VisionPipeline` interface; `ColorCuePipeline` composition |
| `preprocessing/` | `Preprocessor` interface + Gaussian, median and bilateral filters |
| `segmentation/` | `ColorSegmenter` template + HSV baseline |
| `evaluation/` | Mask metrics and timing summaries (arrays in, numbers out) |
| `config.py`, `factory.py` | Typed config and name-to-class registries |
| `errors.py`, `validation.py` | Error types and input checks |

## Conventions
- Images: `numpy` BGR `uint8`, shape `(H, W, 3)` (OpenCV convention).
- Masks: `(H, W)` `uint8`, values 0 or 255, same size as the input image.
- Centroids: `(x, y)` pixels in the input image frame.
- OpenCV HSV: H 0-179, S 0-255, V 0-255.
- `detected` means `area_px >= min_area_px`. Not detected is a normal result, not an error.

## Extending
- New preprocessing: subclass `Preprocessor`, add to `PREPROCESSORS` in `factory.py`.
- Independent Stage 6 experiments use the factory with zero or one filter; see `docs/preprocessing_experiments.md`.
- New segmentation method: subclass `ColorSegmenter` (implement `_compute_mask`), add to `SEGMENTERS`.
- New pipeline type: subclass `VisionPipeline`.

## Future ROS integration (not implemented here)
A separate adapter package would:
1. convert an incoming image message to a BGR `uint8` array;
2. call `pipeline.process(array, frame_id=..., timestamp_s=...)`;
3. convert `FrameResult` into whatever messages the project defines;
4. load parameters into `PipelineConfig.from_dict`.

The core never imports ROS and never names topics or message types.

## Baseline pipeline
`BaselineHsvPipeline` is the first concrete pipeline (blue stripe + red rim); see `docs/baseline_hsv.md`.
Statistics now come from the largest external contour (`largest_contour_stats`).

## Not implemented yet
Morphological cleanup, illumination normalization,
alternative color spaces/segmentation methods, dataset loading, result export.
HSV values in `configs/baseline_hsv.yaml` are assumptions and must be verified (see `docs/baseline_hsv.md`).
