"""Tests for the stored station list."""

import gzip
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from gaugewatch.parse import parse_stations
from gaugewatch.stations import (
    FILE_NAME,
    load_stations,
    measure_index,
    needs_refresh,
    write_stations,
)

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)


def test_the_raw_response_round_trips_through_the_parser(
    tmp_path: Path, ea_json: Callable[[str], Any]
) -> None:
    write_stations(tmp_path, NOW, ea_json("stations-full-sample.json"))
    stored = load_stations(tmp_path)
    assert stored is not None
    stations, problems, fetched = stored
    assert len(stations) == 4
    assert problems == []
    assert fetched == NOW


def test_refresh_is_needed_when_missing_or_a_day_old(tmp_path: Path) -> None:
    assert needs_refresh(tmp_path, NOW)
    write_stations(tmp_path, NOW, {"items": []})
    assert not needs_refresh(tmp_path, NOW + timedelta(hours=23, minutes=59))
    assert needs_refresh(tmp_path, NOW + timedelta(hours=24))


@pytest.mark.parametrize(
    "body",
    [
        b"not gzip",
        gzip.compress(b"not json"),
        gzip.compress(b"[]"),
        gzip.compress(json.dumps({"payload": {"items": []}}).encode()),
        gzip.compress(json.dumps({"fetched_at": "soon", "payload": {}}).encode()),
    ],
)
def test_an_unusable_file_counts_as_missing(tmp_path: Path, body: bytes) -> None:
    (tmp_path / FILE_NAME).write_bytes(body)
    assert load_stations(tmp_path) is None
    assert needs_refresh(tmp_path, NOW)


def test_a_payload_without_items_counts_as_missing(tmp_path: Path) -> None:
    write_stations(tmp_path, NOW, {"no": "items"})
    assert load_stations(tmp_path) is None


def test_measure_index_maps_measures_to_their_station(
    ea_json: Callable[[str], Any],
) -> None:
    stations, _ = parse_stations(ea_json("stations-full-sample.json"))
    index = measure_index(stations)
    station, measure = next(iter(index.values()))
    assert measure in station.measures
    assert len(index) == sum(len(s.measures) for s in stations)
