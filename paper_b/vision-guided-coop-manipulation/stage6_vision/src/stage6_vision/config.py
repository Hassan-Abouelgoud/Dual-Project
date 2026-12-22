"""Typed configuration, loadable from a plain dict or a JSON file.

The dict structure is deliberately simple so it can later be filled from any
source (YAML, ROS parameters, ...) without changing this module.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Mapping, Tuple, Union

from .errors import ConfigError
from .results import CueColor
from numbers import Integral
from math import isfinite
from numbers import Integral, Real
from typing import Optional
from numbers import Integral
from typing import Optional
from numbers import Real



@dataclass(frozen=True)
class HsvRange:
    """Inclusive HSV range using OpenCV conventions (H 0-179, S/V 0-255)."""

    lower: Tuple[int, int, int]
    upper: Tuple[int, int, int]

    def __post_init__(self) -> None:
        if len(self.lower) != 3 or len(self.upper) != 3:
            raise ConfigError("HSV bounds must have exactly 3 values")
        limits = (179, 255, 255)
        for lo, hi, lim in zip(self.lower, self.upper, limits):
            if not (0 <= lo <= hi <= lim):
                raise ConfigError(
                    f"invalid HSV range lower={self.lower} upper={self.upper}")

@dataclass(frozen=True)
class LabRange:
    """Inclusive OpenCV uint8 Lab range."""

    lower: Tuple[int, int, int]
    upper: Tuple[int, int, int]

    def __post_init__(self) -> None:

        if len(self.lower) != 3 or len(self.upper) != 3:
            raise ConfigError(
                "Lab bounds must contain exactly 3 values"
            )

        for lo, hi in zip(self.lower, self.upper):

            if (
                isinstance(lo, bool)
                or isinstance(hi, bool)
                or not isinstance(lo, Integral)
                or not isinstance(hi, Integral)
                or not 0 <= lo <= hi <= 255
            ):
                raise ConfigError(
                    f"Invalid Lab range: "
                    f"lower={self.lower}, upper={self.upper}"
                )


@dataclass(frozen=True)
class SegmenterConfig:
    """Settings for one color segmenter."""

    method: str = "hsv_threshold"

    min_area_px: int = 50

    ranges: Tuple[Union[HsvRange, LabRange], ...] = ()
    opening_kernel_size: Optional[int] = None

    def __post_init__(self) -> None:

        if self.min_area_px < 0:
            raise ConfigError(
                "min_area_px must be >= 0"
            )

        if self.method == "hsv_threshold":

            if not self.ranges:
                raise ConfigError(
                    "hsv_threshold requires at least one HSV range"
                )

            if not all(
                isinstance(r, HsvRange) for r in self.ranges
            ):
                raise ConfigError(
                    "hsv_threshold requires HsvRange objects"
                )

            if self.method == "kmeans":

             if not self.ranges:
                raise ConfigError(
                    "kmeans requires at least one HSV cluster-color range"
                )

             if not all(
                    isinstance(r, HsvRange) for r in self.ranges
                    ):
                     raise ConfigError(
                    "kmeans cluster-color ranges must use HsvRange"
                )

        elif self.method == "lab_threshold":

            if not self.ranges:
                raise ConfigError(
                    "lab_threshold requires at least one Lab range"
                )

            if not all(
                isinstance(r, LabRange) for r in self.ranges
            ):
                raise ConfigError(
                    "lab_threshold requires LabRange objects"
                )
        if self.method == "hsv_opening":

            if not self.ranges or not all(
                isinstance(r, HsvRange)
                for r in self.ranges
            ):
                raise ConfigError(
                    "hsv_opening requires at least one HSV range"
                )

            size = self.opening_kernel_size

            if (
                isinstance(size, bool)
                or not isinstance(size, Integral)
                or size not in (3, 5, 7)
            ):
                raise ConfigError(
                    "opening_kernel_size must be 3, 5 or 7"
                )

        elif self.opening_kernel_size is not None:

            raise ConfigError(
                "opening_kernel_size is only valid for hsv_opening"
            )

            
@dataclass(frozen=True)
class StepConfig:
    """A named preprocessing step with keyword parameters."""

    name: str
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class KMeansConfig:
    """Configuration for the K-Means segmentation experiment."""

    n_clusters: int = 3
    random_seed: int = 42
    fit_scale: float = 0.5
    max_iter: int = 30
    epsilon: float = 0.1

    def __post_init__(self) -> None:

        if (
            isinstance(self.n_clusters, bool)
            or not isinstance(self.n_clusters, Integral)
            or not 2 <= self.n_clusters <= 256
        ):
            raise ConfigError(
                "n_clusters must be an integer between 2 and 256"
            )

        if (
            isinstance(self.random_seed, bool)
            or not isinstance(self.random_seed, Integral)
            or not 0 <= self.random_seed <= 2147483647
        ):
            raise ConfigError(
                "random_seed must be a non-negative 32-bit signed integer"
            )

        if (
            isinstance(self.fit_scale, bool)
            or not isinstance(self.fit_scale, Real)
            or not 0 < self.fit_scale <= 1
        ):
            raise ConfigError(
                "fit_scale must be a number in (0, 1]"
            )

        if (
            isinstance(self.max_iter, bool)
            or not isinstance(self.max_iter, Integral)
            or not 1 <= self.max_iter <= 2147483647
        ):
            raise ConfigError(
                "max_iter must be a positive 32-bit integer"
            )

        if (
            isinstance(self.epsilon, bool)
            or not isinstance(self.epsilon, Real)
            or not isfinite(self.epsilon)
            or self.epsilon <= 0
        ):
            raise ConfigError(
                "epsilon must be a finite positive number"
            )


@dataclass(frozen=True)
class ROIConfig:
    """Independent ROI dimensions for blue and red cues."""

    blue_width_fraction: float = 0.75
    blue_height_fraction: float = 0.5

    red_width_fraction: float = 0.5
    red_height_fraction: float = 0.5

    def __post_init__(self) -> None:

        for name in (
            "blue_width_fraction",
            "blue_height_fraction",
            "red_width_fraction",
            "red_height_fraction",
        ):

            value = getattr(self, name)

            if (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not 0 < value <= 1
            ):
                raise ConfigError(
                    f"{name} must be a number in (0, 1]"
                )

@dataclass(frozen=True)
class PipelineConfig:
    """Full pipeline configuration."""

    segmentation: Dict[CueColor, SegmenterConfig]
    preprocessing: Tuple[StepConfig, ...] = ()
    kmeans: Optional[KMeansConfig] = None
    roi: Optional[ROIConfig] = None

    def __post_init__(self) -> None:
        if not self.segmentation:
            raise ConfigError("at least one color must be configured")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PipelineConfig":
        """Build a config from a nested dict; raises ConfigError on bad input."""
        try:
            steps = tuple(
                StepConfig(name=s["name"], params=dict(s.get("params", {})))
                for s in data.get("preprocessing", []))
            segmentation = {}
            for color_name, seg in data["segmentation"].items():

                color = CueColor(color_name)

                method = seg.get("method", "hsv_threshold")

                if method == "lab_threshold":
                    range_type = LabRange
                else:
                    range_type = HsvRange

                ranges = tuple(
                    range_type(
                        tuple(r["lower"]),
                        tuple(r["upper"]),
                    )
                    for r in seg.get("ranges", [])
                )

                segmentation[color] = SegmenterConfig(
                    method=method,
                    min_area_px=int(
                        seg.get("min_area_px", 50)
                    ),
                    opening_kernel_size=seg.get(
                        "opening_kernel_size"
                    ),
                    ranges=ranges,
                )
            kmeans_data = data.get("kmeans")

            kmeans_config = (
                KMeansConfig(**kmeans_data)
                if kmeans_data is not None
                else None
            )
            roi_data = data.get("roi")

            roi_config = (
                ROIConfig(**roi_data)
                if roi_data is not None
                else None
            )
            return cls(
                segmentation=segmentation,
                preprocessing=steps,
                kmeans=kmeans_config,
                roi=roi_config,
            )
        except ConfigError:
            raise
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ConfigError(f"invalid pipeline configuration: {exc!r}") from exc

    @classmethod
    def from_json(cls, path: Union[str, Path]) -> "PipelineConfig":
        """Load a config from a JSON file."""
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"cannot read config file {path}: {exc}") from exc
        return cls.from_dict(data)

    @classmethod
    def from_yaml(cls, path: Union[str, Path]) -> "PipelineConfig":
        """Load a config from a YAML file (requires PyYAML)."""
        try:
            import yaml
        except ImportError as exc:
            raise ConfigError("PyYAML is required: pip install pyyaml") from exc
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
        except (OSError, yaml.YAMLError) as exc:
            raise ConfigError(f"cannot read config file {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"config file {path} must contain a mapping at top level")
        return cls.from_dict(data)
