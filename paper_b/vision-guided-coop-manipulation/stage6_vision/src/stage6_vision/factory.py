
"""Builds pipelines from configuration. Register new techniques here."""

from __future__ import annotations

from typing import Callable, Dict, Type

from .config import PipelineConfig, SegmenterConfig
from .errors import ConfigError
from .pipeline import ColorCuePipeline, VisionPipeline
from .preprocessing import (
    BilateralFilterPreprocessor,
    GaussianBlurPreprocessor,
    IdentityPreprocessor,
    MedianFilterPreprocessor,
    Preprocessor,
    CLAHEPreprocessor,
)
from .results import CueColor
from .segmentation import (
    ColorSegmenter,
    HsvThresholdSegmenter,
    LabThresholdSegmenter,
)
from .downscaling import DownscalingPipeline
from .segmentation.kmeans import KMeansPipeline
from .pipeline import VisionPipeline
from .segmentation.hsv_opening import HsvOpeningSegmenter
from .roi import ROIHsvPipeline
from .pipeline import VisionPipeline


PREPROCESSORS: Dict[str, Type[Preprocessor]] = {
    "identity": IdentityPreprocessor,
    "gaussian_blur": GaussianBlurPreprocessor,
    "median_filter": MedianFilterPreprocessor,
    "bilateral_filter": BilateralFilterPreprocessor,
    "clahe": CLAHEPreprocessor,
}

SEGMENTERS: Dict[str, Callable[[CueColor, SegmenterConfig], ColorSegmenter]] = {
    "hsv_threshold": HsvThresholdSegmenter,
    "lab_threshold": LabThresholdSegmenter,
    "hsv_opening": HsvOpeningSegmenter,
    
}


def build_pipeline(config: PipelineConfig) -> VisionPipeline:
    """Create a pipeline with zero or one preprocessing step for Stage 6."""

    if config.roi is not None:
        return ROIHsvPipeline(config)

    opening_colors = {
        color
        for color, seg_cfg in config.segmentation.items()
        if seg_cfg.method == "hsv_opening"
    }

    if opening_colors:

        if config.preprocessing:
            raise ConfigError(
                "Opening must be an independent experiment"
            )

        if (
            opening_colors != {CueColor.BLUE, CueColor.RED}
            or set(config.segmentation) != opening_colors
        ):
            raise ConfigError(
                "Both red and blue must use hsv_opening"
            )

    kmeans_requested = any(
        seg_config.method == "kmeans"
        for seg_config in config.segmentation.values()
    )

    if kmeans_requested or config.kmeans is not None:
        return KMeansPipeline(config)

    if len(config.preprocessing) > 1:
        raise ConfigError(
            "Stage 6 experiments allow at most one preprocessing step"
        )

    if (
        len(config.preprocessing) == 1
        and config.preprocessing[0].name == "downscale"
    ):
        return DownscalingPipeline(config)

    lab_colors = {
        color
        for color, seg_cfg in config.segmentation.items()
        if seg_cfg.method == "lab_threshold"
    }

    if lab_colors:
        if config.preprocessing:
            raise ConfigError(
                "Lab segmentation must be an independent experiment"
            )

        if (
            lab_colors != {CueColor.BLUE, CueColor.RED}
            or set(config.segmentation) != lab_colors
        ):
            raise ConfigError(
                "The Lab experiment requires Lab segmentation "
                "for both blue and red cues"
            )

    preprocessors = []

    for step in config.preprocessing:
        cls = PREPROCESSORS.get(step.name)

        if cls is None:
            raise ConfigError(
                f"unknown preprocessor '{step.name}'; "
                f"known: {sorted(PREPROCESSORS)}"
            )

        try:
            preprocessors.append(cls(**step.params))
        except TypeError as exc:
            raise ConfigError(
                f"bad parameters for '{step.name}': {exc}"
            ) from exc

    segmenters = []

    for color, seg_cfg in config.segmentation.items():
        factory = SEGMENTERS.get(seg_cfg.method)

        if factory is None:
            raise ConfigError(
                f"unknown segmentation method '{seg_cfg.method}'; "
                f"known: {sorted(SEGMENTERS)}"
            )

        segmenters.append(factory(color, seg_cfg))

    return ColorCuePipeline(segmenters, preprocessors)
