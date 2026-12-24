"""Stage 10: the adopted techniques in one pipeline. Plan: stage_10_combined_pipeline.md.

Parts (each adopted in its stage, each removable in the YAML for the leave-one-out ablation, 10.3):
- preprocessing (Stage 6, `s6_median`): `pre: {method: median, ksize: 5}`; leave `pre` out to remove it;
- segmentation (Stage 6, `s6_hsv`): the HSV ranges in `blue` / `red`; the baseline's ranges remove it;
- estimation (Stage 7, `s7_ellipse`): class `Combined` with `k_major`, `k`, `min_fill`, `confirm`;
  class `CombinedArea` removes it (centroid and area as in the baseline; the controller stops on area);
- control (Stage 8): in the `controller:` block of the YAML.
"""
from coop_vision.baseline import BaselinePipeline
from coop_vision.s6 import Preprocessed
from coop_vision.s7_distance import EllipsePipeline


class _PreFilter:
    """The Stage 6 image filter, or nothing when the config has no `pre`."""

    def _setup_filter(self, config):
        pre = config.get("pre")
        self._filter = Preprocessed({"blue": config["blue"], "red": config["red"], "pre": pre}) if pre else None

    def filtered(self, bgr):
        return self._filter.filter(bgr) if self._filter else bgr


class Combined(_PreFilter, EllipsePipeline):
    """Preprocessing -> HSV segmentation -> largest contour -> ellipse distance (Stage 7)."""

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self._setup_filter(config)

    def process(self, bgr, cue, stamp):
        return super().process(self.filtered(bgr), cue, stamp)


class CombinedArea(_PreFilter, BaselinePipeline):
    """Preprocessing -> HSV segmentation -> the baseline's centroid and area (no distance estimate)."""

    def __init__(self, config, side="left"):
        super().__init__(config, side)
        self._setup_filter(config)

    def process(self, bgr, cue, stamp):
        return super().process(self.filtered(bgr), cue, stamp)
