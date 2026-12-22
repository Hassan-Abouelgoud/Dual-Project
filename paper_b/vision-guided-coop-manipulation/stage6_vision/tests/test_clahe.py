from pathlib import Path

import cv2
import numpy as np
import pytest

from stage6_vision import (
    BaselineHsvPipeline,
    ConfigError,
    CueColor,
    InvalidImageError,
    PipelineConfig,
    VisionPipeline,
    build_pipeline,
)

from stage6_vision.preprocessing import CLAHEPreprocessor


CONFIGS = Path(__file__).resolve().parents[1] / "configs"


@pytest.mark.parametrize("channel", ["hsv_v", "lab_l"])
def test_clahe_preserves_dimensions_and_dtype(channel):

    image = np.random.default_rng(42).integers(
        0, 256, (120, 160, 3), dtype=np.uint8
    )

    original = image.copy()

    preprocessor = CLAHEPreprocessor(channel=channel)

    output = preprocessor.apply(image)

    assert output.shape == image.shape
    assert output.dtype == np.uint8

    np.testing.assert_array_equal(image, original)


@pytest.mark.parametrize(
    "channel, conversion_in, conversion_out, channel_index",
    [
        ("hsv_v", cv2.COLOR_BGR2HSV, cv2.COLOR_HSV2BGR, 2),
        ("lab_l", cv2.COLOR_BGR2Lab, cv2.COLOR_Lab2BGR, 0),
    ],
)
def test_clahe_matches_opencv_reference(
    channel,
    conversion_in,
    conversion_out,
    channel_index,
):

    image = np.random.default_rng(42).integers(
        0, 256, (120, 160, 3), dtype=np.uint8
    )

    converted = cv2.cvtColor(image, conversion_in)
    channels = list(cv2.split(converted))

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8),
    )

    channels[channel_index] = clahe.apply(
        channels[channel_index]
    )

    expected = cv2.cvtColor(
        cv2.merge(channels),
        conversion_out,
    )

    actual = CLAHEPreprocessor(
        channel=channel
    ).apply(image)

    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize(
    "params",
    [
        {"clip_limit": 0},
        {"clip_limit": -2},
        {"clip_limit": float("nan")},
        {"clip_limit": float("inf")},
        {"clip_limit": True},
        {"tile_grid_size": [0, 8]},
        {"tile_grid_size": [8, -1]},
        {"tile_grid_size": [8]},
        {"tile_grid_size": [2.5, 8]},
        {"channel": "invalid"},
    ],
)
def test_invalid_clahe_parameters(params):

    with pytest.raises(ConfigError):

        CLAHEPreprocessor(**params)


@pytest.mark.parametrize(
    "image",
    [
        None,
        np.zeros((100, 100), dtype=np.uint8),
        np.zeros((100, 100, 3), dtype=np.float32),
        np.zeros((0, 100, 3), dtype=np.uint8),
    ],
)
def test_invalid_clahe_input(image):

    preprocessor = CLAHEPreprocessor()

    with pytest.raises(InvalidImageError):

        preprocessor.apply(image)


def test_clahe_configuration_is_independent():

    baseline = PipelineConfig.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    experiment = PipelineConfig.from_yaml(
        CONFIGS / "clahe_hsv_v.yaml"
    )

    assert baseline.preprocessing == ()

    assert experiment.segmentation == baseline.segmentation

    assert len(experiment.preprocessing) == 1

    assert experiment.preprocessing[0].name == "clahe"


def test_clahe_pipeline_execution(blue_red_image):

    config = PipelineConfig.from_yaml(
        CONFIGS / "clahe_hsv_v.yaml"
    )

    pipeline = build_pipeline(config)

    assert isinstance(pipeline, VisionPipeline)

    result = pipeline.process(blue_red_image)

    assert result.image_shape == blue_red_image.shape[:2]

    assert np.isfinite(result.preprocessing_time_s)
    assert np.isfinite(result.total_time_s)

    assert result.total_time_s >= result.preprocessing_time_s >= 0

    assert result.get(CueColor.BLUE).detected
    assert result.get(CueColor.RED).detected

    for color in CueColor:

        detection = result.get(color)

        assert detection.mask.shape == blue_red_image.shape[:2]
        assert detection.mask.dtype == np.uint8

        assert set(np.unique(detection.mask)) <= {0, 255}


def test_clahe_preserves_baseline_segmentation(blue_red_image):

    baseline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    corrected = CLAHEPreprocessor(
        clip_limit=2.0,
        tile_grid_size=(8, 8),
        channel="hsv_v",
    ).apply(blue_red_image)

    expected = baseline.process(corrected)

    config = PipelineConfig.from_yaml(
        CONFIGS / "clahe_hsv_v.yaml"
    )

    actual = build_pipeline(config).process(blue_red_image)

    for color in CueColor:

        actual_detection = actual.get(color)
        expected_detection = expected.get(color)

        np.testing.assert_array_equal(
            actual_detection.mask,
            expected_detection.mask,
        )

        assert (
            actual_detection.detected
            == expected_detection.detected
        )

        assert (
            actual_detection.centroid_px
            == expected_detection.centroid_px
        )

        assert (
            actual_detection.area_px
            == expected_detection.area_px
        )