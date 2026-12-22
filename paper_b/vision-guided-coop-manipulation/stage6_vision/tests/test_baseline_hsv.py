"""Synthetic-image tests for the baseline HSV pipeline (blue stripe, red rim)."""

import copy
import os

import cv2
import numpy as np
import pytest

from stage6_vision import (BaselineHsvPipeline, ConfigError, CueColor,
                           InvalidImageError, PipelineConfig, VisionPipeline)

CONFIG = os.path.join(os.path.dirname(__file__), "..", "configs", "baseline_hsv.yaml")
H, W = 120, 160


@pytest.fixture
def pipeline():
    return BaselineHsvPipeline.from_yaml(CONFIG)


def bgr_from_hsv(h, s=255, v=255):
    """BGR triple for an OpenCV HSV color (H 0-179)."""
    px = np.array([[[h, s, v]]], dtype=np.uint8)
    return tuple(int(c) for c in cv2.cvtColor(px, cv2.COLOR_HSV2BGR)[0, 0])


def canvas():
    return np.zeros((H, W, 3), dtype=np.uint8)


# ---------------------------------------------------------------- blue stripe
def test_is_a_vision_pipeline(pipeline):
    assert isinstance(pipeline, VisionPipeline)


def test_blue_stripe_detected(pipeline):
    img = canvas()
    img[50:60, 0:160] = bgr_from_hsv(120)        # 10 x 160 horizontal stripe
    res = pipeline.process(img)
    blue = res.get(CueColor.BLUE)
    assert blue.detected
    assert blue.centroid_px == pytest.approx((79.5, 54.5), abs=0.6)
    assert blue.area_px == pytest.approx(9 * 159, abs=10)   # contour outline area
    assert blue.area_ratio == pytest.approx(blue.area_px / (H * W))
    assert blue.processing_time_s >= 0
    assert not res.get(CueColor.RED).detected     # no red in the image


def test_blue_mask_is_binary_and_separate_from_red(pipeline):
    img = canvas()
    img[10:40, 10:40] = bgr_from_hsv(120)
    img[70:100, 100:130] = bgr_from_hsv(0)
    res = pipeline.process(img)
    bm, rm = res.get(CueColor.BLUE).mask, res.get(CueColor.RED).mask
    for m in (bm, rm):
        assert m.shape == (H, W) and m.dtype == np.uint8
        assert set(np.unique(m)) <= {0, 255}
    assert bm[20, 20] == 255 and rm[20, 20] == 0
    assert rm[80, 110] == 255 and bm[80, 110] == 0
    assert not np.any(np.logical_and(bm, rm))


# ------------------------------------------------------------------- red rim
@pytest.mark.parametrize("hue", [0, 5, 172, 179], ids=["h0", "h5", "h172", "h179"])
def test_red_detected_on_both_sides_of_hue_wrap(pipeline, hue):
    img = canvas()
    img[60:90, 100:130] = bgr_from_hsv(hue)
    red = pipeline.process(img).get(CueColor.RED)
    assert red.detected
    assert red.centroid_px == pytest.approx((114.5, 74.5), abs=0.6)
    assert red.area_px == pytest.approx(841, abs=5)


def test_both_red_ranges_combine_into_one_mask(pipeline):
    img = canvas()
    img[10:30, 10:30] = bgr_from_hsv(3)      # low-hue side
    img[10:30, 60:80] = bgr_from_hsv(176)    # high-hue side
    mask = pipeline.process(img).get(CueColor.RED).mask
    assert mask[20, 20] == 255 and mask[20, 70] == 255


def test_red_rim_ring_has_center_centroid(pipeline):
    """A ring (rim) is detected; contour area/centroid cover the whole outline."""
    img = canvas()
    cv2.circle(img, (80, 60), 30, bgr_from_hsv(0), thickness=6)
    red = pipeline.process(img).get(CueColor.RED)
    assert red.detected
    assert red.centroid_px == pytest.approx((80, 60), abs=1.0)
    # External contour encloses the hole too: area is ~ filled disk, not the rim pixels.
    assert red.area_px > int(np.count_nonzero(red.mask))


def test_blue_does_not_trigger_red_and_vice_versa(pipeline):
    img = canvas()
    img[:, :80] = bgr_from_hsv(120)
    img[:, 80:] = bgr_from_hsv(0)
    res = pipeline.process(img)
    assert res.get(CueColor.BLUE).mask[:, 80:].sum() == 0
    assert res.get(CueColor.RED).mask[:, :80].sum() == 0


# ------------------------------------------------- missing / small detections
def test_blank_image_is_safe(pipeline):
    res = pipeline.process(canvas())
    for det in res.detections.values():
        assert not det.detected
        assert det.centroid_px is None and det.area_px == 0 and det.area_ratio == 0.0
        assert det.mask.shape == (H, W) and not det.mask.any()


