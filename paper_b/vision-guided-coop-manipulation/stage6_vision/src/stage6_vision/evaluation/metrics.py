"""Mask-level evaluation metrics. Works on in-memory arrays only."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..validation import validate_mask


@dataclass(frozen=True)
class MaskMetrics:
    iou: float
    precision: float
    recall: float
    f1: float


def evaluate_masks(predicted: np.ndarray, ground_truth: np.ndarray) -> MaskMetrics:
    """Compare two masks (any non-zero value counts as foreground).

    Convention: if both masks are empty the prediction is perfect (all 1.0).
    If only the prediction is empty, precision is defined as 0.0.
    """
    validate_mask(predicted)
    validate_mask(ground_truth, predicted.shape)
    p, g = predicted > 0, ground_truth > 0
    tp = int(np.logical_and(p, g).sum())
    fp = int(np.logical_and(p, ~g).sum())
    fn = int(np.logical_and(~p, g).sum())

    if tp + fp + fn == 0:
        return MaskMetrics(1.0, 1.0, 1.0, 1.0)
    iou = tp / (tp + fp + fn)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn)
    return MaskMetrics(iou, precision, recall, f1)
