from dataclasses import replace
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
    StepConfig,
    VisionPipeline,
    build_pipeline,
)

from stage6_vision.segmentation.mask_stats import (
    largest_contour_stats,
)


CONFIGS = Path(__file__).resolve().parents[1] / "configs"


@pytest.fixture
def config():

    return PipelineConfig.from_yaml(
        CONFIGS / "morphological_opening.yaml"
    )


@pytest.fixture
def pipeline(config):

    return build_pipeline(config)


@pytest.fixture
def baseline():

    return BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )


def test_opening_configuration(config):

    baseline_config = PipelineConfig.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    assert config.preprocessing == ()

    for color in CueColor:

        current = config.segmentation[color]

        original = baseline_config.segmentation[color]

        assert current.method == "hsv_opening"

        assert current.opening_kernel_size in (3, 5, 7)

        assert current.ranges == original.ranges

        assert current.min_area_px == original.min_area_px


def test_pipeline_interface(pipeline):

    assert isinstance(
        pipeline,
        VisionPipeline,
    )


def test_isolated_noise_removal(
    pipeline,
    baseline,
    blue_red_image,
):

    image = blue_red_image.copy()

    # Add isolated blue and red noise.
    image[5, 5] = (255, 0, 0)

    image[5, 150] = (0, 0, 255)

    original = baseline.process(image)

    result = pipeline.process(image)

    assert original.get(
        CueColor.BLUE
    ).mask[5, 5] == 255

    assert original.get(
        CueColor.RED
    ).mask[5, 150] == 255

    assert result.get(
        CueColor.BLUE
    ).mask[5, 5] == 0

    assert result.get(
        CueColor.RED
    ).mask[5, 150] == 0

    assert result.get(CueColor.BLUE).detected

    assert result.get(CueColor.RED).detected


@pytest.mark.parametrize(
    "kernel_size",
    [3, 5, 7],
)
def test_opening_matches_opencv(
    config,
    baseline,
    blue_red_image,
    kernel_size,
):

    modified = replace(
        config,
        segmentation={
            color: replace(
                seg,
                opening_kernel_size=kernel_size,
            )
            for color, seg
            in config.segmentation.items()
        },
    )

    pipeline = build_pipeline(modified)

    original = baseline.process(
        blue_red_image
    )

    actual = pipeline.process(
        blue_red_image
    )

    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (kernel_size, kernel_size),
    )

    for color in CueColor:

        original_mask = original.get(color).mask

        expected = cv2.morphologyEx(
            original_mask,
            cv2.MORPH_OPEN,
            kernel,
            iterations=1,
        )

        detection = actual.get(color)

        np.testing.assert_array_equal(
            detection.mask,
            expected,
        )

        assert detection.detected

        assert detection.mask.shape == (
            blue_red_image.shape[:2]
        )

        assert detection.mask.dtype == np.uint8

        assert set(
            np.unique(detection.mask)
        ) <= {0, 255}


def test_independent_kernel_sizes(
    config,
    baseline,
    blue_red_image,
):

    segmentation = dict(
        config.segmentation
    )

    segmentation[CueColor.BLUE] = replace(
        segmentation[CueColor.BLUE],
        opening_kernel_size=3,
    )

    segmentation[CueColor.RED] = replace(
        segmentation[CueColor.RED],
        opening_kernel_size=7,
    )

    modified = replace(
        config,
        segmentation=segmentation,
    )

    original = baseline.process(
        blue_red_image
    )

    actual = build_pipeline(modified).process(
        blue_red_image
    )

    for color, size in [
        (CueColor.BLUE, 3),
        (CueColor.RED, 7),
    ]:

        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (size, size),
        )

        expected = cv2.morphologyEx(
            original.get(color).mask,
            cv2.MORPH_OPEN,
            kernel,
        )

        np.testing.assert_array_equal(
            actual.get(color).mask,
            expected,
        )


def test_preserve_blue_stripe_and_red_rim(pipeline):

    image = np.zeros(
        (120, 160, 3),
        dtype=np.uint8,
    )

    # Blue stripe, five pixels thick.
    image[25:30, 10:70] = (255, 0, 0)

    # Red rim.
    cv2.circle(
        image,
        (110, 80),
        22,
        (0, 0, 255),
        thickness=6,
    )

    result = pipeline.process(image)

    blue = result.get(CueColor.BLUE)

    red = result.get(CueColor.RED)

    assert blue.detected

    assert red.detected

    assert blue.centroid_px == pytest.approx(
        (39.5, 27.0),
        abs=0.1,
    )

    assert red.centroid_px == pytest.approx(
        (110.0, 80.0),
        abs=0.5,
    )

    # The hole inside the red rim must remain empty.
    assert red.mask[80, 110] == 0

    # A valid pixel on the red rim must remain present.
    assert red.mask[80, 132] == 255


