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
    KMeansConfig,
    KMeansPipeline,
    PipelineConfig,
    ProcessingError,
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

    # Explicit settings for synthetic unit tests only.
    # This does not modify the experiment YAML.
    baseline = PipelineConfig.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    return replace(
        baseline,
        preprocessing=(),
        kmeans=KMeansConfig(
            n_clusters=3,
            random_seed=42,
            fit_scale=0.5,
        ),
        segmentation={
            color: replace(
                seg,
                method="kmeans",
            )
            for color, seg
            in baseline.segmentation.items()
        },
    )


@pytest.fixture
def pipeline(config):

    return build_pipeline(config)


def test_existing_yaml_configuration():

    config = PipelineConfig.from_yaml(
        CONFIGS / "kmeans.yaml"
    )

    pipeline = build_pipeline(config)

    assert isinstance(
        pipeline,
        KMeansPipeline,
    )

    assert config.preprocessing == ()

    assert pipeline.settings == config.kmeans


def test_pipeline_interface(pipeline):

    assert isinstance(
        pipeline,
        VisionPipeline,
    )


def test_blue_and_red_detection(
    pipeline,
    blue_red_image,
):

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


def test_full_resolution_binary_masks(
    pipeline,
    blue_red_image,
):

    result = pipeline.process(blue_red_image)

    assert result.image_shape == (
        blue_red_image.shape[:2]
    )

    for detection in result.detections.values():

        assert detection.mask.shape == (
            blue_red_image.shape[:2]
        )

        assert detection.mask.dtype == np.uint8

        assert set(
            np.unique(detection.mask)
        ) <= {0, 255}


@pytest.mark.parametrize(
    "fit_scale, expected_samples",
    [
        (1.0, 120 * 160),
        (0.5, 60 * 80),
        (0.25, 30 * 40),
    ],
)
def test_one_shared_fit(
    monkeypatch,
    config,
    blue_red_image,
    fit_scale,
    expected_samples,
):

    modified = replace(
        config,
        kmeans=replace(
            config.kmeans,
            fit_scale=fit_scale,
            random_seed=17,
            n_clusters=5,
        ),
    )

    real_kmeans = cv2.kmeans
    real_set_seed = cv2.setRNGSeed

    fits = []
    seeds = []

    def kmeans_spy(samples, k, *args, **kwargs):

        fits.append(
            (samples.shape, k)
        )

        return real_kmeans(
            samples,
            k,
            *args,
            **kwargs,
        )

    def seed_spy(seed):

        seeds.append(seed)

        return real_set_seed(seed)

    monkeypatch.setattr(
        cv2,
        "kmeans",
        kmeans_spy,
    )

    monkeypatch.setattr(
        cv2,
        "setRNGSeed",
        seed_spy,
    )

    result = build_pipeline(modified).process(
        blue_red_image
    )

    assert fits == [
        ((expected_samples, 3), 5)
    ]

    assert seeds == [17]

    assert result.image_shape == (
        blue_red_image.shape[:2]
    )


def test_reproducibility(
    pipeline,
    blue_red_image,
):

    rng = np.random.default_rng(10)

    noise = rng.integers(
        0,
        20,
        size=blue_red_image.shape,
        dtype=np.uint8,
    )

    image = cv2.add(
        blue_red_image,
        noise,
    )

    first = pipeline.process(image)

    second = pipeline.process(image)

    for color in CueColor:

        a = first.get(color)
        b = second.get(color)

        np.testing.assert_array_equal(
            a.mask,
            b.mask,
        )

        assert a.centroid_px == b.centroid_px

        assert a.area_px == b.area_px


def test_mixed_clusters_with_two_centers(
    config,
    blue_red_image,
):

    modified = replace(
        config,
        kmeans=replace(
            config.kmeans,
            n_clusters=2,
        ),
    )

    pipeline = build_pipeline(modified)

    result = pipeline.process(blue_red_image)

    # Three visible colors but only two clusters.
    # At least one cluster must represent mixed colors.
    assert result.get(CueColor.BLUE).detected

    assert result.get(CueColor.RED).detected

    expected_blue = np.uint8(
        np.all(
            blue_red_image == (255, 0, 0),
            axis=2,
        )
    ) * 255

    expected_red = np.uint8(
        np.all(
            blue_red_image == (0, 0, 255),
            axis=2,
        )
    ) * 255

    np.testing.assert_array_equal(
        result.get(CueColor.BLUE).mask,
        expected_blue,
    )

    np.testing.assert_array_equal(
        result.get(CueColor.RED).mask,
        expected_red,
    )


