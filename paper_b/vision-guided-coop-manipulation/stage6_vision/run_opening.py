import argparse
from statistics import mean

import cv2

from stage6_vision import (
    BaselineHsvPipeline,
    CueColor,
    PipelineConfig,
    build_pipeline,
)


def benchmark(
    name,
    pipeline,
    image,
    frames,
    warmup,
):

    total_times = []

    color_times = {
        CueColor.BLUE: [],
        CueColor.RED: [],
    }

    # Warm-up frames.
    for _ in range(warmup):

        pipeline.process(image)

    # Timed frames.
    for _ in range(frames):

        result = pipeline.process(image)

        total_times.append(
            result.total_time_s
        )

        for color in CueColor:

            color_times[color].append(
                result.get(color).processing_time_s
            )

    mean_total_ms = mean(total_times) * 1000

    print(f"\n===== {name} =====")

    print(
        f"Mean total processing time: "
        f"{mean_total_ms:.2f} ms"
    )

    for color in CueColor:

        detection = result.get(color)

        print("\nColor:", color.value)

        print("Detected:", detection.detected)

        print("Centroid:", detection.centroid_px)

        print("Contour area:", detection.area_px)

        print(
            "Foreground pixels:",
            cv2.countNonZero(detection.mask),
        )

        print(
            "Mean segmentation time (ms):",
            round(
                mean(color_times[color]) * 1000,
                3,
            ),
        )

    return mean_total_ms


def main():

    parser = argparse.ArgumentParser(
        description="Benchmark morphological opening"
    )

    parser.add_argument("image_path")

    parser.add_argument(
        "--frames",
        type=int,
        default=30,
    )

    parser.add_argument(
        "--warmup",
        type=int,
        default=5,
    )

    args = parser.parse_args()

    if args.frames < 1:

        parser.error(
            "--frames must be positive"
        )

    if args.warmup < 0:

        parser.error(
            "--warmup must be nonnegative"
        )

    image = cv2.imread(args.image_path)

    if image is None:

        parser.error(
            "Could not load the input image"
        )

    baseline_config = PipelineConfig.from_yaml(
        "configs/baseline_hsv.yaml"
    )

    opening_config = PipelineConfig.from_yaml(
        "configs/morphological_opening.yaml"
    )

    same_settings = all(
        baseline_config.segmentation[color].ranges
        == opening_config.segmentation[color].ranges
        and baseline_config.segmentation[color].min_area_px
        == opening_config.segmentation[color].min_area_px
        for color in CueColor
    )

    if not same_settings:

        parser.error(
            "Baseline and opening must use identical "
            "HSV ranges and minimum contour areas"
        )

    baseline = BaselineHsvPipeline(
        baseline_config
    )

    opening = build_pipeline(
        opening_config
    )

    print("Input resolution:")

    print(
        f"{image.shape[1]}x{image.shape[0]}"
    )

    for color in CueColor:

        size = (
            opening_config
            .segmentation[color]
            .opening_kernel_size
        )

        print(
            f"{color.value} kernel: {size}x{size}"
        )

    baseline_time = benchmark(
        "ORIGINAL HSV BASELINE",
        baseline,
        image,
        args.frames,
        args.warmup,
    )

    opening_time = benchmark(
        "MORPHOLOGICAL OPENING",
        opening,
        image,
        args.frames,
        args.warmup,
    )

    print("\n===== TIMING COMPARISON =====")

    print(
        f"Baseline: {baseline_time:.2f} ms"
    )

    print(
        f"Opening: {opening_time:.2f} ms"
    )

    print(
        f"Observed difference: "
        f"{opening_time - baseline_time:.2f} ms"
    )


if __name__ == "__main__":
    main()