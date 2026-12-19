"""Builds a pipeline and a controller from a file in configs/pipelines/. The only way to select one."""
from importlib import import_module
from pathlib import Path

import yaml


def _make(spec, *args):
    module, name = spec["class"].rsplit(".", 1)
    return getattr(import_module(module), name)(spec.get("params") or {}, *args)


def load_pipeline(path, side="left"):
    """-> (name, VisionPipeline, ApproachController), new instances for one robot."""
    cfg = yaml.safe_load(Path(path).read_text())
    return cfg["name"], _make(cfg["pipeline"], side), _make(cfg["controller"])