def test_member_evidence_when_centers_fail(
    monkeypatch,
    pipeline,
    blue_red_image,
):

    # Controlled mixed-cluster result:
    # all representative centers are neutral colors.
    def mixed_fit(image):

        fit_image = cv2.resize(
            image,
            (80, 60),
            interpolation=cv2.INTER_AREA,
        )

        labels = np.zeros(
            (60, 80),
            dtype=np.uint8,
        )

        labels[-2, :] = 1
        labels[-1, :] = 2

        centers = np.array(
            [
                [30, 30, 30],
                [0, 0, 0],
                [10, 10, 10],
            ],
            dtype=np.float32,
        )

        return fit_image, labels, centers

    monkeypatch.setattr(
        pipeline,
        "_fit_clusters",
        mixed_fit,
    )

    result, profile = pipeline.process_with_timing(
        blue_red_image
    )

    assert profile.center_candidates[CueColor.BLUE] == ()

    assert profile.center_candidates[CueColor.RED] == ()

    assert profile.member_candidates[CueColor.BLUE]

    assert profile.member_candidates[CueColor.RED]

    assert result.get(CueColor.BLUE).detected

    assert result.get(CueColor.RED).detected

    assert not result.get(CueColor.BLUE).mask[0, 0]

    assert not result.get(CueColor.RED).mask[0, 0]


def test_matching_center_does_not_accept_background(
    monkeypatch,
    pipeline,
    blue_red_image,
):

    def mixed_fit(image):

        fit_image = cv2.resize(
            image,
            (80, 60),
            interpolation=cv2.INTER_AREA,
        )

        # Deliberately assign background to a blue cluster.
        labels = np.zeros(
            (60, 80),
            dtype=np.uint8,
        )

        labels[30:45, 50:65] = 1

        labels[-1, :] = 2

        centers = np.array(
            [
                [255, 0, 0],
                [0, 0, 255],
                [0, 0, 0],
            ],
            dtype=np.float32,
        )

        return fit_image, labels, centers

    monkeypatch.setattr(
        pipeline,
        "_fit_clusters",
        mixed_fit,
    )

    result = pipeline.process(blue_red_image)

    blue = result.get(CueColor.BLUE)

    assert blue.detected

    assert not blue.mask[0, 0]

    assert cv2.countNonZero(blue.mask) == 900


def test_thin_boundaries_are_refined(config):

    image = np.zeros(
        (64, 64, 3),
        dtype=np.uint8,
    )

    # Three-pixel-wide blue and red stripes.
    image[8:56, 20:23] = (255, 0, 0)

    image[8:56, 40:43] = (0, 0, 255)

    modified = replace(
        config,
        kmeans=replace(
            config.kmeans,
            fit_scale=0.25,
        ),
    )

    result = build_pipeline(modified).process(image)

    blue = result.get(CueColor.BLUE)
    red = result.get(CueColor.RED)

    assert blue.centroid_px == pytest.approx(
        (21.0, 31.5)
    )

    assert red.centroid_px == pytest.approx(
        (41.0, 31.5)
    )

    assert blue.area_px == 94

    assert red.area_px == 94

    for color, bgr in [
        (CueColor.BLUE, (255, 0, 0)),
        (CueColor.RED, (0, 0, 255)),
    ]:

        expected = np.uint8(
            np.all(image == bgr, axis=2)
        ) * 255

        np.testing.assert_array_equal(
            result.get(color).mask,
            expected,
        )


def test_thin_cue_can_disappear_during_fitting(config):

    image = np.zeros(
        (96, 96, 3),
        dtype=np.uint8,
    )

    # This narrow stripe is diluted by aggressive resizing.
    image[8:88, 24:26] = (255, 0, 0)

    baseline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    assert baseline.process(image).get(
        CueColor.BLUE
    ).detected

    modified = replace(
        config,
        kmeans=replace(
            config.kmeans,
            fit_scale=0.125,
        ),
    )

    result = build_pipeline(modified).process(image)

    # Document the known limitation instead of claiming
    # that downscaling always preserves thin cues.
    assert not result.get(CueColor.BLUE).detected


