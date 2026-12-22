import pytest

from stage6_vision import ConfigError, PipelineConfig, build_pipeline, HsvRange


def test_unknown_preprocessor_and_method():
    base = {"segmentation": {"blue": {"ranges": [{"lower": [0, 0, 0], "upper": [1, 1, 1]}]}}}
    with pytest.raises(ConfigError):
        build_pipeline(PipelineConfig.from_dict({**base, "preprocessing": [{"name": "nope"}]}))
    bad = {"segmentation": {"blue": {"method": "nope", "ranges": []}}}
    with pytest.raises(ConfigError):
        build_pipeline(PipelineConfig.from_dict(bad))


def test_bad_parameters_and_values():
    seg = {"blue": {"ranges": [{"lower": [0, 0, 0], "upper": [1, 1, 1]}]}}
    with pytest.raises(ConfigError):
        build_pipeline(PipelineConfig.from_dict(
            {"segmentation": seg, "preprocessing": [{"name": "gaussian_blur", "params": {"kernel_size": 4}}]}))
    with pytest.raises(ConfigError):
        build_pipeline(PipelineConfig.from_dict(
            {"segmentation": seg, "preprocessing": [{"name": "identity", "params": {"foo": 1}}]}))
    with pytest.raises(ConfigError):
        HsvRange((200, 0, 0), (100, 255, 255))


def test_malformed_dicts_and_files(tmp_path):
    with pytest.raises(ConfigError):
        PipelineConfig.from_dict({})
    with pytest.raises(ConfigError):
        PipelineConfig.from_dict({"segmentation": {"green": {}}})
    with pytest.raises(ConfigError):
        PipelineConfig.from_json(tmp_path / "missing.json")
    (tmp_path / "bad.json").write_text("{not json")
    with pytest.raises(ConfigError):
        PipelineConfig.from_json(tmp_path / "bad.json")
