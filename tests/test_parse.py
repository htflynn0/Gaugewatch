"""Tests for gaugewatch.parse, against recorded API responses and malformed input."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest

from gaugewatch.models import StationStatus
from gaugewatch.parse import (
    ResponseShapeError,
    parse_readings,
    parse_stations,
    parse_status,
)

STATUS = "http://environment.data.gov.uk/flood-monitoring/def/core/"

# --- recorded responses -------------------------------------------------------------


def test_every_recorded_station_parses(ea_json: Callable[[str], Any]) -> None:
    stations, problems = parse_stations(ea_json("stations-sample.json"))
    assert problems == []
    assert len(stations) == 7
    assert all(s.measures for s in stations)


def test_recorded_station_status_shapes(ea_json: Callable[[str], Any]) -> None:
    stations, _ = parse_stations(ea_json("stations-sample.json"))
    statuses = {s.status for s in stations}
    assert statuses == {
        StationStatus.ACTIVE,
        StationStatus.SUSPENDED,
        StationStatus.CLOSED,
        StationStatus.UNKNOWN,
    }


def test_full_view_gives_typical_range_and_records(
    ea_json: Callable[[str], Any],
) -> None:
    stations, problems = parse_stations(ea_json("stations-full-sample.json"))
    assert problems == []
    first = stations[0]
    assert first.reference == "1029TH"
    assert first.stage_scale is not None
    assert first.stage_scale.typical_low == pytest.approx(0.068)
    assert first.stage_scale.typical_high == pytest.approx(0.42)
    assert first.stage_scale.min_on_record == pytest.approx(0.05)


def test_measures_carry_their_period(ea_json: Callable[[str], Any]) -> None:
    stations, _ = parse_stations(ea_json("stations-full-sample.json"))
    periods = {m.period_seconds for s in stations for m in s.measures}
    assert 900 in periods


def test_only_level_measures_are_kept(ea_json: Callable[[str], Any]) -> None:
    stations, _ = parse_stations(ea_json("stations-sample.json"))
    assert all(m.parameter == "level" for s in stations for m in s.measures)


def test_every_recorded_latest_reading_parses(ea_json: Callable[[str], Any]) -> None:
    readings, problems = parse_readings(ea_json("readings-latest-sample.json"))
    assert problems == []
    assert len(readings) == 8
    assert all(r.time.tzinfo is not None for r in readings)


def test_stale_station_history_ends_when_it_went_quiet(
    ea_json: Callable[[str], Any],
) -> None:
    readings, problems = parse_readings(ea_json("station-E4405-readings.json"))
    assert problems == []
    assert max(r.time for r in readings) == datetime(2026, 12, 12, 8, 0, tzinfo=UTC)


# --- status shapes ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (STATUS + "statusActive", StationStatus.ACTIVE),
        (STATUS + "statusClosed", StationStatus.CLOSED),
        (None, StationStatus.UNKNOWN),
        (STATUS + "statusSomethingNew", StationStatus.UNKNOWN),
        (
            [STATUS + "statusActive", STATUS + "statusSuspended"],
            StationStatus.SUSPENDED,
        ),
        ([STATUS + "statusClosed", STATUS + "statusActive"], StationStatus.CLOSED),
        ([], StationStatus.UNKNOWN),
    ],
)
def test_status_shapes(raw: object, expected: StationStatus) -> None:
    assert parse_status(raw) is expected


# --- malformed input ----------------------------------------------------------------


@pytest.mark.parametrize("payload", [{}, {"items": None}, {"items": {}}, []])
def test_a_response_without_an_items_list_raises(payload: Any) -> None:
    with pytest.raises(ResponseShapeError):
        parse_readings(payload)


def _reading(**overrides: object) -> dict[str, object]:
    item: dict[str, object] = {
        "@id": "r1",
        "measure": "m1",
        "dateTime": "2026-12-15T18:00:00Z",
        "value": 1.5,
    }
    item.update(overrides)
    return item


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (_reading(value=[1.0, 1.1]), "'value' is not a number"),
        (_reading(value=None), "'value' is not a number"),
        (_reading(value=True), "'value' is not a number"),
        (_reading(dateTime="yesterday"), "not an ISO 8601 timestamp"),
        (_reading(dateTime="2026-12-15T18:00:00"), "no time zone"),
        (_reading(measure=""), "missing or empty 'measure'"),
        ("not an object", "item is not an object"),
    ],
)
def test_a_bad_reading_is_reported_not_fatal(bad: object, reason: str) -> None:
    readings, problems = parse_readings({"items": [_reading(), bad, _reading()]})
    assert len(readings) == 2
    assert len(problems) == 1
    assert reason in problems[0].reason


def test_a_station_without_a_reference_is_reported() -> None:
    stations, problems = parse_stations(
        {"items": [{"@id": "s1", "label": "No reference"}]}
    )
    assert stations == []
    assert problems[0].item_id == "s1"
    assert "stationReference" in problems[0].reason


def test_a_single_measure_object_is_accepted() -> None:
    stations, problems = parse_stations(
        {
            "items": [
                {
                    "stationReference": "S1",
                    "measures": {"@id": "m1", "parameter": "level", "period": 900},
                }
            ]
        }
    )
    assert problems == []
    assert stations[0].measures[0].period_seconds == 900


def test_groundwater_boreholes_are_left_out() -> None:
    stations, problems = parse_stations(
        {
            "items": [
                {
                    "stationReference": "S1",
                    "measures": [
                        {"@id": "river", "parameter": "level", "qualifier": "Stage"},
                        {
                            "@id": "bore",
                            "parameter": "level",
                            "qualifier": "Groundwater",
                        },
                    ],
                },
                {
                    "stationReference": "B1",
                    "measures": {
                        "@id": "b",
                        "parameter": "level",
                        "qualifier": "Groundwater",
                    },
                },
            ]
        }
    )
    assert problems == []
    assert [[m.measure_id for m in s.measures] for s in stations] == [["river"], []]


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        ("not an object", "item is not an object"),
        ({"stationReference": "S1", "measures": "m1"}, "neither an object nor a list"),
    ],
)
def test_a_malformed_station_is_reported(bad: object, reason: str) -> None:
    stations, problems = parse_stations({"items": [bad]})
    assert stations == []
    assert reason in problems[0].reason


def test_measures_keep_their_qualifier(ea_json: Callable[[str], Any]) -> None:
    stations, _ = parse_stations(ea_json("stations-full-sample.json"))
    qualifiers = {m.qualifier for s in stations for m in s.measures}
    assert "Downstream Stage" in qualifiers


def test_a_downstage_scale_is_parsed() -> None:
    stations, problems = parse_stations(
        {
            "items": [
                {
                    "stationReference": "S1",
                    "measures": [],
                    "downstageScale": {
                        "minOnRecord": {"value": 0.1},
                        "maxOnRecord": {"value": 2.0},
                    },
                }
            ]
        }
    )
    assert problems == []
    scale = stations[0].downstage_scale
    assert scale is not None
    assert (scale.min_on_record, scale.max_on_record) == (0.1, 2.0)
    assert stations[0].stage_scale is None


# --- grid coordinates ---------------------------------------------------------------


def test_recorded_stations_keep_their_grid_coordinates(
    ea_json: Callable[[str], Any],
) -> None:
    stations, problems = parse_stations(ea_json("stations-full-sample.json"))
    assert problems == []
    first = stations[0]
    assert (first.easting, first.northing) == (417990.0, 219610.0)
    assert all(s.easting is not None and s.northing is not None for s in stations)


def test_a_recorded_list_of_coordinates_uses_the_first(
    ea_json: Callable[[str], Any],
) -> None:
    stations, problems = parse_stations(ea_json("stations-sample.json"))
    assert problems == []
    listed = next(s for s in stations if s.reference == "L2105")
    assert (listed.easting, listed.northing) == (434430.0, 457067.0)


def _located(**coordinates: object) -> dict[str, object]:
    item: dict[str, object] = {"@id": "s1", "stationReference": "S1"}
    item.update(coordinates)
    return item


@pytest.mark.parametrize(
    ("coordinates", "expected"),
    [
        ({"easting": 417990, "northing": 219610}, (417990.0, 219610.0)),
        ({"easting": 417990.5, "northing": 219610.25}, (417990.5, 219610.25)),
        ({"easting": "417990", "northing": " 219610.5 "}, (417990.0, 219610.5)),
        ({"easting": 0, "northing": 1_300_000}, (0.0, 1_300_000.0)),
        ({}, (None, None)),
        ({"easting": None, "northing": 219610}, (None, 219610.0)),
        ({"easting": [434430, 434789], "northing": [457067]}, (434430.0, 457067.0)),
    ],
)
def test_valid_or_missing_coordinates_are_not_problems(
    coordinates: dict[str, object], expected: tuple[float | None, float | None]
) -> None:
    stations, problems = parse_stations({"items": [_located(**coordinates)]})
    assert problems == []
    assert (stations[0].easting, stations[0].northing) == expected


@pytest.mark.parametrize(
    ("coordinates", "bad_key"),
    [
        ({"easting": "north-ish", "northing": 219610}, "easting"),
        ({"easting": 417990, "northing": -1}, "northing"),
        ({"easting": 700_001, "northing": 219610}, "easting"),
        ({"easting": 417990, "northing": 1_300_001}, "northing"),
        ({"easting": True, "northing": 219610}, "easting"),
        ({"easting": {"value": 417990}, "northing": 219610}, "easting"),
        ({"easting": "nan", "northing": 219610}, "easting"),
        ({"easting": [], "northing": 219610}, "easting"),
        ({"easting": [434430, "x"], "northing": 219610}, "easting"),
    ],
)
def test_an_invalid_coordinate_is_reported_and_the_station_kept(
    coordinates: dict[str, object], bad_key: str
) -> None:
    stations, problems = parse_stations({"items": [_located(**coordinates)]})
    assert len(stations) == 1
    assert getattr(stations[0], bad_key) is None
    good_key = "northing" if bad_key == "easting" else "easting"
    assert getattr(stations[0], good_key) is not None
    assert len(problems) == 1
    assert problems[0].item_id == "s1"
    assert f"'{bad_key}' is not a plausible grid coordinate" in problems[0].reason
    assert "station kept" in problems[0].reason


def test_both_invalid_coordinates_give_two_problems() -> None:
    stations, problems = parse_stations(
        {"items": [_located(easting="x", northing="y")]}
    )
    assert (stations[0].easting, stations[0].northing) == (None, None)
    assert [p.reason.split()[0] for p in problems] == ["'easting'", "'northing'"]
