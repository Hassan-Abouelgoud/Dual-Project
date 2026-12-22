import os

import numpy as np
import pytest

from stage6_vision import (ConfigError, CueColor, InvalidImageError, PipelineConfig,
                           ProcessingError, build_pipeline, ColorCuePipeline)
from stage6_vision.preprocessing import Preprocessor
from stage6_vision.segmentation import HsvThresholdSegmenter

CONFIG = os.path.join(os.path.dirname(__file__), "..", "configs", "baseline_hsv.yaml")


@pytest.fixture
def pipeline():
    return build_pipeline(PipelineConfig.from_yaml(CONFIG))


def test_detects_both_cues(pipeline, blue_red_image):
    res = pipeline.process(blue_red_image, frame_id="f", timestamp_s=1.5)
    blue, red = res.get(CueColor.BLUE), res.get(CueColor.RED)
    assert blue.detected and red.detected
    assert blue.centroid_px == pytest.approx((34.5, 34.5), abs=1.5)
    assert red.centroid_px == pytest.approx((114.5, 74.5), abs=1.5)
    assert blue.area_px == pytest.approx(841, abs=5)  # 30x30 square: contour area 29*29
    assert res.image_shape == (120, 160)
    assert res.frame_id == "f" and res.timestamp_s == 1.5
    assert res.total_time_s >= res.preprocessing_time_s >= 0


def test_blank_image_not_detected(pipeline, blank):
    res = pipeline.process(blank)
    for det in res.detections.values():
        assert not det.detected and det.centroid_px is None and det.area_px == 0
        assert det.mask.shape == blank.shape[:2]


def test_small_blob_below_min_area(pipeline, blank):
    blank[10:13, 10:13] = (255, 0, 0)  # 9 px < min_area_px
    assert not pipeline.process(blank).get(CueColor.BLUE).detected


@pytest.mark.parametrize("bad", [None, "img", np.zeros((10, 10), np.uint8),
                                 np.zeros((10, 10, 3), np.float32),
                                 np.zeros((0, 10, 3), np.uint8)])
def test_invalid_input_raises(pipeline, bad):
    with pytest.raises(InvalidImageError):
        pipeline.process(bad)


def test_empty_and_duplicate_segmenters_rejected():
    with pytest.raises(ConfigError):
        ColorCuePipeline([])
    cfg = PipelineConfig.from_yaml(CONFIG).segmentation[CueColor.BLUE]
    seg = HsvThresholdSegmenter(CueColor.BLUE, cfg)
    with pytest.raises(ConfigError):
        ColorCuePipeline([seg, seg])


def test_preprocessor_failure_and_shape_change_are_wrapped(blank):
    cfg = PipelineConfig.from_yaml(CONFIG).segmentation[CueColor.BLUE]
    seg = HsvThresholdSegmenter(CueColor.BLUE, cfg)

    class Boom(Preprocessor):
        name = "boom"
        def apply(self, image):
            raise RuntimeError("x")

    class Shrink(Preprocessor):
        name = "shrink"
        def apply(self, image):
            return image[:-1]

    with pytest.raises(ProcessingError):
        ColorCuePipeline([seg], [Boom()]).process(blank)
    with pytest.raises(ProcessingError):
        ColorCuePipeline([seg], [Shrink()]).process(blank)
