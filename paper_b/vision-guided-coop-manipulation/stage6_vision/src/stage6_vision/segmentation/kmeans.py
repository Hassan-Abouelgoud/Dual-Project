from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from time import perf_counter
from typing import Dict, Optional, Tuple

import cv2
import numpy as np

from ..config import HsvRange, KMeansConfig, PipelineConfig
from ..errors import ConfigError, ProcessingError
from ..pipeline import VisionPipeline
from ..results import CueColor, CueDetection, FrameResult
from ..validation import validate_bgr_image, validate_mask
from .mask_stats import largest_contour_stats


_KMEANS_LOCK = Lock()


@dataclass(frozen=True)
class KMeansProfile:
    """Detailed timing and diagnostic information for one frame."""

    fit_time_s: float
    mask_time_s: float
    contour_time_s: float
    total_time_s: float

    fit_shape: Tuple[int, int]

    centers_hsv: Tuple[Tuple[int, int, int], ...]

    center_candidates: Dict[CueColor, Tuple[int, ...]]

    member_candidates: Dict[CueColor, Tuple[int, ...]]

    candidate_boxes: Dict[
        CueColor, Tuple[int, int, int, int]
    ]


class KMeansPipeline(VisionPipeline):
    """Single shared fit with original-resolution cue masks."""

    def __init__(self, config: PipelineConfig) -> None:

        if config.preprocessing:
            raise ConfigError(
                "K-Means must be an independent experiment"
            )

        if not isinstance(config.kmeans, KMeansConfig):
            raise ConfigError(
                "K-Means settings are required"
            )

        if set(config.segmentation) != {
            CueColor.BLUE,
            CueColor.RED,
        }:
            raise ConfigError(
                "K-Means requires blue and red settings"
            )

        self.config = config
        self.settings = config.kmeans

        self._min_area = {}
        self._ranges = {}

        for color, seg in config.segmentation.items():

            if seg.method != "kmeans":
                raise ConfigError(
                    "K-Means cannot be combined with "
                    "another segmentation method"
                )

            if not seg.ranges or not all(
                isinstance(r, HsvRange)
                for r in seg.ranges
            ):
                raise ConfigError(
                    "K-Means requires configured HSV ranges"
                )

            self._min_area[color] = seg.min_area_px

            self._ranges[color] = [
                (
                    np.asarray(r.lower, dtype=np.uint8),
                    np.asarray(r.upper, dtype=np.uint8),
                )
                for r in seg.ranges
            ]

    def _fit_clusters(self, image: np.ndarray):

        height, width = image.shape[:2]

        fit_w = max(
            1, round(width * self.settings.fit_scale)
        )

        fit_h = max(
            1, round(height * self.settings.fit_scale)
        )

        if (fit_w, fit_h) == (width, height):

            fit_image = image

        else:

            fit_image = cv2.resize(
                image,
                (fit_w, fit_h),
                interpolation=cv2.INTER_AREA,
            )

        samples = np.ascontiguousarray(
            fit_image.reshape(-1, 3),
            dtype=np.float32,
        )

        k = int(self.settings.n_clusters)

        if len(samples) < k:
            raise ProcessingError(
                "Not enough fitting pixels for "
                "configured cluster count"
            )

        criteria = (
            cv2.TERM_CRITERIA_EPS
            | cv2.TERM_CRITERIA_MAX_ITER,
            int(self.settings.max_iter),
            float(self.settings.epsilon),
        )

        # Reset the seed before every shared K-Means fit.
        with _KMEANS_LOCK:

            cv2.setRNGSeed(
                int(self.settings.random_seed)
            )

            _, labels, centers = cv2.kmeans(
                samples,
                k,
                None,
                criteria,
                1,
                cv2.KMEANS_PP_CENTERS,
            )

        # KMeansConfig limits K to 256.
        # Cluster labels 0..K-1 therefore fit in uint8.
        label_map = labels.reshape(
            fit_h, fit_w
        ).astype(np.uint8)

        return fit_image, label_map, centers

    @staticmethod
    def _range_mask(hsv, ranges):

        mask = None

        for lower, upper in ranges:

            current = cv2.inRange(
                hsv,
                lower,
                upper,
            )

            if mask is None:

                mask = current

            else:

                cv2.bitwise_or(
                    mask,
                    current,
                    dst=mask,
                )

        return mask

    def process(
        self,
        image: np.ndarray,
        frame_id: Optional[str] = None,
        timestamp_s: Optional[float] = None,
    ) -> FrameResult:

        result, _ = self.process_with_timing(
            image,
            frame_id=frame_id,
            timestamp_s=timestamp_s,
        )

        return result

    def process_with_timing(
        self,
        image: np.ndarray,
        frame_id: Optional[str] = None,
        timestamp_s: Optional[float] = None,
    ) -> Tuple[FrameResult, KMeansProfile]:

        validate_bgr_image(image)

        start = perf_counter()

        height, width = image.shape[:2]

        try:
            # ------------------------------------------
            # Stage 1: One shared K-Means fit.
            # ------------------------------------------

            fit_image, labels, centers = (
                self._fit_clusters(image)
            )

            fit_time = perf_counter() - start

            # ------------------------------------------
            # Stage 2: Identify candidate clusters.
            # ------------------------------------------

            mask_start = perf_counter()

            fit_h, fit_w = labels.shape

            k = len(centers)

            same_size = (
                (fit_h, fit_w) == (height, width)
            )

            # Convert cluster centers to HSV.
            center_bgr = np.clip(
                np.rint(centers),
                0,
                255,
            ).astype(np.uint8).reshape(k, 1, 3)

            center_hsv = cv2.cvtColor(
                center_bgr,
                cv2.COLOR_BGR2HSV,
            )

            # Convert the fitting image once.
            fit_hsv = cv2.cvtColor(
                fit_image,
                cv2.COLOR_BGR2HSV,
            )

            center_candidates = {}
            member_candidates = {}
            candidates = {}

            fit_masks = {}
            center_matches = {}

            per_color_mask_time = {}

            for color in (
                CueColor.BLUE,
                CueColor.RED,
            ):

                cue_start = perf_counter()

                ranges = self._ranges[color]

                # Check cluster representative colors.
                center_match = self._range_mask(
                    center_hsv,
                    ranges,
                ).reshape(-1) != 0

                # Check actual fitting-image pixels.
                fit_mask = self._range_mask(
                    fit_hsv,
                    ranges,
                )

                # Count matching pixels per cluster.
                member_counts = cv2.calcHist(
                    [labels],
                    [0],
                    fit_mask,
                    [k],
                    [0, k],
                ).reshape(-1)

                member_match = member_counts > 0

                # A cluster may contain a valid cue even
                # when the center does not match HSV.
                candidates[color] = (
                    center_match | member_match
                )

                center_matches[color] = center_match

                center_candidates[color] = tuple(
                    np.flatnonzero(center_match).tolist()
                )

                member_candidates[color] = tuple(
                    np.flatnonzero(member_match).tolist()
                )

                fit_masks[color] = fit_mask

                per_color_mask_time[color] = (
                    perf_counter() - cue_start
                )

            # ------------------------------------------
            # Stage 3: Build original-resolution gates.
            # ------------------------------------------

            masks = {}
            boxes = {}

            if not same_size:

                # Map original pixel centers to the
                # fitting grid using nearest-neighbor mapping.
                #
                # Only two one-dimensional arrays are needed.
                x_map = (
                    (2 * np.arange(width, dtype=np.int64) + 1)
                    * fit_w // (2 * width)
                )

                y_map = (
                    (2 * np.arange(height, dtype=np.int64) + 1)
                    * fit_h // (2 * height)
                )

            for color in (
                CueColor.BLUE,
                CueColor.RED,
            ):

                cue_start = perf_counter()

                selected = candidates[color]

                if not np.any(selected):

                    mask = np.zeros(
                        (height, width),
                        dtype=np.uint8,
                    )

                    box = (0, 0, 0, 0)

                else:

                    # Candidate centers are represented
                    # by 255 in a 256-entry lookup table.
                    lut = np.zeros(
                        (256, 1),
                        dtype=np.uint8,
                    )

                    lut[:k, 0] = np.where(
                        center_matches[color],
                        255,
                        0,
                    )

                    fit_gate = cv2.LUT(
                        labels,
                        lut,
                    )

                    # Mixed clusters whose centers fail
                    # are admitted only at fitting cells
                    # with actual matching pixel colors.
                    #
                    # Do not select the entire mixed cluster.
                    cv2.bitwise_or(
                        fit_gate,
                        fit_masks[color],
                        dst=fit_gate,
                    )

                    bx, by, bw, bh = cv2.boundingRect(
                        fit_gate
                    )

                    if same_size:

                        mask = fit_gate

                        cv2.bitwise_and(
                            mask,
                            fit_masks[color],
                            dst=mask,
                        )

                        box = (bx, by, bw, bh)

                    else:

                        # Find the original-resolution region
                        # corresponding to the fitting-space box.
                        x0 = int(
                            np.searchsorted(x_map, bx)
                        )

                        x1 = int(
                            np.searchsorted(x_map, bx + bw)
                        )

                        y0 = int(
                            np.searchsorted(y_map, by)
                        )

                        y1 = int(
                            np.searchsorted(y_map, by + bh)
                        )

                        box = (
                            x0,
                            y0,
                            x1 - x0,
                            y1 - y0,
                        )

                        mask = np.zeros(
                            (height, width),
                            dtype=np.uint8,
                        )

                        # Upscale only the candidate region.
                        # No full-resolution color reassignment.
                        mask[y0:y1, x0:x1] = fit_gate[
                            y_map[y0:y1, None],
                            x_map[None, x0:x1],
                        ]

                masks[color] = mask

                boxes[color] = box

                per_color_mask_time[color] += (
                    perf_counter() - cue_start
                )

            # ------------------------------------------
            # Stage 4: Original-resolution refinement.
            # ------------------------------------------

            shared_hsv = None
            shared_x = shared_y = 0

            active_boxes = [
                b for b in boxes.values()
                if b[2] > 0 and b[3] > 0
            ]

            # Convert overlapping regions together when
            # this requires fewer pixels than separate ROIs.
            if not same_size and len(active_boxes) == 2:

                x0 = min(b[0] for b in active_boxes)

                y0 = min(b[1] for b in active_boxes)

                x1 = max(
                    b[0] + b[2]
                    for b in active_boxes
                )

                y1 = max(
                    b[1] + b[3]
                    for b in active_boxes
                )

                union_area = (x1 - x0) * (y1 - y0)

                separate_area = sum(
                    b[2] * b[3]
                    for b in active_boxes
                )

                if union_area <= separate_area:

                    shared_hsv = cv2.cvtColor(
                        image[y0:y1, x0:x1],
                        cv2.COLOR_BGR2HSV,
                    )

                    shared_x = x0
                    shared_y = y0

            for color in (
                CueColor.BLUE,
                CueColor.RED,
            ):

                cue_start = perf_counter()

                mask = masks[color]

                x, y, w, h = boxes[color]

                if not same_size and w > 0 and h > 0:

                    if shared_hsv is None:

                        roi_hsv = cv2.cvtColor(
                            image[y:y + h, x:x + w],
                            cv2.COLOR_BGR2HSV,
                        )

                    else:

                        sx = x - shared_x
                        sy = y - shared_y

                        roi_hsv = shared_hsv[
                            sy:sy + h,
                            sx:sx + w,
                        ]

                    color_mask = self._range_mask(
                        roi_hsv,
                        self._ranges[color],
                    )

                    roi = mask[
                        y:y + h,
                        x:x + w,
                    ]

                    # Actual original pixel colors must
                    # satisfy the existing HSV ranges.
                    cv2.bitwise_and(
                        roi,
                        color_mask,
                        dst=roi,
                    )

                validate_mask(
                    mask,
                    (height, width),
                )

                per_color_mask_time[color] += (
                    perf_counter() - cue_start
                )

            mask_time = perf_counter() - mask_start

            # ------------------------------------------
            # Stage 5: Existing contour statistics.
            # ------------------------------------------

            contour_start = perf_counter()

            detections = {}

            for color in (
                CueColor.BLUE,
                CueColor.RED,
            ):

                cue_start = perf_counter()

                mask = masks[color]

                x, y, w, h = boxes[color]

                if w > 0 and h > 0:

                    # All foreground is inside this ROI.
                    # Avoid scanning the full-resolution mask.
                    area, centroid, _ = (
                        largest_contour_stats(
                            mask[y:y + h, x:x + w]
                        )
                    )

                    if centroid is not None:

                        # Convert ROI coordinates to the
                        # original image coordinate system.
                        centroid = (
                            centroid[0] + x,
                            centroid[1] + y,
                        )

                else:

                    area = 0
                    centroid = None

                detected = (
                    centroid is not None
                    and area >= self._min_area[color]
                )

                detections[color] = CueDetection(
                    color=color,
                    detected=detected,
                    mask=mask,
                    centroid_px=(
                        centroid if detected else None
                    ),
                    area_px=area,
                    area_ratio=min(
                        1.0,
                        area / float(mask.size),
                    ),
                    processing_time_s=(
                        per_color_mask_time[color]
                        + perf_counter()
                        - cue_start
                    ),
                )

            contour_time = (
                perf_counter() - contour_start
            )

        except cv2.error as exc:

            raise ProcessingError(
                f"K-Means segmentation failed: {exc}"
            ) from exc

        total_time = perf_counter() - start

        # Preserve the common FrameResult structure.
        result = FrameResult(
            image_shape=(height, width),
            detections=detections,
            preprocessing_time_s=0.0,
            total_time_s=total_time,
            frame_id=frame_id,
            timestamp_s=timestamp_s,
        )

        # Separate profiling output. No shared result
        # classes need to be modified.
        profile = KMeansProfile(
            fit_time_s=fit_time,
            mask_time_s=mask_time,
            contour_time_s=contour_time,
            total_time_s=total_time,
            fit_shape=(fit_h, fit_w),
            centers_hsv=tuple(
                tuple(int(v) for v in row)
                for row in center_hsv.reshape(-1, 3)
            ),
            center_candidates=center_candidates,
            member_candidates=member_candidates,
            candidate_boxes=boxes,
        )

        return result, profile