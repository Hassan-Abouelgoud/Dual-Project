"""Time the baseline and each independent preprocessing experiment on one frame."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

from ..baseline_hsv import BaselineHsvPipeline
from ..config import PipelineConfig
from ..errors import ConfigError
from ..factory import build_pipeline
from ..validation import validate_bgr_image
from .timing import summarize_timings

EXPERIMENTS = (
    "baseline_hsv", "gaussian_3x3", "gaussian_5x5",
    "median_3x3", "median_5x5", "bilateral",
)


def synthetic_frame() -> np.ndarray:
    """Seeded 640x480 frame with a blue stripe, red ring and impulse noise."""
    image = np.zeros((480, 640, 3), dtype=np.uint8)
    image[120:160, 70:290] = (255, 0, 0)
    cv2.circle(image, (460, 300), 65, (0, 0, 255), thickness=12)
    rng = np.random.default_rng(6)
    ys = rng.integers(0, 480, 3000)
    xs = rng.integers(0, 640, 3000)
    image[ys, xs] = rng.choice([0, 255], size=(3000, 1))
    return image


def benchmark(config_dir: Path, image: np.ndarray, frames: int):
    """Yield timing summaries using identical inputs, with five warm-up frames."""
    validate_bgr_image(image)
    if frames < 1:
        raise ValueError("frames must be positive")
    baseline = PipelineConfig.from_yaml(config_dir / "baseline_hsv.yaml")
    for name in EXPERIMENTS:
        config = PipelineConfig.from_yaml(config_dir / f"{name}.yaml")
        if name == "baseline_hsv":
            pipeline = BaselineHsvPipeline(config)
        else:
            if config.segmentation != baseline.segmentation or len(config.preprocessing) != 1:
                raise ConfigError(f"{name} must differ from the baseline by one filter only")
            pipeline = build_pipeline(config)
        for _ in range(5):
            pipeline.process(image)
        preprocessing_times, total_times = [], []
        for _ in range(frames):
            result = pipeline.process(image)
            preprocessing_times.append(result.preprocessing_time_s)
            total_times.append(result.total_time_s)
        yield name, summarize_timings(preprocessing_times), summarize_timings(total_times)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configs", type=Path, default=Path("configs"))
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--image", type=Path, help="optional BGR-readable image; default is synthetic")
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("--frames must be positive")
    cv2.setNumThreads(1)  # restrict this benchmark process to one OpenCV worker
    image = cv2.imread(str(args.image)) if args.image else synthetic_frame()
    validate_bgr_image(image)

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow([
        "experiment", "width", "height", "frames", "warmup_frames",
        "opencv_version", "opencv_threads",
        "mean_preprocessing_ms", "mean_total_ms", "p95_total_ms",
    ])
    for name, pre, total in benchmark(args.configs, image, args.frames):
        writer.writerow([
            name, image.shape[1], image.shape[0], total.count, 5,
            cv2.__version__, cv2.getNumThreads(),
            f"{pre.mean_s * 1000:.6f}", f"{total.mean_s * 1000:.6f}",
            f"{total.p95_s * 1000:.6f}",
        ])


if __name__ == "__main__":
    main()
