"""Bronze: land raw trips + weather exactly as received, with provenance.

Offline-first: the committed fixtures are the default source, so CI and
fresh clones never depend on network. ``live=True`` swaps the weather
fixture for a real Open-Meteo call (free, keyless) with graceful fallback —
a failed live fetch downgrades to fixtures with a warning, never a crash.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any


def _load_sibling(name: str):
    """Self-contained sibling import: works under pytest, scripts, direct runs."""
    import importlib.util
    import sys as _sys
    from pathlib import Path as _Path

    key = f"umw_{name}"
    if key in _sys.modules:
        return _sys.modules[key]
    spec = importlib.util.spec_from_file_location(
        key, _Path(__file__).resolve().parent / f"{name}.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    _sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


utils = _load_sibling("utils")

OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"


def fetch_live_weather(config: dict[str, Any]) -> bytes | None:
    """Best-effort live fetch. Returns None on ANY failure (offline fallback)."""
    import requests

    w = config["weather"]
    try:
        resp = requests.get(
            OPEN_METEO_URL,
            params={
                "latitude": w["latitude"],
                "longitude": w["longitude"],
                "start_date": str(w["start_date"]),
                "end_date": str(w["end_date"]),
                "hourly": "temperature_2m,precipitation,wind_speed_10m",
                "timezone": w["timezone"],
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.content
    except Exception as exc:  # noqa: BLE001 — any live failure means: use fixtures
        print(f"  bronze: live fetch failed ({type(exc).__name__}) — using fixtures")
        return None


def _land(target_dir: Path, filename: str, data: bytes, source: str) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    payload = target_dir / filename
    payload.write_bytes(data)  # verbatim: wrap, never transform
    utils.write_envelope(target_dir, source, payload)


def run(config: dict[str, Any], run_date: date, live: bool = False) -> dict[str, int]:
    """Land both feeds under ingest_date partitions; return volume metrics."""
    bronze = utils.layer_dir(config, "bronze")
    fixtures = utils.fixtures_dir(config)
    ingest = f"ingest_date={run_date.isoformat()}"

    # --- weather ---------------------------------------------------------
    weather_bytes = fetch_live_weather(config) if live else None
    weather_source = "api://open-meteo/archive" if weather_bytes else "fixture://open_meteo_hourly"
    if weather_bytes is None:
        weather_bytes = (fixtures / "open_meteo_hourly.json").read_bytes()
    _land(bronze / "weather" / ingest, "open_meteo_hourly.json", weather_bytes, weather_source)

    # --- trips (always file-based: partner drops CSVs) --------------------
    trips_bytes = (fixtures / "bike_trips.csv").read_bytes()
    _land(bronze / "trips" / ingest, "bike_trips.csv", trips_bytes, "fixture://bike_trips")

    trip_rows = trips_bytes.decode("utf-8").strip().count("\n")  # minus header
    return {"weather_bytes": len(weather_bytes), "trip_rows_landed": trip_rows}
