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
        "configs/lab_threshold.yaml"
    )

    pipeline = build_pipeline(config)

    image = cv2.imread(args.image_path)

    if image is None:
        parser.error("Could not load the input image")

    total_times = []

    color_times = {
        CueColor.BLUE: [],
        CueColor.RED: [],
    }

    # Warm-up frames.
    for _ in range(5):
        pipeline.process(image)

    # Timed frames.
    for _ in range(args.frames):

        result = pipeline.process(image)

        total_times.append(
            result.total_time_s
        )

        for color in CueColor:

            color_times[color].append(
                result.get(color).processing_time_s
            )

    print("Segmentation method: Lab")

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

        print(
            "Mean segmentation time (ms):",
            mean(color_times[color]) * 1000,
        )


if __name__ == "__main__":
    main()