"""Common pipeline interface and the default color-cue pipeline."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Dict, Optional, Sequence

import numpy as np

from .errors import ConfigError, InvalidImageError, ProcessingError, VisionError
from .preprocessing.base import Preprocessor
from .results import CueColor, CueDetection, FrameResult
from .segmentation.base import ColorSegmenter
from .validation import validate_bgr_image


class VisionPipeline(ABC):
    """Common interface for every Stage 6 pipeline.

    Input is a BGR ``uint8`` image (OpenCV convention). Nothing here depends
    on ROS; an adapter can convert messages to arrays and call ``process``.
    """

    @abstractmethod
    def process(
        self,
        image: np.ndarray,
        frame_id: Optional[str] = None,
        timestamp_s: Optional[float] = None,
    ) -> FrameResult:
        """Run the pipeline on one frame.

        Raises:
            InvalidImageError: input is not a valid BGR uint8 image.
            ProcessingError: a stage failed unexpectedly.
        """


class ColorCuePipeline(VisionPipeline):
    """Preprocessing chain followed by one segmenter per color."""

    def __init__(
        self,
        segmenters: Sequence[ColorSegmenter],
        preprocessors: Sequence[Preprocessor] = (),
    ) -> None:
        if not segmenters:
            raise ConfigError("at least one segmenter is required")
        colors = [s.color for s in segmenters]
        if len(set(colors)) != len(colors):
            raise ConfigError("only one segmenter per color is allowed")
        self._segmenters = list(segmenters)
        self._preprocessors = list(preprocessors)

    def process(
        self,
        image: np.ndarray,
        frame_id: Optional[str] = None,
        timestamp_s: Optional[float] = None,
    ) -> FrameResult:
        validate_bgr_image(image)
        t_start = time.perf_counter()

        processed = image
        for step in self._preprocessors:
            processed = self._run(step.name, step.apply, processed)
            validate_bgr_image(processed)
            if processed.shape != image.shape:
                raise ProcessingError(
                    f"preprocessor '{step.name}' changed image shape "
                    f"{image.shape} -> {processed.shape}")
        t_pre = time.perf_counter() - t_start

        detections: Dict[CueColor, CueDetection] = {}
        for seg in self._segmenters:
            detections[seg.color] = self._run(
                f"segmenter[{seg.color.value}]", seg.segment, processed)

        return FrameResult(
            image_shape=(image.shape[0], image.shape[1]),
            detections=detections,
            preprocessing_time_s=t_pre,
            total_time_s=time.perf_counter() - t_start,
            frame_id=frame_id,
            timestamp_s=timestamp_s,
        )

    @staticmethod
    def _run(label, fn, arg):
        """Call ``fn(arg)``, wrapping unexpected errors in ProcessingError."""
        try:
            return fn(arg)
        except VisionError:
            raise
        except Exception as exc:  # noqa: BLE001 - deliberate boundary
            raise ProcessingError(f"{label} failed: {exc!r}") from exc
