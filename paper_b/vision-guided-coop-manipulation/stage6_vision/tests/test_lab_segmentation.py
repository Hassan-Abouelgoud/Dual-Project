from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from stage6_vision import (
    BaselineHsvPipeline,
    ConfigError,
    CueColor,
    HsvRange,
    InvalidImageError,
    LabRange,
    PipelineConfig,
    StepConfig,
    VisionPipeline,
    build_pipeline,
)


CONFIGS = Path(__file__).resolve().parents[1] / "configs"


@pytest.fixture
def config():

    return PipelineConfig.from_yaml(
        CONFIGS / "lab_threshold.yaml"
    )


@pytest.fixture
def pipeline(config):

    return build_pipeline(config)


def test_lab_configuration(config):

    assert config.preprocessing == ()

    assert set(config.segmentation) == {
        CueColor.BLUE,
        CueColor.RED,
    }

    for seg_config in config.segmentation.values():

        assert seg_config.method == "lab_threshold"

        assert all(
            isinstance(r, LabRange)
            for r in seg_config.ranges
        )


def test_lab_pipeline_interface(pipeline):

    assert isinstance(pipeline, VisionPipeline)


def test_blue_and_red_detection(pipeline, blue_red_image):

    original = blue_red_image.copy()

    result = pipeline.process(blue_red_image)

    blue = result.get(CueColor.BLUE)
    red = result.get(CueColor.RED)

    assert blue.detected
    assert red.detected

    assert blue.centroid_px == pytest.approx(
        (34.5, 34.5)
    )

    assert red.centroid_px == pytest.approx(
        (114.5, 74.5)
    )

    assert blue.area_px == 841
    assert red.area_px == 841

    np.testing.assert_array_equal(
        blue_red_image,
        original,
    )


def test_separate_blue_detection(pipeline, blank):

    blank[20:50, 20:50] = (255, 0, 0)

    result = pipeline.process(blank)

    assert result.get(CueColor.BLUE).detected

    assert not result.get(CueColor.RED).detected


def test_separate_red_detection(pipeline, blank):

    blank[20:50, 20:50] = (0, 0, 255)

    result = pipeline.process(blank)

    assert result.get(CueColor.RED).detected

    assert not result.get(CueColor.BLUE).detected


def test_binary_masks(pipeline, blue_red_image):

    result = pipeline.process(blue_red_image)

    blue_mask = result.get(CueColor.BLUE).mask
    red_mask = result.get(CueColor.RED).mask

    for mask in (blue_mask, red_mask):

        assert mask.shape == blue_red_image.shape[:2]

        assert mask.dtype == np.uint8

        assert set(np.unique(mask)) <= {0, 255}

    assert blue_mask[30, 30] == 255
    assert red_mask[30, 30] == 0

    assert red_mask[75, 115] == 255
    assert blue_mask[75, 115] == 0


def test_missing_detections(pipeline, blank):

    result = pipeline.process(blank)

    for detection in result.detections.values():

        assert not detection.detected

        assert detection.centroid_px is None

        assert detection.area_px == 0

        assert not detection.mask.any()


def test_neutral_background(pipeline):

    image = np.full(
        (120, 160, 3),
        128,
        dtype=np.uint8,
    )

    result = pipeline.process(image)

    assert not result.get(CueColor.BLUE).detected

    assert not result.get(CueColor.RED).detected


def test_lab_masks_match_opencv(
    pipeline,
    config,
    blue_red_image,
):

    lab = cv2.cvtColor(
        blue_red_image,
        cv2.COLOR_BGR2Lab,
    )

    result = pipeline.process(blue_red_image)

    for color in CueColor:

        expected = np.zeros(
            blue_red_image.shape[:2],
            dtype=np.uint8,
        )

        for lab_range in config.segmentation[color].ranges:

            lower = np.array(
                lab_range.lower,
                dtype=np.uint8,
            )

            upper = np.array(
                lab_range.upper,
                dtype=np.uint8,
            )

            current_mask = cv2.inRange(
                lab,
                lower,
                upper,
            )

            expected = cv2.bitwise_or(
                expected,
                current_mask,
            )

        np.testing.assert_array_equal(
            result.get(color).mask,
            expected,
        )


def test_thresholds_are_configurable(
    config,
    blue_red_image,
):

    segmentation = dict(config.segmentation)

    segmentation[CueColor.BLUE] = replace(
        segmentation[CueColor.BLUE],
        ranges=(
            LabRange(
                lower=(0, 0, 0),
                upper=(255, 100, 255),
            ),
        ),
    )

    modified_config = replace(
        config,
        segmentation=segmentation,
    )

    pipeline = build_pipeline(modified_config)

    result = pipeline.process(blue_red_image)

    assert not result.get(CueColor.BLUE).detected

    assert result.get(CueColor.RED).detected


def test_processing_time(pipeline, blue_red_image):

    result = pipeline.process(
        blue_red_image,
        frame_id="lab_test",
        timestamp_s=1.5,
    )

    assert result.image_shape == blue_red_image.shape[:2]

    assert np.isfinite(result.total_time_s)

    assert result.total_time_s >= result.preprocessing_time_s >= 0

    assert result.frame_id == "lab_test"

    assert result.timestamp_s == 1.5

    for detection in result.detections.values():

        assert np.isfinite(detection.processing_time_s)

        assert detection.processing_time_s >= 0


def test_lab_full_channel_ranges():

    lab_range = LabRange(
        lower=(200, 180, 180),
        upper=(255, 255, 255),
    )

    assert lab_range.lower[0] == 200


@pytest.mark.parametrize(
    "lower, upper",
    [
        ((-1, 0, 0), (255, 255, 255)),
        ((0, 0, 0), (256, 255, 255)),
        ((100, 0, 0), (50, 255, 255)),
        ((0, 0), (255, 255, 255)),
        ((0.5, 0, 0), (255, 255, 255)),
        ((True, 0, 0), (255, 255, 255)),
    ],
)
def test_invalid_lab_ranges(lower, upper):

    with pytest.raises(ConfigError):

        LabRange(lower, upper)


@pytest.mark.parametrize(
    "image",
    [
        None,
        np.zeros((100, 100), dtype=np.uint8),
        np.zeros((100, 100, 3), dtype=np.float32),
    ],
)
def test_invalid_images(pipeline, image):

    with pytest.raises(InvalidImageError):

        pipeline.process(image)


def test_lab_cannot_be_combined_with_preprocessing(config):

    combined_config = replace(
        config,
        preprocessing=(
            StepConfig(
                name="gaussian_blur",
                params={"kernel_size": 3},
            ),
        ),
    )

    with pytest.raises(ConfigError):

        build_pipeline(combined_config)


def test_lab_cannot_mix_with_hsv(config):

    baseline = PipelineConfig.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    segmentation = dict(config.segmentation)

    segmentation[CueColor.RED] = (
        baseline.segmentation[CueColor.RED]
    )

    mixed_config = replace(
        config,
        segmentation=segmentation,
    )

    with pytest.raises(ConfigError):

        build_pipeline(mixed_config)


def test_original_hsv_limits_are_preserved():

    with pytest.raises(ConfigError):

        HsvRange(
            lower=(180, 0, 0),
            upper=(200, 255, 255),
        )


def test_original_baseline_still_executes(blue_red_image):

    pipeline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    result = pipeline.process(blue_red_image)

    assert result.get(CueColor.BLUE).detected

    assert result.get(CueColor.RED).detected