"""Stage 6 filters: independent configurations, validation and baseline parity."""

from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from stage6_vision import (
    BaselineHsvPipeline, ConfigError, CueColor, InvalidImageError,
    PipelineConfig, ProcessingError, StepConfig, VisionPipeline, build_pipeline,
)
from stage6_vision.preprocessing import (
    BilateralFilterPreprocessor, GaussianBlurPreprocessor, MedianFilterPreprocessor,
)

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
VARIANTS = [
    ("gaussian_3x3", "gaussian_blur", {"kernel_size": 3}),
    ("gaussian_5x5", "gaussian_blur", {"kernel_size": 5}),
    ("median_3x3", "median_filter", {"kernel_size": 3}),
    ("median_5x5", "median_filter", {"kernel_size": 5}),
    ("bilateral", "bilateral_filter", {"diameter": 9, "sigma_color": 75, "sigma_space": 75}),
]
FILTERS = [
    pytest.param(GaussianBlurPreprocessor(3), id="gaussian-3"),
    pytest.param(GaussianBlurPreprocessor(5), id="gaussian-5"),
    pytest.param(MedianFilterPreprocessor(3), id="median-3"),
    pytest.param(MedianFilterPreprocessor(5), id="median-5"),
    pytest.param(MedianFilterPreprocessor(7), id="median-7"),
    pytest.param(BilateralFilterPreprocessor(), id="bilateral-default"),
    pytest.param(BilateralFilterPreprocessor(5, 30, 40), id="bilateral-custom"),
]


def noisy_frame(image):
    """Use seeded impulse noise so each experiment gets exactly the same frame."""
    image = image.copy()
    rng = np.random.default_rng(6)
    ys = rng.integers(0, image.shape[0], size=200)
    xs = rng.integers(0, image.shape[1], size=200)
    image[ys, xs] = rng.choice([0, 255], size=(200, 1))
    return image


def reference_filter(image, method, params):
    if method == "gaussian_blur":
        k = params["kernel_size"]
        return cv2.GaussianBlur(image, (k, k), 0)
    if method == "median_filter":
        return cv2.medianBlur(image, params["kernel_size"])
    if method == "bilateral_filter":
        return cv2.bilateralFilter(
            image, params["diameter"], params["sigma_color"], params["sigma_space"]
        )
    raise AssertionError(f"unknown method {method}")


@pytest.mark.parametrize("name,method,params", VARIANTS)
def test_configs_only_change_preprocessing(name, method, params):
    baseline = PipelineConfig.from_yaml(CONFIGS / "baseline_hsv.yaml")
    experiment = PipelineConfig.from_yaml(CONFIGS / f"{name}.yaml")
    assert baseline.preprocessing == ()
    assert experiment.segmentation == baseline.segmentation
    assert experiment.preprocessing == (StepConfig(method, params),)
    assert replace(experiment, preprocessing=()) == baseline

    # Confirm the actual YAML segmentation content, not just parsed defaults.
    with (CONFIGS / "baseline_hsv.yaml").open() as file:
        base_yaml = yaml.safe_load(file)
    with (CONFIGS / f"{name}.yaml").open() as file:
        exp_yaml = yaml.safe_load(file)
    exp_yaml.pop("preprocessing")
    assert exp_yaml == base_yaml


@pytest.mark.parametrize("filter_step", FILTERS)
@pytest.mark.parametrize("shape", [(31, 47, 3), (1, 1, 3)])
def test_filter_preserves_shape_dtype_and_input(filter_step, shape):
    rng = np.random.default_rng(21)
    image = rng.integers(0, 256, shape, dtype=np.uint8)
    original = image.copy()
    output = filter_step.apply(image)
    assert output.shape == shape
    assert output.dtype == np.uint8
    np.testing.assert_array_equal(image, original)
    assert not np.shares_memory(image, output)


@pytest.mark.parametrize("filter_step", FILTERS)
@pytest.mark.parametrize("bad", [
    None, np.zeros((8, 8), np.uint8), np.zeros((8, 8, 4), np.uint8),
    np.zeros((8, 8, 3), np.float32), np.zeros((0, 8, 3), np.uint8),
])
def test_filters_reject_invalid_input(filter_step, bad):
    with pytest.raises(InvalidImageError):
        filter_step.apply(bad)


@pytest.mark.parametrize("name,method,params", VARIANTS)
def test_pipeline_matches_unchanged_baseline_on_filtered_frame(
    name, method, params, blue_red_image
):
    image = noisy_frame(blue_red_image)
    original = image.copy()
    pipeline = build_pipeline(PipelineConfig.from_yaml(CONFIGS / f"{name}.yaml"))
    assert isinstance(pipeline, VisionPipeline)
    result = pipeline.process(image, frame_id="test", timestamp_s=1.5)

    # Independent reference: OpenCV filter exactly once, then original HSV baseline.
    expected = BaselineHsvPipeline.from_yaml(CONFIGS / "baseline_hsv.yaml").process(
        reference_filter(image, method, params)
    )
    assert result.image_shape == image.shape[:2]
    assert result.frame_id == "test" and result.timestamp_s == 1.5
    assert np.isfinite(result.preprocessing_time_s)
    assert np.isfinite(result.total_time_s)
    assert result.total_time_s >= result.preprocessing_time_s >= 0
    np.testing.assert_array_equal(image, original)
    assert set(result.detections) == {CueColor.BLUE, CueColor.RED}

    for color in CueColor:
        actual, target = result.get(color), expected.get(color)
        assert actual.detected and actual.detected == target.detected
        assert actual.centroid_px == target.centroid_px
        assert actual.area_px == target.area_px
        assert actual.area_ratio == target.area_ratio
        assert actual.mask.shape == image.shape[:2]
        assert actual.mask.dtype == np.uint8
        assert set(np.unique(actual.mask)) <= {0, 255}
        assert actual.processing_time_s >= 0
        np.testing.assert_array_equal(actual.mask, target.mask)


