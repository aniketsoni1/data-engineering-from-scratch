"""Shared fixtures: load pipeline modules by path, build lakes in tmp dirs."""

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"


def load_module(name: str):
    key = f"umw_{name}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, SRC / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def modules():
    return {
        name: load_module(name)
        for name in ("utils", "bronze_ingest", "silver_transform", "gold_marts", "quality_checks")
    }


@pytest.fixture()
def tmp_config(modules, tmp_path):
    """Real config, lake retargeted at tmp (fixtures stay in-repo, read-only)."""
    config = modules["utils"].load_config()
    config["root"] = tmp_path
    return config


RUN_DATE = date(2026, 6, 4)


@pytest.fixture()
def built_lake(modules, tmp_config):
    """Bronze + silver + gold, built once into tmp for downstream tests."""
    modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=False)
    modules["silver_transform"].run(tmp_config, RUN_DATE)
    modules["gold_marts"].run(tmp_config, RUN_DATE)
    return tmp_config
