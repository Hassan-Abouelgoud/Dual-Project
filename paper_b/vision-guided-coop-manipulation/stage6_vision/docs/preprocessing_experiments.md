# Stage 6: Independent Preprocessing Experiments

## Objective

Compare noise reduction methods without changing HSV segmentation. The original
`BaselineHsvPipeline`, `configs/baseline_hsv.yaml`, HSV ranges (including both
red hue ranges), contour extraction, minimum areas, centroid calculations and
result structure remain unchanged. Preprocessing operates on the BGR image,
before conversion to HSV.

Flow: BGR uint8 image → one selected filter → existing HSV segmenters →
blue/red binary masks → existing largest-contour statistics → `FrameResult`.

## Experiment configurations

| Configuration | Parameters | Purpose and trade-off |
|---|---|---|
| `baseline_hsv.yaml` | None | Reference with no smoothing. Retains all detail and noise. |
| `gaussian_3x3.yaml` | kernel_size=3 | Mild weighted smoothing; reduces random noise but softens edges. |
| `gaussian_5x5.yaml` | kernel_size=5 | Stronger smoothing; can suppress more noise but distort thin stripes/rims. |
| `median_3x3.yaml` | kernel_size=3 | Removes isolated impulse noise; often preserves edges better than averaging. |
| `median_5x5.yaml` | kernel_size=5 | Removes larger noise clusters but may erase narrow features. |
| `bilateral.yaml` | diameter=9, sigma_color=75, sigma_space=75 | Smooths like-colored nearby pixels while preserving strong edges; more computationally expensive. |

Implementation: `cv2.GaussianBlur`, `cv2.medianBlur` and
`cv2.bilateralFilter`. Gaussian sigma is derived by OpenCV from the kernel
size (sigmaX=0, as before). Median accepts any odd integer kernel size >= 3;
3, 5 and 7 are tested. Bilateral diameter is a positive integer;
`sigma_color` and `sigma_space` are finite positive numbers controlling
the color and spatial influence of neighbors. Increasing them allows smoothing
across larger color differences and spatial distances, respectively.

These settings are initial experimental choices, not verified research or
optimized robot settings. The inherited HSV values in every file are still
ASSUMED. Once the original research values are verified, update the baseline
and every experiment's segmentation settings together. The tests and the
timing benchmark check that these settings match.

## Usage and isolation

Use the strict baseline class for the unfiltered reference and the existing
factory for filtered variants:

```python
from stage6_vision import BaselineHsvPipeline, PipelineConfig, build_pipeline

baseline = BaselineHsvPipeline.from_yaml("configs/baseline_hsv.yaml")
experiment = build_pipeline(PipelineConfig.from_yaml("configs/median_3x3.yaml"))
# Given a BGR uint8 NumPy image:
baseline_result = baseline.process(image)
experiment_result = experiment.process(image)
```

The configuration-driven factory rejects multiple preprocessing steps. The
existing general-purpose `ColorCuePipeline` API has not been rewritten;
no supplied experiment chains filters. Do not manually chain them when
conducting these independent experiments.

Filters validate BGR uint8 input/output and preserve height, width, channel count
and dtype. They do not modify the original image. Bad parameters raise
`ConfigError`; invalid arrays raise `InvalidImageError`; OpenCV filtering
errors or changes in shape raise `ProcessingError`.

## Timing

Each existing `FrameResult` contains:
- `preprocessing_time_s`: elapsed seconds from pipeline start through filtering
  and its validation. With no filter this measures minimal pipeline overhead.
- `total_time_s`: total elapsed processing seconds after initial input validation,
  including preprocessing and both segmenters.
- Each `CueDetection.processing_time_s`: per-color segmentation time.

Reproduce the supplied CSV from the project root after installation:

```bash
python -m stage6_vision.evaluation.preprocessing_benchmark --frames 30 > results/preprocessing_timing.csv
```

The default benchmark uses a deterministic 640x480 synthetic image with blue and
red cues and 3,000 seeded impulse-noise placements. Each variant uses the same
image, one OpenCV thread, five warm-up frames and 30 timed frames. The CSV
contains mean preprocessing time, mean total time and 95th-percentile total
time in milliseconds. The included run used Python 3.12.16 and OpenCV 5.1.0
in the development environment, not on the robot. Timing varies with hardware,
OpenCV build, system load and image contents; the sample is a smoke benchmark,
not a real-time or accuracy claim.

To time one real robot image without assuming any dataset format, run:

```bash
python -m stage6_vision.evaluation.preprocessing_benchmark --image path/to/frame.png --frames 30
```

For research evaluation later, compare all variants on the same dataset,
hardware and ground-truth annotations. No accuracy improvement is established
by the synthetic tests or the timing example.

## Tests

Run `python -m pytest -q`. The original 38 tests were retained and passed
before modification. The 91 additional cases check exact OpenCV filter
outputs, valid dimensions and dtype, input immutability, invalid images and
parameters, single-filter configurations, unchanged segmentation settings,
mask/contour/detection equivalence against the original baseline on filtered
inputs, missing detection handling, timing and benchmark execution.

No morphological operations, alternative segmentation, threshold tuning,
dataset assumptions or ROS-specific interfaces were added.
