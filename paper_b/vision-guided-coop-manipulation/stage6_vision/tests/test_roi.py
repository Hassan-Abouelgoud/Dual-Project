from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from stage6_vision import (
    BaselineHsvPipeline,
    ConfigError,
    CueColor,
    InvalidImageError,
    PipelineConfig,
    ROIConfig,
    ROIHsvPipeline,
    StepConfig,
    VisionPipeline,
    build_pipeline,
)


CONFIGS = Path(__file__).resolve().parents[1] / "configs"


BLUE = CueColor.BLUE

RED = CueColor.RED


@pytest.fixture
def config():

    loaded = PipelineConfig.from_yaml(
        CONFIGS / "roi.yaml"
    )

    # Fixed dimensions for reproducible synthetic tests.
    return replace(
        loaded,
        roi=ROIConfig(
            blue_width_fraction=0.5,
            blue_height_fraction=0.5,
            red_width_fraction=0.5,
            red_height_fraction=0.5,
        ),
    )


@pytest.fixture
def pipeline(config):

    return build_pipeline(config)


def make_frame(
    blue_x=10,
    red_x=100,
    height=120,
    width=160,
):

    image = np.zeros(
        (height, width, 3),
        dtype=np.uint8,
    )

    if blue_x is not None:

        image[
            20:40,
            blue_x:blue_x + 20,
        ] = (255, 0, 0)

    if red_x is not None:

        image[
            60:80,
            red_x:red_x + 20,
        ] = (0, 0, 255)

    return image


def test_roi_configuration():

    config = PipelineConfig.from_yaml(
        CONFIGS / "roi.yaml"
    )

    baseline = PipelineConfig.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    assert config.preprocessing == ()

    assert config.segmentation == baseline.segmentation

    assert baseline.roi is None

    assert isinstance(config.roi, ROIConfig)


def test_pipeline_interface(pipeline):

    assert isinstance(
        pipeline,
        VisionPipeline,
    )

    assert isinstance(
        pipeline,
        ROIHsvPipeline,
    )


def test_first_frame_uses_full_detection(pipeline):

    result, profile = pipeline.process_with_profile(
        make_frame()
    )

    assert profile.search_modes[BLUE] == "full_frame"

    assert profile.search_modes[RED] == "full_frame"

    assert result.get(BLUE).detected

    assert result.get(RED).detected


def test_roi_search_and_coordinate_restoration(pipeline):

    pipeline.process(make_frame())

    result, profile = pipeline.process_with_profile(
        make_frame(
            blue_x=20,
            red_x=105,
        )
    )

    assert profile.search_modes[BLUE] == "roi"

    assert profile.search_modes[RED] == "roi"

    blue = result.get(BLUE)

    red = result.get(RED)

    assert blue.centroid_px == pytest.approx(
        (29.5, 29.5)
    )

    assert red.centroid_px == pytest.approx(
        (114.5, 69.5)
    )

    assert blue.area_px == 361

    assert red.area_px == 361

    assert blue.area_ratio == pytest.approx(
        361 / (120 * 160)
    )

    for detection in (blue, red):

        assert detection.mask.shape == (120, 160)

        assert detection.mask.dtype == np.uint8

        assert set(
            np.unique(detection.mask)
        ) <= {0, 255}


def test_roi_updates_using_latest_detection(pipeline):

    pipeline.process(
        make_frame(blue_x=10)
    )

    _, second = pipeline.process_with_profile(
        make_frame(blue_x=40)
    )

    result, third = pipeline.process_with_profile(
        make_frame(blue_x=65)
    )

    assert second.search_modes[BLUE] == "roi"

    assert third.search_modes[BLUE] == "roi"

    assert (
        second.attempted_rois[BLUE]
        != third.attempted_rois[BLUE]
    )

    assert result.get(BLUE).centroid_px == pytest.approx(
        (74.5, 29.5)
    )


def test_target_moves_outside_roi(pipeline):

    pipeline.process(
        make_frame(
            blue_x=10,
            red_x=100,
        )
    )

    result, profile = pipeline.process_with_profile(
        make_frame(
            blue_x=130,
            red_x=100,
        )
    )

    # Blue moved outside the previous search window.
    assert profile.search_modes[BLUE] == "fallback"

    assert (
        profile.fallback_reasons[BLUE]
        == "not_detected"
    )

    # Red remains independently tracked.
    assert profile.search_modes[RED] == "roi"

    assert result.get(BLUE).detected

    assert result.get(BLUE).centroid_px == pytest.approx(
        (139.5, 29.5)
    )


def test_recovered_detection_updates_roi(pipeline):

    pipeline.process(
        make_frame(blue_x=10)
    )

    pipeline.process(
        make_frame(blue_x=130)
    )

    result, profile = pipeline.process_with_profile(
        make_frame(blue_x=125)
    )

    assert profile.search_modes[BLUE] == "roi"

    assert result.get(BLUE).centroid_px == pytest.approx(
        (134.5, 29.5)
    )


