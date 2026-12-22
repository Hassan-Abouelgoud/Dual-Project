import numpy as np
import pytest

from stage6_vision import CueColor, CueDetection, InvalidImageError
from stage6_vision.evaluation import evaluate_masks, summarize_timings


def _det(**kw):
    args = dict(color=CueColor.RED, detected=False, mask=np.zeros((4, 4), np.uint8),
                centroid_px=None, area_px=0, area_ratio=0.0, processing_time_s=0.0)
    args.update(kw)
    return CueDetection(**args)


def test_detection_consistency_checks():
    _det()
    with pytest.raises(ValueError):
        _det(detected=True)                      # detected without centroid
    with pytest.raises(ValueError):
        _det(centroid_px=(1.0, 1.0))             # centroid without detection
    with pytest.raises(ValueError):
        _det(mask=np.zeros((4, 4), np.float32))  # wrong dtype


def test_mask_metrics():
    a = np.zeros((10, 10), np.uint8); a[:5] = 255
    b = np.zeros((10, 10), np.uint8); b[:5, :5] = 255
    m = evaluate_masks(b, a)
    assert m.iou == pytest.approx(0.5) and m.precision == 1.0 and m.recall == 0.5
    assert evaluate_masks(a, a).f1 == 1.0
    empty = np.zeros_like(a)
    assert evaluate_masks(empty, empty).iou == 1.0
    assert evaluate_masks(empty, a).iou == 0.0
    with pytest.raises(InvalidImageError):
        evaluate_masks(a, np.zeros((5, 5), np.uint8))


def test_timing_summary():
    s = summarize_timings([0.01, 0.02, 0.03])
    assert s.count == 3 and s.mean_s == pytest.approx(0.02) and s.max_s == 0.03
    assert s.mean_fps == pytest.approx(50.0)
    with pytest.raises(ValueError):
        summarize_timings([])
