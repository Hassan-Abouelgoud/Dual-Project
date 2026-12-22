from __future__ import annotations

from dataclasses import replace
from numbers import Real
from time import perf_counter
from typing import Optional

import cv2
import numpy as np

from .baseline_hsv import BaselineHsvPipeline
from .config import PipelineConfig
from .errors import ConfigError, ProcessingError
from .pipeline import VisionPipeline
from .results import FrameResult
from .validation import validate_bgr_image, validate_mask


class DownscalingPipeline(VisionPipeline):
    """Run HSV on a smaller frame and restore original-frame coordinates."""

    def __init__(self, config: PipelineConfig) -> None:

        if (
            len(config.preprocessing) != 1
            or config.preprocessing[0].name != "downscale"
        ):
            raise ConfigError(
                "Downscaling must be the only preprocessing step"
            )

        params = config.preprocessing[0].params

        if set(params) - {"scale"}:
            raise ConfigError(
                "Downscale only accepts the 'scale' parameter"
            )

        scale = params.get("scale", 0.5)

        if (
            isinstance(scale, bool)
            or not isinstance(scale, Real)
            or not 0 < scale <= 1
        ):
            raise ConfigError(
                "Scale must be a number in (0, 1]"
            )

        self.scale = float(scale)
        self.config = config

        # Keep the original minimum-area thresholds.
        self._min_area = {
            color: seg.min_area_px
            for color, seg in config.segmentation.items()
        }

        # Obtain contour statistics before applying the
        # minimum-area threshold in original-image units.
        # All HSV ranges remain unchanged.
        small_config = replace(
            config,
            preprocessing=(),
            segmentation={
                color: replace(seg, min_area_px=0)
                for color, seg in config.segmentation.items()
            },
        )

        self._baseline = BaselineHsvPipeline(small_config)

    def process(
        self,
        image: np.ndarray,
        frame_id: Optional[str] = None,
        timestamp_s: Optional[float] = None,
    ) -> FrameResult:

        validate_bgr_image(image)

        start = perf_counter()

        original_h, original_w = image.shape[:2]

        small_w = max(1, round(original_w * self.scale))
        small_h = max(1, round(original_h * self.scale))

        # Downscale the BGR image.
        try:
            if (small_w, small_h) == (original_w, original_h):
                resized = image
            else:
                resized = cv2.resize(
                    image,
                    (small_w, small_h),
                    interpolation=cv2.INTER_AREA,
                )

        except cv2.error as exc:
            raise ProcessingError(
                f"Downscaling failed: {exc}"
            ) from exc

        validate_bgr_image(resized)

        preprocessing_time = perf_counter() - start

        # Run the existing HSV segmentation.
        small_result = self._baseline.process(
            resized,
            frame_id=frame_id,
            timestamp_s=timestamp_s,
        )

        # Use the actual resized dimensions.
        factor_x = original_w / small_w
        factor_y = original_h / small_h

        detections = {}

        for color, det in small_result.detections.items():

            # Convert contour area to original-image units.
            area = int(
                round(det.area_px * factor_x * factor_y)
            )

            detected = (
                det.centroid_px is not None
                and area >= self._min_area[color]
            )

            centroid = None

            # Restore centroid using pixel-center coordinates.
            if detected:
                x, y = det.centroid_px

                centroid = (
                    (x + 0.5) * factor_x - 0.5,
                    (y + 0.5) * factor_y - 0.5,
                )

            # Restore the binary mask to original resolution.
            try:
                if (small_w, small_h) == (original_w, original_h):
                    mask = det.mask
                else:
                    mask = cv2.resize(
                        det.mask,
                        (original_w, original_h),
                        interpolation=cv2.INTER_NEAREST,
                    )

            except cv2.error as exc:
                raise ProcessingError(
                    f"Mask restoration failed: {exc}"
                ) from exc

            validate_mask(
                mask,
                (original_h, original_w),
            )

            detections[color] = replace(
                det,
                detected=detected,
                centroid_px=centroid,
                area_px=area,
                area_ratio=min(
                    1.0,
                    area / float(original_h * original_w),
                ),
                mask=mask,
            )

        return FrameResult(
            image_shape=(original_h, original_w),
            detections=detections,
            preprocessing_time_s=preprocessing_time,
            total_time_s=perf_counter() - start,
            frame_id=frame_id,
            timestamp_s=timestamp_s,
        )