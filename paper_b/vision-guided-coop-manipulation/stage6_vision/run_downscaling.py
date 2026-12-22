import argparse
from statistics import mean

import cv2

from stage6_vision import (
    PipelineConfig,
    CueColor,
    build_pipeline,
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("image_path")

    parser.add_argument(
        "--frames",
        type=int,
        default=30,
    )

    args = parser.parse_args()

    if args.frames < 1:
        parser.error("--frames must be positive")

    config = PipelineConfig.from_yaml(
        "configs/downscaling.yaml"
    )

    pipeline = build_pipeline(config)

    image = cv2.imread(args.image_path)

    if image is None:
        parser.error("Could not load the input image")

    preprocessing_times = []
    total_times = []

    # Warm-up frames.
    for _ in range(5):
        pipeline.process(image)

    # Timed frames.
    for _ in range(args.frames):

        result = pipeline.process(image)

        preprocessing_times.append(
            result.preprocessing_time_s
        )

        total_times.append(
            result.total_time_s
        )

    original_h, original_w = image.shape[:2]

    small_w = max(
        1, round(original_w * pipeline.scale)
    )

    small_h = max(
        1, round(original_h * pipeline.scale)
    )

    print("Original resolution:")
    print(f"{original_w}x{original_h}")

    print("Processing resolution:")
    print(f"{small_w}x{small_h}")

    print(
        "Mean preprocessing time (ms):",
        mean(preprocessing_times) * 1000,
    )

    print(
        "Mean total processing time (ms):",
        mean(total_times) * 1000,
    )

    for color in CueColor:

        detection = result.get(color)

        print("\nColor:", color.value)

        print("Detected:", detection.detected)

        print("Centroid:", detection.centroid_px)

        print("Contour area:", detection.area_px)


if __name__ == "__main__":
    main()