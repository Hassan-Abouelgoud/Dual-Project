"""What every vision pipeline and controller implements. Plan: Stage 2, section 2.1."""
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
from geometry_msgs.msg import Twist


@dataclass
class Measurement:
    detected: bool
    cx: float = float("nan")         # centroid x (px)
    cy: float = float("nan")
    area: float = 0.0                # mask area (px^2)
    distance: float = float("nan")   # horizontal distance camera to rim (m), if the pipeline has one
    mask: Optional[np.ndarray] = None  # binary mask, for offline evaluation
    proc_ms: float = 0.0             # wall-clock processing time, filled in by the caller


class VisionPipeline:
    """One instance per robot. `side` is the pipe end it works on: 'left' (r1) or 'right' (r2)."""

    needs_truth = False   # only the oracle sets this
    # Set by the caller if needs_truth: truth(cue, stamp) -> (boolean mask, distance in m)
    truth: Optional[Callable] = None

    def __init__(self, config: dict, side: str = "left"):
        self.config, self.side = config, side

    def reset(self):
        """Clear filters and memory between trials."""

    def process(self, bgr: np.ndarray, cue: str, stamp: float) -> Measurement:
        """cue is 'blue' (Phase 1) or 'red' (Phase 2)."""
        raise NotImplementedError


class ApproachController:
    """Returns (command in the robot frame, finished). The task clips commands to configs/limits.yaml."""

    def __init__(self, config: dict):
        self.config = config

    def reset(self):
        """Clear memory between trials."""

    def phase1(self, m: Measurement, stamp: float) -> tuple[Twist, bool]:
        raise NotImplementedError

    def phase2(self, m: Measurement, stamp: float) -> tuple[Twist, bool]:
        raise NotImplementedError
