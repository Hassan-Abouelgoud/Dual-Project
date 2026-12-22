"""Stage 6: ROS-independent preprocessing and segmentation of blue/red cues."""

from .baseline_hsv import BaselineHsvPipeline
from .config import HsvRange, PipelineConfig, SegmenterConfig, StepConfig
from .errors import ConfigError, InvalidImageError, ProcessingError, VisionError
from .factory import build_pipeline
from .pipeline import ColorCuePipeline, VisionPipeline
from .results import CueColor, CueDetection, FrameResult
from .downscaling import DownscalingPipeline
from .config import LabRange
from .config import KMeansConfig
from .segmentation.kmeans import KMeansPipeline
from .config import ROIConfig
from .roi import ROIHsvPipeline

__all__ = [
    "BaselineHsvPipeline",
    "HsvRange", "PipelineConfig", "SegmenterConfig", "StepConfig",
    "ConfigError", "InvalidImageError", "ProcessingError", "VisionError",
    "build_pipeline", "ColorCuePipeline", "VisionPipeline",
    "CueColor", "CueDetection", "FrameResult",
    "DownscalingPipeline",
    "LabRange","KMeansConfig",
    "KMeansPipeline",
    "ROIConfig",
    "ROIHsvPipeline",
]
