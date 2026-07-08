"""Shared plumbing for the urban-mobility-weather pipeline.

Every module resolves paths through here so tests can retarget the whole
pipeline at a tmp directory by overriding ``config["root"]``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import yaml

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = PIPELINE_ROOT / "config" / "pipeline_config.yml"
RULES_FILE = PIPELINE_ROOT / "config" / "quality_rules.yml"


def load_sibling(name: str):
    """Import a sibling module robustly (works under pytest, scripts, direct).

    Modules are registered as ``umw_<name>`` in sys.modules so dataclasses
    and repeated loads behave, regardless of who imported first.
    """
    key = f"umw_{name}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, Path(__file__).parent / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


def load_config() -> dict[str, Any]:
    """Parse config and attach the mutable ``root`` (tests point it at tmp)."""
    config = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    config["root"] = PIPELINE_ROOT
    config["fixtures_root"] = PIPELINE_ROOT  # fixtures stay read-only in-repo
    return config


def default_run_date(config: dict[str, Any]) -> date:
    return date.fromisoformat(str(config["run"]["default_run_date"]))


def layer_dir(config: dict[str, Any], layer: str) -> Path:
    return Path(config["root"]) / config["paths"][layer]


def fixtures_dir(config: dict[str, Any]) -> Path:
    return Path(config["fixtures_root"]) / config["paths"]["fixtures"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_envelope(target_dir: Path, source: str, payload_file: Path) -> Path:
    """Provenance sidecar for every bronze drop: source, time, checksum."""
    meta = {
        "source": source,
        "fetched_at": utc_now_iso(),
        "file": payload_file.name,
        "bytes": payload_file.stat().st_size,
        "sha256": sha256_bytes(payload_file.read_bytes()),
    }
    meta_path = target_dir / "_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta_path