def test_statistics_use_opened_mask(
    pipeline,
    blue_red_image,
):

    result = pipeline.process(
        blue_red_image
    )

    for detection in result.detections.values():

        area, centroid, _ = largest_contour_stats(
            detection.mask
        )

        assert detection.area_px == area

        assert detection.centroid_px == centroid


def test_opening_does_not_add_foreground(
    pipeline,
    baseline,
    blue_red_image,
):

    original = baseline.process(
        blue_red_image
    )

    result = pipeline.process(
        blue_red_image
    )

    for color in CueColor:

        original_mask = original.get(color).mask

        opened_mask = result.get(color).mask

        added_pixels = (
            (opened_mask == 255)
            & (original_mask == 0)
        )

        assert not np.any(added_pixels)


def test_very_thin_cue_limitation(
    config,
    baseline,
):

    image = np.zeros(
        (120, 160, 3),
        dtype=np.uint8,
    )

    # Two-pixel-wide stripe.
    image[35:37, 30:130] = (255, 0, 0)

    original = baseline.process(image)

    assert original.get(CueColor.BLUE).detected

    segmentation = dict(config.segmentation)

    segmentation[CueColor.BLUE] = replace(
        segmentation[CueColor.BLUE],
        opening_kernel_size=3,
    )

    modified = replace(
        config,
        segmentation=segmentation,
    )

    result = build_pipeline(modified).process(image)

    # Opening may remove a cue thinner than its kernel.
    assert not result.get(CueColor.BLUE).detected


def test_missing_detections(
    pipeline,
    blank,
):

    result = pipeline.process(blank)

    for detection in result.detections.values():

        assert not detection.detected

        assert detection.centroid_px is None

        assert detection.area_px == 0

        assert not detection.mask.any()


def test_processing_time_and_metadata(
    pipeline,
    blue_red_image,
):

    result = pipeline.process(
        blue_red_image,
        frame_id="opening_test",
        timestamp_s=1.5,
    )

    assert result.image_shape == (
        blue_red_image.shape[:2]
    )

    assert result.frame_id == "opening_test"

    assert result.timestamp_s == 1.5

    assert np.isfinite(result.total_time_s)

    assert (
        result.total_time_s
        >= result.preprocessing_time_s
        >= 0
    )

    for detection in result.detections.values():

        assert np.isfinite(
            detection.processing_time_s
        )

        assert detection.processing_time_s >= 0


@pytest.mark.parametrize(
    "kernel_size",
    [
        1,
        2,
        4,
        6,
        8,
        9,
        3.0,
        None,
        True,
        "3",
    ],
)
def test_invalid_kernel_sizes(
    config,
    kernel_size,
):

    with pytest.raises(ConfigError):

        replace(
            config.segmentation[CueColor.BLUE],
            opening_kernel_size=kernel_size,
        )


@pytest.mark.parametrize(
    "image",
    [
        None,
        np.zeros(
            (100, 100),
            dtype=np.uint8,
        ),
        np.zeros(
            (100, 100, 3),
            dtype=np.float32,
        ),
    ],
)
def test_invalid_input(
    pipeline,
    image,
):

    with pytest.raises(InvalidImageError):

        pipeline.process(image)


def test_opening_cannot_be_combined(config):

    modified = replace(
        config,
        preprocessing=(
            StepConfig(
                name="gaussian_blur",
                params={"kernel_size": 3},
            ),
        ),
    )

    with pytest.raises(ConfigError):

        build_pipeline(modified)


def test_opening_cannot_mix_with_hsv(config):

    baseline_config = PipelineConfig.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    segmentation = dict(
        config.segmentation
    )

    segmentation[CueColor.RED] = (
        baseline_config.segmentation[CueColor.RED]
    )

    modified = replace(
        config,
        segmentation=segmentation,
    )

    with pytest.raises(ConfigError):

        build_pipeline(modified)


def test_baseline_has_no_regression(
    baseline,
    blue_red_image,
):

    result = baseline.process(
        blue_red_image
    )

    assert result.get(CueColor.BLUE).detected

    assert result.get(CueColor.RED).detected

    assert result.get(CueColor.BLUE).area_px == 841

    assert result.get(CueColor.RED).area_px == 841