def test_small_blob_below_min_area_not_detected(pipeline):
    img = canvas()
    img[10:13, 10:13] = bgr_from_hsv(120)    # tiny
    blue = pipeline.process(img).get(CueColor.BLUE)
    assert not blue.detected and blue.centroid_px is None


def test_largest_contour_is_selected(pipeline):
    img = canvas()
    img[10:20, 10:20] = bgr_from_hsv(120)    # small blob
    img[60:100, 90:140] = bgr_from_hsv(120)  # large blob
    blue = pipeline.process(img).get(CueColor.BLUE)
    assert blue.centroid_px == pytest.approx((114.5, 79.5), abs=0.6)
    assert blue.area_px == pytest.approx(39 * 49, abs=5)


def test_single_pixel_with_zero_min_area_does_not_crash():
    cfg = PipelineConfig.from_yaml(CONFIG)
    d = {"segmentation": {
        "blue": {"min_area_px": 0, "ranges": [{"lower": [100, 120, 70], "upper": [130, 255, 255]}]},
        "red": {"min_area_px": 0, "ranges": [{"lower": [0, 120, 70], "upper": [10, 255, 255]}]}}}
    img = canvas()
    img[30, 40] = bgr_from_hsv(120)
    blue = BaselineHsvPipeline.from_dict(d).process(img).get(CueColor.BLUE)
    assert blue.detected and blue.centroid_px == pytest.approx((40, 30))


# ------------------------------------------------------------ configurability
def test_thresholds_are_configurable():
    img = canvas()
    img[20:50, 20:50] = bgr_from_hsv(120)
    assert BaselineHsvPipeline.from_yaml(CONFIG).process(img).get(CueColor.BLUE).detected

    cfg = PipelineConfig.from_yaml(CONFIG)
    d = {"segmentation": {
        "blue": {"min_area_px": 50, "ranges": [{"lower": [90, 120, 70], "upper": [100, 255, 255]}]},
        "red": {"min_area_px": 50, "ranges": [{"lower": [0, 120, 70], "upper": [10, 255, 255]}]}}}
    assert not BaselineHsvPipeline.from_dict(d).process(img).get(CueColor.BLUE).detected


def test_min_area_is_configurable():
    img = canvas()
    img[20:50, 20:50] = bgr_from_hsv(120)    # contour area 841
    base = {"segmentation": {
        "blue": {"min_area_px": 900, "ranges": [{"lower": [100, 120, 70], "upper": [130, 255, 255]}]},
        "red": {"min_area_px": 50, "ranges": [{"lower": [0, 120, 70], "upper": [10, 255, 255]}]}}}
    assert not BaselineHsvPipeline.from_dict(base).process(img).get(CueColor.BLUE).detected


def test_yaml_baseline_contents():
    cfg = PipelineConfig.from_yaml(CONFIG)
    assert len(cfg.segmentation[CueColor.RED].ranges) == 2
    assert len(cfg.segmentation[CueColor.BLUE].ranges) == 1
    assert cfg.preprocessing == ()


# ------------------------------------------------------- validation / errors
def test_config_must_match_baseline_scope():
    good = {"segmentation": {
        "blue": {"ranges": [{"lower": [100, 120, 70], "upper": [130, 255, 255]}]},
        "red": {"ranges": [{"lower": [0, 120, 70], "upper": [10, 255, 255]}]}}}
    BaselineHsvPipeline.from_dict(good)
    only_blue = {"segmentation": {"blue": good["segmentation"]["blue"]}}
    with pytest.raises(ConfigError):
        BaselineHsvPipeline.from_dict(only_blue)
    with_pre = dict(good, preprocessing=[{"name": "identity"}])
    with pytest.raises(ConfigError):
        BaselineHsvPipeline.from_dict(with_pre)


def test_yaml_errors(tmp_path):
    with pytest.raises(ConfigError):
        PipelineConfig.from_yaml(tmp_path / "missing.yaml")
    (tmp_path / "bad.yaml").write_text("a: [unclosed")
    with pytest.raises(ConfigError):
        PipelineConfig.from_yaml(tmp_path / "bad.yaml")
    (tmp_path / "list.yaml").write_text("- 1\n- 2\n")
    with pytest.raises(ConfigError):
        PipelineConfig.from_yaml(tmp_path / "list.yaml")


@pytest.mark.parametrize("bad", [None, np.zeros((10, 10), np.uint8), np.zeros((10, 10, 3), np.float32)])
def test_invalid_images_rejected(pipeline, bad):
    with pytest.raises(InvalidImageError):
        pipeline.process(bad)