def test_odd_dimensions_and_centroid_offset(pipeline):

    image = np.zeros(
        (121, 161, 3),
        dtype=np.uint8,
    )

    image[20:80, 40:100] = (255, 0, 0)

    result = pipeline.process(image)

    blue = result.get(CueColor.BLUE)

    assert blue.mask.shape == (121, 161)

    assert blue.detected

    area, centroid, _ = largest_contour_stats(
        blue.mask
    )

    assert blue.area_px == area

    assert blue.centroid_px == centroid

    assert blue.centroid_px == pytest.approx(
        (69.5, 49.5),
        abs=2.0,
    )


def test_missing_detections(pipeline, blank):

    result = pipeline.process(blank)

    for detection in result.detections.values():

        assert not detection.detected

        assert detection.centroid_px is None

        assert detection.area_px == 0

        assert not detection.mask.any()


def test_timing_fields(
    pipeline,
    blue_red_image,
):

    result, profile = pipeline.process_with_timing(
        blue_red_image,
        frame_id="kmeans_test",
        timestamp_s=1.5,
    )

    times = [
        profile.fit_time_s,
        profile.mask_time_s,
        profile.contour_time_s,
        profile.total_time_s,
    ]

    for value in times:

        assert np.isfinite(value)

        assert value >= 0

    assert profile.total_time_s >= (
        profile.fit_time_s
        + profile.mask_time_s
        + profile.contour_time_s
    )

    assert result.total_time_s == profile.total_time_s

    assert result.preprocessing_time_s == 0

    assert result.frame_id == "kmeans_test"

    assert result.timestamp_s == 1.5

    for detection in result.detections.values():

        assert np.isfinite(
            detection.processing_time_s
        )

        assert detection.processing_time_s >= 0


def test_full_scale_matches_original_hsv(
    config,
    blue_red_image,
):

    modified = replace(
        config,
        kmeans=replace(
            config.kmeans,
            fit_scale=1.0,
        ),
    )

    actual = build_pipeline(
        modified
    ).process(blue_red_image)

    baseline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    ).process(blue_red_image)

    for color in CueColor:

        expected = baseline.get(color)
        detection = actual.get(color)

        np.testing.assert_array_equal(
            detection.mask,
            expected.mask,
        )

        assert (
            detection.centroid_px
            == expected.centroid_px
        )

        assert (
            detection.area_px
            == expected.area_px
        )


def test_baseline_hsv_has_no_regression(
    blue_red_image,
):

    baseline = BaselineHsvPipeline.from_yaml(
        CONFIGS / "baseline_hsv.yaml"
    )

    result = baseline.process(blue_red_image)

    assert result.get(CueColor.BLUE).detected

    assert result.get(CueColor.RED).detected

    assert result.get(CueColor.BLUE).area_px == 841

    assert result.get(CueColor.RED).area_px == 841


def test_kmeans_cannot_combine_with_preprocessing(config):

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


def test_kmeans_cannot_mix_with_hsv(config):

    segmentation = dict(config.segmentation)

    segmentation[CueColor.RED] = replace(
        segmentation[CueColor.RED],
        method="hsv_threshold",
    )

    modified = replace(
        config,
        segmentation=segmentation,
    )

    with pytest.raises(ConfigError):

        build_pipeline(modified)


def test_missing_kmeans_settings(config):

    modified = replace(
        config,
        kmeans=None,
    )

    with pytest.raises(ConfigError):

        build_pipeline(modified)


@pytest.mark.parametrize(
    "params",
    [
        {"n_clusters": 0},
        {"n_clusters": 1},
        {"n_clusters": 257},
        {"n_clusters": 2.5},
        {"random_seed": -1},
        {"random_seed": 2147483648},
        {"random_seed": 2.5},
        {"fit_scale": 0},
        {"fit_scale": 1.5},
        {"fit_scale": float("nan")},
        {"max_iter": 0},
        {"epsilon": 0},
        {"epsilon": float("inf")},
    ],
)
def test_invalid_parameters(params):

    with pytest.raises(ConfigError):

        KMeansConfig(**params)


@pytest.mark.parametrize(
    "image",
    [
        None,
        np.zeros((100, 100), dtype=np.uint8),
        np.zeros((100, 100, 3), dtype=np.float32),
        np.zeros((0, 100, 3), dtype=np.uint8),
    ],
)
def test_invalid_input(pipeline, image):

    with pytest.raises(InvalidImageError):

        pipeline.process(image)


def test_insufficient_fitting_pixels(pipeline):

    image = np.zeros(
        (1, 1, 3),
        dtype=np.uint8,
    )

    with pytest.raises(ProcessingError):

        pipeline.process(image)