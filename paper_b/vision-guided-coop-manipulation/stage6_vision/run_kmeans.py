import argparse

from dataclasses import replace
from time import perf_counter

import cv2
import numpy as np

from stage6_vision import (
    BaselineHsvPipeline,
    ConfigError,
    CueColor,
    PipelineConfig,
    build_pipeline,
)


def print_timing(name, values):

    values_ms = np.asarray(
        values,
        dtype=np.float64,
    ) * 1000

    print(
        f"{name:<25} "
        f"Mean: {values_ms.mean():.2f} ms | "
        f"P95: {np.percentile(values_ms, 95):.2f} ms"
    )


def main():

    parser = argparse.ArgumentParser(
        description="Profile K-Means segmentation"
    )

    parser.add_argument(
        "image_path",
    )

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

    parser.add_argument(
        "--fit-scale",
        type=float,
        default=None,
        help="Explicit temporary fitting-scale override",
    )

    parser.add_argument(
        "--baseline-check",
        action="store_true",
        help="Run a separate baseline diagnostic after timing",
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

    config = PipelineConfig.from_yaml(
        "configs/kmeans.yaml"
    )

    # Only change fit_scale when explicitly requested.
    # The YAML file itself is never modified.
    if args.fit_scale is not None:

        try:

            config = replace(
                config,
                kmeans=replace(
                    config.kmeans,
                    fit_scale=args.fit_scale,
                ),
            )

        except ConfigError as exc:

            parser.error(str(exc))

    pipeline = build_pipeline(config)

    image = cv2.imread(args.image_path)

    if image is None:

        parser.error(
            "Could not load the input image"
        )

    fit_times = []
    mask_times = []
    contour_times = []
    total_times = []
    wall_times = []

    # Warm-up frames.
    for _ in range(args.warmup):

        pipeline.process(image)

    # Measured frames.
    for _ in range(args.frames):

        wall_start = perf_counter()

        result, profile = (
            pipeline.process_with_timing(image)
        )

        wall_times.append(
            perf_counter() - wall_start
        )

        fit_times.append(
            profile.fit_time_s
        )

        mask_times.append(
            profile.mask_time_s
        )

        contour_times.append(
            profile.contour_time_s
        )

        total_times.append(
            profile.total_time_s
        )

    print("\n===== K-MEANS CONFIGURATION =====")

    print("OpenCV version:", cv2.__version__)

    print("OpenCV threads:", cv2.getNumThreads())

    print("Cluster count:", config.kmeans.n_clusters)

    print("Random seed:", config.kmeans.random_seed)

    print("Fitting scale:", config.kmeans.fit_scale)

    print("Maximum iterations:", config.kmeans.max_iter)

    print("Epsilon:", config.kmeans.epsilon)

    print("Measured frames:", args.frames)

    print("Warm-up frames:", args.warmup)

    original_h, original_w = image.shape[:2]

    fit_h, fit_w = profile.fit_shape

    print(
        "Original resolution:",
        f"{original_w}x{original_h}",
    )

    print(
        "Fitting resolution:",
        f"{fit_w}x{fit_h}",
    )

    print(
        "Fitting pixels:",
        fit_h * fit_w,
    )

    print("\n===== PROCESSING TIMES =====")

    print_timing(
        "K-Means fitting",
        fit_times,
    )

    print_timing(
        "Mask construction",
        mask_times,
    )

    print_timing(
        "Contour extraction",
        contour_times,
    )

    print_timing(
        "Total pipeline",
        total_times,
    )

    print_timing(
        "Caller wall-clock",
        wall_times,
    )

    wall_ms = np.asarray(wall_times) * 1000

    mean_ms = float(wall_ms.mean())

    budget_ms = 66.0

    print("\n===== PROCESSING BUDGET =====")

    print(f"Target: below {budget_ms:.2f} ms")

    print(
        f"Measured mean: {mean_ms:.2f} ms"
    )

    print(
        "Mean budget achieved:",
        mean_ms < budget_ms,
    )

    print(
        "Frames below budget:",
        f"{np.count_nonzero(wall_ms < budget_ms)}"
        f"/{args.frames}",
    )

    print(
        "Mean processing FPS:",
        round(1000 / mean_ms, 2)
        if mean_ms > 0
        else float("inf"),
    )

    print("\n===== CLUSTER CENTERS =====")

    for index, center in enumerate(
        profile.centers_hsv
    ):

        print(
            f"Cluster {index}: HSV={center}"
        )

    print("\n===== DETECTION RESULTS =====")

    for color in CueColor:

        detection = result.get(color)

        print("\nColor:", color.value)

        print(
            "Center-matching clusters:",
            profile.center_candidates[color],
        )

        print(
            "Member-matching clusters:",
            profile.member_candidates[color],
        )

        print(
            "Candidate ROI (x, y, w, h):",
            profile.candidate_boxes[color],
        )

        print(
            "Detected:",
            detection.detected,
        )

        print(
            "Centroid:",
            detection.centroid_px,
        )

        print(
            "Contour area:",
            detection.area_px,
        )

        print(
            "Foreground mask pixels:",
            cv2.countNonZero(detection.mask),
        )

    # This is a separate diagnostic, not part of
    # the K-Means algorithm or benchmark.
    if args.baseline_check:

        print("\n===== SEPARATE HSV BASELINE CHECK =====")

        baseline_config = PipelineConfig.from_yaml(
            "configs/baseline_hsv.yaml"
        )

        same_thresholds = all(
            config.segmentation[color].ranges
            == baseline_config.segmentation[color].ranges
            and config.segmentation[color].min_area_px
            == baseline_config.segmentation[color].min_area_px
            for color in CueColor
        )

        print(
            "Same HSV ranges and minimum areas:",
            same_thresholds,
        )

        baseline = BaselineHsvPipeline(
            baseline_config
        )

        baseline_result = baseline.process(image)

        for color in CueColor:

            detection = baseline_result.get(color)

            print("\nColor:", color.value)

            print("Detected:", detection.detected)

            print("Contour area:", detection.area_px)

            print(
                "Foreground mask pixels:",
                cv2.countNonZero(detection.mask),
            )


if __name__ == "__main__":
    main()