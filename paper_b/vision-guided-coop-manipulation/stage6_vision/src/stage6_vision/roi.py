from __future__ import annotations

from dataclasses import dataclass, replace
from math import ceil
from time import perf_counter
from typing import Dict, Optional, Tuple

import numpy as np

from .config import HsvRange, PipelineConfig, ROIConfig
from .errors import ConfigError, ProcessingError, VisionError
from .pipeline import VisionPipeline
from .results import CueColor, CueDetection, FrameResult
from .segmentation.hsv_threshold import HsvThresholdSegmenter
from .validation import validate_bgr_image, validate_mask


Point = Tuple[float, float]

ROIBox = Tuple[int, int, int, int]


@dataclass(frozen=True)
class ROIProfile:
    """Diagnostic information for the current frame."""

    search_modes: Dict[CueColor, str]

    attempted_rois: Dict[
        CueColor, Optional[ROIBox]
    ]

    fallback_reasons: Dict[
        CueColor, Optional[str]
    ]


class ROIHsvPipeline(VisionPipeline):
    """Independent cue tracking with full-frame fallback."""

    def __init__(self, config: PipelineConfig) -> None:

        if not isinstance(config.roi, ROIConfig):
            raise ConfigError(
                "ROI settings are required"
            )

        if config.preprocessing:
            raise ConfigError(
                "ROI must be an independent experiment"
            )

        if getattr(config, "kmeans", None) is not None:
            raise ConfigError(
                "ROI cannot use K-Means settings"
            )

        if set(config.segmentation) != {
            CueColor.BLUE,
            CueColor.RED,
        }:
            raise ConfigError(
                "ROI requires both blue and red cue settings"
            )

        self.config = config

        self.settings = config.roi

        self._segmenters = {}

        for color in (
            CueColor.BLUE,
            CueColor.RED,
        ):

            seg = config.segmentation[color]

            if (
                seg.method != "hsv_threshold"
                or not seg.ranges
                or not all(
                    isinstance(r, HsvRange)
                    for r in seg.ranges
                )
            ):
                raise ConfigError(
                    "ROI requires unchanged baseline HSV segmentation"
                )

            self._segmenters[color] = (
                HsvThresholdSegmenter(
                    color,
                    seg,
                )
            )

        self.reset()

    def reset(self) -> None:
        """Clear all tracking state before an independent trial."""

        self._previous: Dict[
            CueColor, Optional[Point]
        ] = {
            CueColor.BLUE: None,
            CueColor.RED: None,
        }

        self._image_shape: Optional[
            Tuple[int, int]
        ] = None

    def _make_roi(
        self,
        color: CueColor,
        center: Point,
        height: int,
        width: int,
    ) -> ROIBox:

        # Blue and red windows are independently configurable.
        if color == CueColor.BLUE:

            width_fraction = (
                self.settings.blue_width_fraction
            )

            height_fraction = (
                self.settings.blue_height_fraction
            )

        else:

            width_fraction = (
                self.settings.red_width_fraction
            )

            height_fraction = (
                self.settings.red_height_fraction
            )

        roi_w = min(
            width,
            max(
                1,
                ceil(width * width_fraction),
            ),
        )

        roi_h = min(
            height,
            max(
                1,
                ceil(height * height_fraction),
            ),
        )

        cx, cy = center

        # Center the search window near the previous detection.
        x0 = round(
            cx - (roi_w - 1) / 2
        )

        y0 = round(
            cy - (roi_h - 1) / 2
        )

        # Keep the complete ROI inside the image boundaries.
        x0 = min(
            max(0, x0),
            width - roi_w,
        )

        y0 = min(
            max(0, y0),
            height - roi_h,
        )

        return (
            x0,
            y0,
            x0 + roi_w,
            y0 + roi_h,
        )

    @staticmethod
    def _touches_internal_border(
        mask: np.ndarray,
        box: ROIBox,
        height: int,
        width: int,
    ) -> bool:

        x0, y0, x1, y1 = box

        # Detect potential clipping at artificial ROI boundaries.
        # Original image boundaries do not trigger this fallback.
        return bool(
            (x0 > 0 and np.any(mask[:, 0]))
            or (x1 < width and np.any(mask[:, -1]))
            or (y0 > 0 and np.any(mask[0, :]))
            or (y1 < height and np.any(mask[-1, :]))
        )

    @staticmethod
    def _restore_detection(
        detection: CueDetection,
        box: ROIBox,
        height: int,
        width: int,
    ) -> CueDetection:

        x0, y0, x1, y1 = box

        # Restore the ROI mask to original-image dimensions.
        full_mask = np.zeros(
            (height, width),
            dtype=np.uint8,
        )

        full_mask[
            y0:y1,
            x0:x1,
        ] = detection.mask

        validate_mask(
            full_mask,
            (height, width),
        )

        if detection.centroid_px is None:
            raise ProcessingError(
                "A valid ROI detection must have a centroid"
            )

        local_x, local_y = detection.centroid_px

        return replace(
            detection,
            mask=full_mask,
            centroid_px=(
                local_x + x0,
                local_y + y0,
            ),
            area_ratio=min(
                1.0,
                detection.area_px
                / float(height * width),
            ),
        )

    def _detect_color(
        self,
        image: np.ndarray,
        color: CueColor,
    ):

        height, width = image.shape[:2]

        segmenter = self._segmenters[color]

        previous = self._previous[color]

        # No previous valid detection: full-frame search.
        if previous is None:

            return (
                segmenter.segment(image),
                "full_frame",
                None,
                None,
            )

        box = self._make_roi(
            color,
            previous,
            height,
            width,
        )

        # Avoid processing the same full frame twice.
        if box == (0, 0, width, height):

            return (
                segmenter.segment(image),
                "full_frame",
                None,
                None,
            )

        x0, y0, x1, y1 = box

        # Search only inside the ROI of the current frame.
        local = segmenter.segment(
            image[y0:y1, x0:x1]
        )

        if not local.detected:

            reason = "not_detected"

        elif self._touches_internal_border(
            local.mask,
            box,
            height,
            width,
        ):

            # A clipped cue may produce incorrect area
            # and centroid statistics.
            reason = "roi_boundary"

        else:

            restored = self._restore_detection(
                local,
                box,
                height,
                width,
            )

            return (
                restored,
                "roi",
                box,
                None,
            )

        # If ROI detection fails, search the ENTIRE current frame.
        full = segmenter.segment(image)

        return (
            full,
            "fallback",
            box,
            reason,
        )

    def process(
        self,
        image: np.ndarray,
        frame_id: Optional[str] = None,
        timestamp_s: Optional[float] = None,
    ) -> FrameResult:

        result, _ = self.process_with_profile(
            image,
            frame_id=frame_id,
            timestamp_s=timestamp_s,
        )

        return result

    def process_with_profile(
        self,
        image: np.ndarray,
        frame_id: Optional[str] = None,
        timestamp_s: Optional[float] = None,
    ) -> Tuple[FrameResult, ROIProfile]:

        try:

            validate_bgr_image(image)

            start = perf_counter()

            height, width = image.shape[:2]

            image_shape = (
                height,
                width,
            )

            # Previous coordinates are no longer reliable
            # if the frame dimensions change.
            if self._image_shape != image_shape:

                self.reset()

            detections = {}
            modes = {}
            attempted_rois = {}
            reasons = {}

            next_positions = {}

            for color in (
                CueColor.BLUE,
                CueColor.RED,
            ):

                cue_start = perf_counter()

                detection, mode, box, reason = (
                    self._detect_color(
                        image,
                        color,
                    )
                )

                # Include ROI search, fallback and coordinate
                # restoration in the per-color processing time.
                detection = replace(
                    detection,
                    processing_time_s=(
                        perf_counter() - cue_start
                    ),
                )

                detections[color] = detection

                modes[color] = mode

                attempted_rois[color] = box

                reasons[color] = reason

                # Never keep a previous centroid if the
                # current frame has no valid detection.
                next_positions[color] = (
                    detection.centroid_px
                    if detection.detected
                    else None
                )

            # Commit tracking state only after both cues
            # have been processed successfully.
            self._previous = next_positions

            self._image_shape = image_shape

            result = FrameResult(
                image_shape=image_shape,
                detections=detections,
                preprocessing_time_s=0.0,
                total_time_s=perf_counter() - start,
                frame_id=frame_id,
                timestamp_s=timestamp_s,
            )

            profile = ROIProfile(
                search_modes=modes,
                attempted_rois=attempted_rois,
                fallback_reasons=reasons,
            )

            return result, profile

        except VisionError:

            # Invalid input or processing failure must not
            # leave old coordinates active.
            self.reset()

            raise

        except Exception as exc:

            self.reset()

            raise ProcessingError(
                f"ROI pipeline failed: {exc}"
            ) from exc