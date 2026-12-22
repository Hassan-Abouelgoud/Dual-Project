import argparse

from collections import Counter

import cv2
import numpy as np

from stage6_vision import (
    CueColor,
    PipelineConfig,
    build_pipeline,
)


def run_trial(
    pipeline,
    video_path,
    trial_number,
    max_frames,
):

    # Mandatory reset at the beginning of every trial.
    pipeline.reset()

    capture = cv2.VideoCapture(video_path)

    if not capture.isOpened():

        capture.release()

        raise RuntimeError(
            "Could not open the input video"
        )

    total_times = []

    color_times = {
        CueColor.BLUE: [],
        CueColor.RED: [],
    }

    search_counts = {
        CueColor.BLUE: Counter(),
        CueColor.RED: Counter(),
    }

    detection_counts = {
        CueColor.BLUE: 0,
        CueColor.RED: 0,
    }

    frame_number = 0

    try:

        while True:

            success, image = capture.read()

            if not success:
                break

            frame_number += 1

            result, profile = (
                pipeline.process_with_profile(
                    image,
                    frame_id=(
                        f"trial_{trial_number}"
                        f"_frame_{frame_number}"
                    ),
                )
            )

            total_times.append(
                result.total_time_s * 1000
            )

            for color in CueColor:

                detection = result.get(color)

                color_times[color].append(
                    detection.processing_time_s * 1000
                )

                mode = profile.search_modes[color]

                search_counts[color][mode] += 1

                if detection.detected:

                    detection_counts[color] += 1

            if (
                max_frames is not None
                and frame_number >= max_frames
            ):
                break

    finally:

        capture.release()

    if not total_times:

        raise RuntimeError(
            "No video frames were processed"
        )

    times = np.asarray(total_times)

    mean_ms = float(times.mean())

    print(f"\n===== TRIAL {trial_number} =====")

    print("Frames processed:", frame_number)

    print(
        f"Mean processing time: {mean_ms:.2f} ms"
    )

    print(
        f"P95 processing time: "
        f"{np.percentile(times, 95):.2f} ms"
    )

    print(
        "Mean processing FPS:",
        round(1000 / mean_ms, 2)
        if mean_ms > 0
        else float("inf"),
    )

    for color in CueColor:

        print("\nColor:", color.value)

        print(
            "Full-frame searches:",
            search_counts[color]["full_frame"],
        )

        print(
            "Successful ROI searches:",
            search_counts[color]["roi"],
        )

        print(
            "Full-frame fallbacks:",
            search_counts[color]["fallback"],
        )

        print(
            "Detected frames:",
            f"{detection_counts[color]}/{frame_number}",
        )

        print(
            "Mean color processing time (ms):",
            round(
                np.mean(color_times[color]),
                3,
            ),
        )


def main():

    parser = argparse.ArgumentParser(
        description="Evaluate stateful ROI segmentation"
    )

    parser.add_argument(
        "video_path",
    )

    parser.add_argument(
        "--trials",
        type=int,
        default=1,
    )

    parser.add_argument(
        "--max-frames",
        type=int,
        default=None,
    )

    args = parser.parse_args()

    if args.trials < 1:

        parser.error(
            "--trials must be positive"
        )

    if (
        args.max_frames is not None
        and args.max_frames < 1
    ):

        parser.error(
            "--max-frames must be positive"
        )

    config = PipelineConfig.from_yaml(
        "configs/roi.yaml"
    )

    pipeline = build_pipeline(config)

    # Each trial reopens the video and resets the pipeline.
    for trial_number in range(
        1,
        args.trials + 1,
    ):

        run_trial(
            pipeline,
            args.video_path,
            trial_number,
            args.max_frames,
        )


if __name__ == "__main__":
    main()