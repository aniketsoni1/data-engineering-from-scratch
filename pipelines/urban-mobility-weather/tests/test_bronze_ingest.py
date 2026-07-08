"""Bronze contract: verbatim landing, provenance envelopes, offline-first."""

import json
from datetime import date

RUN_DATE = date(2026, 6, 4)


def test_offline_run_lands_both_feeds_verbatim(modules, tmp_config):
    metrics = modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=False)
    assert metrics["trip_rows_landed"] == 117
    bronze = modules["utils"].layer_dir(tmp_config, "bronze")
    landed = bronze / "trips" / "ingest_date=2026-06-04" / "bike_trips.csv"
    fixture = modules["utils"].fixtures_dir(tmp_config) / "bike_trips.csv"
    assert landed.read_bytes() == fixture.read_bytes()  # wrap, never transform


def test_every_drop_carries_a_provenance_envelope(modules, tmp_config):
    modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=False)
    bronze = modules["utils"].layer_dir(tmp_config, "bronze")
    for feed, fname in (("weather", "open_meteo_hourly.json"), ("trips", "bike_trips.csv")):
        meta = json.loads((bronze / feed / "ingest_date=2026-06-04" / "_meta.json").read_text())
        assert set(meta) == {"source", "fetched_at", "file", "bytes", "sha256"}
        payload = bronze / feed / "ingest_date=2026-06-04" / fname
        assert meta["sha256"] == modules["utils"].sha256_bytes(payload.read_bytes())


def test_offline_mode_never_touches_the_network(modules, tmp_config, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("offline run attempted a live fetch!")

    monkeypatch.setattr(modules["bronze_ingest"], "fetch_live_weather", boom)
    modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=False)  # must not raise


def test_live_failure_falls_back_to_fixtures_gracefully(modules, tmp_config, monkeypatch):
    monkeypatch.setattr(modules["bronze_ingest"], "fetch_live_weather", lambda cfg: None)
    metrics = modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=True)
    assert metrics["weather_bytes"] > 0  # fixture bytes landed
    bronze = modules["utils"].layer_dir(tmp_config, "bronze")
    meta = json.loads((bronze / "weather" / "ingest_date=2026-06-04" / "_meta.json").read_text())
    assert meta["source"] == "fixture://open_meteo_hourly"  # provenance tells the truth


def test_rerun_is_idempotent_byte_for_byte(modules, tmp_config):
    modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=False)
    bronze = modules["utils"].layer_dir(tmp_config, "bronze")
    trips = bronze / "trips" / "ingest_date=2026-06-04" / "bike_trips.csv"
    before = trips.read_bytes()
    modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=False)
    assert trips.read_bytes() == before
    assert len(list((bronze / "trips").iterdir())) == 1  # one partition, not two