@pytest.mark.parametrize("name,method,params", VARIANTS)
def test_experiments_handle_missing_detections(name, method, params, blank):
    pipeline = build_pipeline(PipelineConfig.from_yaml(CONFIGS / f"{name}.yaml"))
    result = pipeline.process(blank)
    for det in result.detections.values():
        assert not det.detected and det.centroid_px is None and det.area_px == 0
        assert not det.mask.any()


@pytest.mark.parametrize("filter_cls,kwargs", [
    (GaussianBlurPreprocessor, {"kernel_size": 0}),
    (GaussianBlurPreprocessor, {"kernel_size": 4}),
    (GaussianBlurPreprocessor, {"kernel_size": 3.0}),
    (MedianFilterPreprocessor, {"kernel_size": 1}),
    (MedianFilterPreprocessor, {"kernel_size": -3}),
    (MedianFilterPreprocessor, {"kernel_size": 4}),
    (MedianFilterPreprocessor, {"kernel_size": "3"}),
    (MedianFilterPreprocessor, {"kernel_size": True}),
    (BilateralFilterPreprocessor, {"diameter": 0}),
    (BilateralFilterPreprocessor, {"diameter": 2.5}),
    (BilateralFilterPreprocessor, {"sigma_color": -1}),
    (BilateralFilterPreprocessor, {"sigma_color": float("nan")}),
    (BilateralFilterPreprocessor, {"sigma_space": 0}),
    (BilateralFilterPreprocessor, {"sigma_space": float("inf")}),
    (BilateralFilterPreprocessor, {"sigma_space": "75"}),
])
def test_invalid_parameters_rejected(filter_cls, kwargs):
    with pytest.raises(ConfigError):
        filter_cls(**kwargs)


def test_custom_bilateral_parameters_match_opencv(blue_red_image):
    image = noisy_frame(blue_red_image)
    cfg = PipelineConfig.from_yaml(CONFIGS / "bilateral.yaml")
    cfg = replace(cfg, preprocessing=(StepConfig(
        "bilateral_filter", {"diameter": 5, "sigma_color": 30, "sigma_space": 40}
    ),))
    pipeline = build_pipeline(cfg)
    expected = BaselineHsvPipeline.from_yaml(CONFIGS / "baseline_hsv.yaml").process(
        cv2.bilateralFilter(image, 5, 30, 40)
    )
    actual = pipeline.process(image)
    for color in CueColor:
        np.testing.assert_array_equal(actual.get(color).mask, expected.get(color).mask)
    np.testing.assert_array_equal(
        BilateralFilterPreprocessor(5, 30, 40).apply(image),
        cv2.bilateralFilter(image, 5, 30, 40),
    )


def test_factory_rejects_combining_filters():
    config = PipelineConfig.from_yaml(CONFIGS / "baseline_hsv.yaml")
    combo = replace(config, preprocessing=(
        StepConfig("gaussian_blur", {"kernel_size": 3}),
        StepConfig("median_filter", {"kernel_size": 3}),
    ))
    with pytest.raises(ConfigError, match="at most one"):
        build_pipeline(combo)


@pytest.mark.parametrize("output,error", [
    (np.zeros((1, 1, 3), np.uint8), ProcessingError),
    (np.zeros((120, 160, 3), np.float32), InvalidImageError),
])
def test_filter_rejects_invalid_output(monkeypatch, blue_red_image, output, error):
    monkeypatch.setattr(cv2, "medianBlur", lambda *_: output)
    with pytest.raises(error):
        MedianFilterPreprocessor().apply(blue_red_image)


def test_zero_filter_factory_matches_original_baseline(blue_red_image):
    config = PipelineConfig.from_yaml(CONFIGS / "baseline_hsv.yaml")
    original = BaselineHsvPipeline(config).process(blue_red_image)
    factory = build_pipeline(config).process(blue_red_image)
    for color in CueColor:
        a, b = original.get(color), factory.get(color)
        np.testing.assert_array_equal(a.mask, b.mask)
        assert (a.detected, a.centroid_px, a.area_px) == (
            b.detected, b.centroid_px, b.area_px
        )


@pytest.mark.parametrize("filter_cls,method,params", [
    (GaussianBlurPreprocessor, "gaussian_blur", {"kernel_size": 3}),
    (GaussianBlurPreprocessor, "gaussian_blur", {"kernel_size": 5}),
    (MedianFilterPreprocessor, "median_filter", {"kernel_size": 3}),
    (MedianFilterPreprocessor, "median_filter", {"kernel_size": 5}),
    (MedianFilterPreprocessor, "median_filter", {"kernel_size": 7}),
    (BilateralFilterPreprocessor, "bilateral_filter",
     {"diameter": 9, "sigma_color": 75, "sigma_space": 75}),
])
def test_filter_pixels_match_single_opencv_operation(
    filter_cls, method, params, blue_red_image
):
    image = noisy_frame(blue_red_image)
    np.testing.assert_array_equal(
        filter_cls(**params).apply(image),
        reference_filter(image, method, params),
    )


def test_benchmark_reports_each_experiment_once():
    from stage6_vision.evaluation.preprocessing_benchmark import benchmark, EXPERIMENTS
    rows = list(benchmark(CONFIGS, np.zeros((16, 16, 3), dtype=np.uint8), 2))
    assert tuple(row[0] for row in rows) == EXPERIMENTS
    for _, pre, total in rows:
        assert pre.count == total.count == 2
        assert total.mean_s >= pre.mean_s >= 0
