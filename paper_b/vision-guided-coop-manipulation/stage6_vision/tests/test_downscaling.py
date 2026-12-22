from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from stage6_vision import (
    BaselineHsvPipeline,
    ConfigError,
    CueColor,
    DownscalingPipeline,
    InvalidImageError,
    PipelineConfig,
    StepConfig,
    VisionPipeline,
    build_pipeline,
)


CONFIGS = Path(__file__).resolve().parents[1] / "configs"


@pytest.fixture
def config():

    return PipelineConfig.from_yaml(
        CONFIGS / "downscaling.yaml"
    )


def test_downscaling_configuration(config):

    baseline = PipelineConfig.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    assert config.segmentation == baseline.segmentation

    assert len(config.preprocessing) == 1

    assert config.preprocessing[0].name == "downscale"

    assert config.preprocessing[0].params["scale"] == 0.5


def test_downscaling_factory(config):

    pipeline = build_pipeline(config)

    assert isinstance(pipeline, VisionPipeline)

    assert isinstance(pipeline, DownscalingPipeline)


def test_centroid_and_area_scaling(config):

    image = np.zeros(
        (720, 1280, 3),
        dtype=np.uint8,
    )

    # Blue rectangle.
    image[100:180, 200:280] = (255, 0, 0)

    # Red rectangle.
    image[400:460, 600:700] = (0, 0, 255)

    original = image.copy()

    pipeline = build_pipeline(config)

    result = pipeline.process(image)

    blue = result.get(CueColor.BLUE)
    red = result.get(CueColor.RED)

    assert blue.detected
    assert red.detected

    # Centroids in original-image coordinates.
    assert blue.centroid_px == pytest.approx(
        (239.5, 139.5)
    )

    assert red.centroid_px == pytest.approx(
        (649.5, 429.5)
    )

    # Contour area in resized image multiplied by 4.
    assert blue.area_px == 39 * 39 * 4

    assert red.area_px == 29 * 49 * 4

    assert result.image_shape == (720, 1280)

    np.testing.assert_array_equal(image, original)


def test_original_resolution_masks(config, blue_red_image):

    pipeline = build_pipeline(config)

    result = pipeline.process(blue_red_image)

    for color in CueColor:

        mask = result.get(color).mask

        assert mask.shape == blue_red_image.shape[:2]

        assert mask.dtype == np.uint8

        assert set(np.unique(mask)) <= {0, 255}


def test_odd_image_dimensions(config):

    image = np.zeros(
        (121, 161, 3),
        dtype=np.uint8,
    )

    image[20:80, 40:100] = (255, 0, 0)

    resized_w = round(161 * 0.5)
    resized_h = round(121 * 0.5)

    resized = cv2.resize(
        image,
        (resized_w, resized_h),
        interpolation=cv2.INTER_AREA,
    )

    baseline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    small_result = baseline.process(resized)

    pipeline = build_pipeline(config)

    original_result = pipeline.process(image)

    small_blue = small_result.get(CueColor.BLUE)
    original_blue = original_result.get(CueColor.BLUE)

    factor_x = 161 / resized_w
    factor_y = 121 / resized_h

    x, y = small_blue.centroid_px

    expected_centroid = (
        (x + 0.5) * factor_x - 0.5,
        (y + 0.5) * factor_y - 0.5,
    )

    expected_area = round(
        small_blue.area_px * factor_x * factor_y
    )

    assert original_blue.centroid_px == pytest.approx(
        expected_centroid
    )

    assert original_blue.area_px == expected_area


def test_minimum_area_uses_original_units(config):

    image = np.zeros(
        (40, 40, 3),
        dtype=np.uint8,
    )

    image[2:12, 2:12] = (255, 0, 0)
    image[20:28, 20:28] = (0, 0, 255)

    result = build_pipeline(config).process(image)

    blue = result.get(CueColor.BLUE)
    red = result.get(CueColor.RED)

    assert blue.area_px == 64
    assert blue.detected

    assert red.area_px == 36
    assert not red.detected
    assert red.centroid_px is None


def test_no_detection(config, blank):

    pipeline = build_pipeline(config)

    result = pipeline.process(blank)

    for detection in result.detections.values():

        assert not detection.detected

        assert detection.centroid_px is None

        assert detection.area_px == 0

        assert not detection.mask.any()


def test_processing_time_and_metadata(config, blue_red_image):

    pipeline = build_pipeline(config)

    result = pipeline.process(
        blue_red_image,
        frame_id="frame_001",
        timestamp_s=1.5,
    )

    assert np.isfinite(result.preprocessing_time_s)

    assert np.isfinite(result.total_time_s)

    assert result.total_time_s >= result.preprocessing_time_s >= 0

    assert result.frame_id == "frame_001"

    assert result.timestamp_s == 1.5


def test_scale_one_matches_baseline(config, blue_red_image):

    identity_config = replace(
        config,
        preprocessing=(
            StepConfig(
                name="downscale",
                params={"scale": 1.0},
            ),
        ),
    )

    experiment = build_pipeline(
        identity_config
    ).process(blue_red_image)

    baseline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    ).process(blue_red_image)

    for color in CueColor:

        actual = experiment.get(color)
        expected = baseline.get(color)

        assert actual.detected == expected.detected

        assert actual.centroid_px == expected.centroid_px

        assert actual.area_px == expected.area_px

        np.testing.assert_array_equal(
            actual.mask,
            expected.mask,
        )


@pytest.mark.parametrize(
    "scale",
    [
        0,
        -0.5,
        1.5,
        True,
        "0.5",
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_scale(config, scale):

    invalid_config = replace(
        config,
        preprocessing=(
            StepConfig(
                name="downscale",
                params={"scale": scale},
            ),
        ),
    )

    with pytest.raises(ConfigError):

        build_pipeline(invalid_config)


@pytest.mark.parametrize(
    "image",
    [
        None,
        np.zeros((100, 100), dtype=np.uint8),
        np.zeros((100, 100, 3), dtype=np.float32),
    ],
)
def test_invalid_input(config, image):

    pipeline = build_pipeline(config)

    with pytest.raises(InvalidImageError):

        pipeline.process(image)


def test_downscaling_cannot_be_combined(config):

    combined_config = replace(
        config,
        preprocessing=(
            StepConfig(
                name="downscale",
                params={"scale": 0.5},
            ),
            StepConfig(
                name="gaussian_blur",
                params={"kernel_size": 3},
            ),
        ),
    )

    with pytest.raises(ConfigError):

        build_pipeline(combined_config)