"""Baseline HSV vision pipeline: blue stripe + red rim.

Steps per frame (no preprocessing, no alternative techniques):

1. BGR -> HSV conversion.
2. Blue mask: ``cv2.inRange`` with the configured blue range(s).
3. Red mask: union of the configured red ranges (two by default, because red
   hue wraps around the ends of OpenCV's 0-179 hue axis).
4. External contours of each mask; the largest one gives area and centroid.
5. Missing detections yield ``detected=False``, ``centroid_px=None``, never an
   exception.

All thresholds come from ``PipelineConfig`` (see ``configs/baseline_hsv.yaml``).
The default values are ASSUMED, not taken from the research implementation;
see ``docs/baseline_hsv.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Union

from .config import PipelineConfig
from .errors import ConfigError
from .pipeline import ColorCuePipeline
from .results import CueColor
from .segmentation.hsv_threshold import HsvThresholdSegmenter


class BaselineHsvPipeline(ColorCuePipeline):
    """``VisionPipeline`` that detects the blue stripe and the red rim via HSV."""

    REQUIRED_COLORS = frozenset({CueColor.BLUE, CueColor.RED})

    def __init__(self, config: PipelineConfig) -> None:
        if set(config.segmentation) != set(self.REQUIRED_COLORS):
            raise ConfigError("baseline pipeline requires exactly 'blue' and 'red' segmentation settings")
        if config.preprocessing:
            raise ConfigError("baseline pipeline does not support preprocessing steps")
        for color, seg_cfg in config.segmentation.items():
            if seg_cfg.method != "hsv_threshold":
                raise ConfigError(
                    f"baseline pipeline only supports 'hsv_threshold' (got '{seg_cfg.method}' for {color.value})")
        # Fixed order (blue, red) keeps results and timing reproducible.
        segmenters = [HsvThresholdSegmenter(c, config.segmentation[c])
                      for c in (CueColor.BLUE, CueColor.RED)]
        super().__init__(segmenters)
        self.config = config

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "BaselineHsvPipeline":
        return cls(PipelineConfig.from_dict(data))

    @classmethod
    def from_yaml(cls, path: Union[str, Path]) -> "BaselineHsvPipeline":
        return cls(PipelineConfig.from_yaml(path))