def test_target_loss_clears_stale_detection(pipeline):

    pipeline.process(
        make_frame()
    )

    result, profile = pipeline.process_with_profile(
        make_frame(
            blue_x=None,
            red_x=None,
        )
    )

    for color in CueColor:

        detection = result.get(color)

        assert profile.search_modes[color] == "fallback"

        assert not detection.detected

        assert detection.centroid_px is None

        assert detection.area_px == 0

        assert not detection.mask.any()

    # Next frame must not search near the lost coordinates.
    _, next_profile = pipeline.process_with_profile(
        make_frame(
            blue_x=None,
            red_x=None,
        )
    )

    assert next_profile.search_modes[BLUE] == "full_frame"

    assert next_profile.search_modes[RED] == "full_frame"


def test_recovery_after_missing_frames(pipeline):

    pipeline.process(
        make_frame()
    )

    pipeline.process(
        make_frame(
            blue_x=None,
            red_x=None,
        )
    )

    result, profile = pipeline.process_with_profile(
        make_frame(
            blue_x=130,
            red_x=30,
        )
    )

    assert profile.search_modes[BLUE] == "full_frame"

    assert profile.search_modes[RED] == "full_frame"

    assert result.get(BLUE).detected

    assert result.get(RED).detected


def test_boundary_touch_triggers_fallback(pipeline):

    pipeline.process(
        make_frame(blue_x=50)
    )

    # The next blue stripe crosses the internal ROI boundary.
    result, profile = pipeline.process_with_profile(
        make_frame(blue_x=90)
    )

    assert profile.search_modes[BLUE] == "fallback"

    assert (
        profile.fallback_reasons[BLUE]
        == "roi_boundary"
    )

    # The complete contour must be returned, not the clipped one.
    assert result.get(BLUE).area_px == 361

    assert result.get(BLUE).centroid_px == pytest.approx(
        (99.5, 29.5)
    )


def test_reset_starts_new_trial(pipeline):

    pipeline.process(
        make_frame()
    )

    _, tracked_profile = pipeline.process_with_profile(
        make_frame()
    )

    assert tracked_profile.search_modes[BLUE] == "roi"

    pipeline.reset()

    _, reset_profile = pipeline.process_with_profile(
        make_frame()
    )

    assert reset_profile.search_modes[BLUE] == "full_frame"

    assert reset_profile.search_modes[RED] == "full_frame"


def test_separate_pipeline_instances(config):

    first = build_pipeline(config)

    second = build_pipeline(config)

    first.process(
        make_frame()
    )

    _, profile = second.process_with_profile(
        make_frame()
    )

    assert profile.search_modes[BLUE] == "full_frame"

    assert profile.search_modes[RED] == "full_frame"


def test_resolution_change_resets_roi(pipeline):

    pipeline.process(
        make_frame()
    )

    result, profile = pipeline.process_with_profile(
        make_frame(
            height=200,
            width=300,
        )
    )

    assert result.image_shape == (200, 300)

    assert profile.search_modes[BLUE] == "full_frame"

    assert profile.search_modes[RED] == "full_frame"


def test_invalid_frame_clears_tracking_state(pipeline):

    pipeline.process(
        make_frame()
    )

    with pytest.raises(InvalidImageError):

        pipeline.process(None)

    _, profile = pipeline.process_with_profile(
        make_frame()
    )

    assert profile.search_modes[BLUE] == "full_frame"

    assert profile.search_modes[RED] == "full_frame"


def test_roi_matches_baseline_when_cues_are_inside_roi(
    pipeline,
):

    baseline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    pipeline.process(
        make_frame()
    )

    image = make_frame(
        blue_x=15,
        red_x=105,
    )

    expected = baseline.process(image)

    actual = pipeline.process(image)

    for color in CueColor:

        baseline_detection = expected.get(color)

        roi_detection = actual.get(color)

        assert (
            roi_detection.centroid_px
            == baseline_detection.centroid_px
        )

        assert (
            roi_detection.area_px
            == baseline_detection.area_px
        )

        np.testing.assert_array_equal(
            roi_detection.mask,
            baseline_detection.mask,
        )


def test_processing_time_and_metadata(pipeline):

    pipeline.process(
        make_frame()
    )

    result, _ = pipeline.process_with_profile(
        make_frame(blue_x=130),
        frame_id="trial_1_frame_2",
        timestamp_s=1.5,
    )

    assert np.isfinite(result.total_time_s)

    assert result.total_time_s >= 0

    assert result.preprocessing_time_s == 0

    assert result.frame_id == "trial_1_frame_2"

    assert result.timestamp_s == 1.5

    for detection in result.detections.values():

        assert np.isfinite(
            detection.processing_time_s
        )

        assert detection.processing_time_s >= 0


@pytest.mark.parametrize(
    "value",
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
def test_invalid_roi_parameters(config, value):

    with pytest.raises(ConfigError):

        replace(
            config.roi,
            blue_width_fraction=value,
        )


def test_roi_cannot_be_combined(config):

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