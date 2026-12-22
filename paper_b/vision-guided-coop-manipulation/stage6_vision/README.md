# Stage 6: Preprocessing and Segmentation

ROS-independent blue/red cue segmentation. See `docs/architecture.md` and
`docs/baseline_hsv.md`.

## Install and test
```bash
pip install -e ".[dev]"
pytest
```

## Usage
```python
import cv2
from stage6_vision import BaselineHsvPipeline, CueColor

pipeline = BaselineHsvPipeline.from_yaml("configs/baseline_hsv.yaml")
image = cv2.imread("some_image.png")          # BGR uint8
result = pipeline.process(image)
for color in (CueColor.BLUE, CueColor.RED):
    d = result.get(color)
    print(color.value, d.detected, d.centroid_px, d.area_px, d.processing_time_s)
```

**The HSV thresholds in `configs/baseline_hsv.yaml` are ASSUMED values**, not the
original research settings. They must be verified (checklist in `docs/baseline_hsv.md`).

## Independent preprocessing experiments

The baseline runs without preprocessing. Select one filter at a time with the
existing configuration factory (do not stack filters).

| YAML configuration | Filter |
|---|---|
| `configs/gaussian_3x3.yaml` | Gaussian blur, 3x3 |
| `configs/gaussian_5x5.yaml` | Gaussian blur, 5x5 |
| `configs/median_3x3.yaml` | Median filter, 3x3 |
| `configs/median_5x5.yaml` | Median filter, 5x5 |
| `configs/bilateral.yaml` | Bilateral filter |

```python
import cv2
from stage6_vision import PipelineConfig, build_pipeline, CueColor

config = PipelineConfig.from_yaml("configs/gaussian_3x3.yaml")
pipeline = build_pipeline(config)
image = cv2.imread("some_image.png")
result = pipeline.process(image)
print("Preprocessing (ms):", result.preprocessing_time_s * 1000)
print("Total (ms):", result.total_time_s * 1000)
print("Blue detected:", result.get(CueColor.BLUE).detected)
print("Red detected:", result.get(CueColor.RED).detected)
```

Change only the configuration path to try a different experiment. Every supplied
experiment uses the baseline HSV thresholds and detection logic.

Run a small, reproducible synthetic-frame timing comparison (optional image:
add `--image path/to/frame.png`):

```bash
python -m stage6_vision.evaluation.preprocessing_benchmark --frames 30
```

See [preprocessing experiments](docs/preprocessing_experiments.md) for parameter
details, trade-offs, tests and the interpretation of the timing results.
