"""Tests for the site model: one health record per level gauge."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from gaugewatch.models import Measure, Reading, StageScale, Station, StationStatus
from gaugewatch.parse import parse_readings, parse_stations
from gaugewatch.rules import Freshness, RangeStatus
from gaugewatch.site.build import SiteInput
from gaugewatch.site.model import (
    MIN_HISTORY_HOURS,
    Health,
    SiteModel,
    build_model,
    overall_health,
)
from gaugewatch.snapshots import Snapshot

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
DATA = Path(__file__).parent / "data" / "ea"
SCALE = StageScale(0.2, 1.0, 0.0, 2.0)


def _station(
    ref: str,
    label: str | None = None,
    status: StationStatus = StationStatus.ACTIVE,
    scale: StageScale | None = SCALE,
    parameter: str = "level",
) -> Station:
    measure = Measure(f"{ref}-m", parameter, 900, "m", "Stage")
    return Station(ref, label or ref, None, status, (measure,), scale)


def _site(snapshots: list[Snapshot], stations: list[Station] | None) -> SiteInput:
    return SiteInput(
        built_at=NOW,
        snapshots=tuple(snapshots),
        stations=tuple(stations) if stations is not None else None,
        problems=(),
    )


def _snap(hours_ago: float, *readings: Reading) -> Snapshot:
    return Snapshot(NOW - timedelta(hours=hours_ago), readings)


def _r(ref: str, age_hours: float, value: float = 1.0) -> Reading:
    return Reading(f"{ref}-m", NOW - timedelta(hours=age_hours), value)


@pytest.mark.parametrize(
    ("freshness", "range_status", "expected"),
    [
        (None, None, Health.UNKNOWN),
        (None, RangeStatus.OUT_OF_RANGE, Health.UNKNOWN),
        (Freshness.STALE, RangeStatus.OUT_OF_RANGE, Health.OUT_OF_RANGE),
        (Freshness.LATE, RangeStatus.OUT_OF_RANGE, Health.OUT_OF_RANGE),
        (Freshness.FRESH, RangeStatus.OUT_OF_RANGE, Health.OUT_OF_RANGE),
        (Freshness.STALE, RangeStatus.WITHIN, Health.STALE),
        (Freshness.STALE, RangeStatus.BAD_RECORD, Health.STALE),
        (Freshness.LATE, None, Health.LATE),
        (Freshness.FRESH, RangeStatus.BAD_RECORD, Health.HEALTHY),
        (Freshness.FRESH, RangeStatus.WITHIN, Health.HEALTHY),
        (Freshness.FRESH, None, Health.HEALTHY),
    ],
)
def test_overall_health_precedence(
    freshness: Freshness | None, range_status: RangeStatus | None, expected: Health
) -> None:
    assert overall_health(freshness, range_status) is expected


def test_health_css_classes() -> None:
    assert [h.css_class for h in Health] == [
        "gw-healthy",
        "gw-late",
        "gw-stale",
        "gw-out-of-range",
        "gw-unknown",
    ]


def _mixed() -> SiteModel:
    stations = [
        _station("ok", "Bravo"),
        _station("ok2", "alpha"),
        _station("late", "Late"),
        _station("stale", "Stale"),
        _station("far", "Zulu"),
        _station("bad", "Bad", scale=StageScale(None, None, 2.0, 1.0)),
        _station("silent", "Silent"),
    ]
    latest = _snap(
        0,
        _r("ok", 0.25),
        _r("ok2", 0.25),
        _r("late", 7),
        _r("stale", 72),
        _r("far", 72, value=9.0),
        _r("bad", 0.25),
        Reading("not-a-gauge", NOW, 1.0),
    )
    return build_model(_site([_snap(1, _r("ok", 1.25)), latest], stations))


def test_gauges_are_sorted_worst_first_then_by_label() -> None:
    model = _mixed()
    assert [(g.station.label, g.health) for g in model.gauges] == [
        ("Zulu", Health.OUT_OF_RANGE),
        ("Stale", Health.STALE),
        ("Late", Health.LATE),
        ("Silent", Health.UNKNOWN),
        ("alpha", Health.HEALTHY),
        ("Bad", Health.HEALTHY),
        ("Bravo", Health.HEALTHY),
    ]
    assert [g.station.label for g in model.flagged] == ["Zulu", "Stale", "Late"]


def test_headline_counts() -> None:
    model = _mixed()
    assert model.taken_at == NOW
    assert model.has_stations
    assert (
        model.judged,
        model.healthy,
        model.late,
        model.stale,
        model.out_of_range,
        model.unknown,
        model.not_judged,
        model.bad_records,
    ) == (6, 3, 1, 1, 1, 1, 0, 1)
    assert sum(model.counts.values()) == len(model.gauges) == 7


def test_records_carry_their_judgements() -> None:
    by_id = {g.measure_id: g for g in _mixed().gauges}
    silent = by_id["silent-m"]
    assert silent.freshness is None
    assert silent.range is None
    assert silent.series == ()
    far = by_id["far-m"]
    assert far.freshness is not None
    assert far.freshness.freshness is Freshness.STALE
    assert far.range is not None
    assert far.range.status is RangeStatus.OUT_OF_RANGE
    bad = by_id["bad-m"]
    assert bad.range is not None
    assert bad.range.status is RangeStatus.BAD_RECORD
    assert by_id["ok-m"].series == (
        (NOW - timedelta(hours=1.25), 1.0),
        (NOW - timedelta(hours=0.25), 1.0),
    )


def test_a_stale_gauges_repeated_reading_is_one_point() -> None:
    old = _r("s", 72, value=0.5)
    snaps = [_snap(h, old) for h in (3, 2, 1, 0)]
    (gauge,) = build_model(_site(snaps, [_station("s")])).gauges
    assert gauge.series == ((old.time, 0.5),)
    assert gauge.health is Health.STALE


def test_series_is_sorted_and_a_revised_value_wins() -> None:
    first = _snap(2, _r("s", 2, value=1.0), _r("s", 3, value=0.5))
    second = _snap(0, _r("s", 2, value=1.5), _r("s", 0, value=2.0))
    (gauge,) = build_model(_site([first, second], [_station("s")])).gauges
    assert gauge.series == (
        (NOW - timedelta(hours=3), 0.5),
        (NOW - timedelta(hours=2), 1.5),
        (NOW, 2.0),
    )


def test_duplicate_readings_in_the_latest_snapshot_use_the_newest() -> None:
    snap = _snap(0, _r("s", 0, value=9.0), _r("s", 72, value=1.0))
    (gauge,) = build_model(_site([snap], [_station("s")])).gauges
    assert gauge.freshness is not None
    assert gauge.freshness.age == timedelta(0)
    assert gauge.range is not None
    assert gauge.range.value == 9.0
    assert gauge.health is Health.OUT_OF_RANGE


def test_suspended_closed_and_non_level_measures_are_left_out() -> None:
    stations = [
        _station("on"),
        _station("off", status=StationStatus.SUSPENDED),
        _station("gone", status=StationStatus.CLOSED),
        _station("rain", parameter="rainfall"),
        _station("odd", status=StationStatus.UNKNOWN),
    ]
    readings = [_r(s.reference, 0) for s in stations]
    model = build_model(_site([_snap(0, *readings)], stations))
    assert sorted(g.measure_id for g in model.gauges) == ["odd-m", "on-m"]
    assert model.not_judged == 2
    assert model.judged == 2


def test_a_measure_listed_at_an_active_station_too_is_judged() -> None:
    measure = Measure("shared-m", "level", 900, "m", "Stage")
    active = Station("A", "A", None, StationStatus.ACTIVE, (measure,), SCALE)
    closed = Station("C", "C", None, StationStatus.CLOSED, (measure,), SCALE)
    model = build_model(_site([_snap(0, _r("shared", 0))], [closed, active]))
    assert [g.station.reference for g in model.gauges] == ["A"]
    assert model.not_judged == 0


def test_no_station_list_gives_no_gauges() -> None:
    model = build_model(_site([_snap(30, _r("s", 30)), _snap(0, _r("s", 0))], None))
    assert not model.has_stations
    assert model.gauges == ()
    assert model.taken_at == NOW
    assert model.history_hours == 30
    assert model.judged == 0
    assert model.flagged == ()


def test_no_snapshot_gives_an_empty_model() -> None:
    model = build_model(_site([], [_station("s")]))
    assert model.taken_at is None
    assert model.has_stations
    assert model.gauges == ()
    assert model.history_hours == 0
    assert model.short_history
    assert all(count == 0 for count in model.counts.values())
    assert model.counts.keys() == set(Health)


def test_short_and_sufficient_history() -> None:
    station = [_station("s")]
    short = [_snap(MIN_HISTORY_HOURS - 1, _r("s", 23)), _snap(0, _r("s", 0))]
    enough = [_snap(MIN_HISTORY_HOURS, _r("s", 24)), _snap(0, _r("s", 0))]
    assert build_model(_site(short, station)).short_history
    model = build_model(_site(enough, station))
    assert model.history_hours == MIN_HISTORY_HOURS
    assert not model.short_history


def test_model_from_recorded_fixtures() -> None:
    stations, _ = parse_stations(
        json.loads((DATA / "stations-full-sample.json").read_text())
    )
    readings, _ = parse_readings(
        json.loads((DATA / "readings-latest-sample.json").read_text())
    )
    # Give every fixture measure a reading so each is judged, plus the real ones.
    extra = tuple(Reading(m.measure_id, NOW, 0.5) for s in stations for m in s.measures)
    model = build_model(_site([Snapshot(NOW, (*readings, *extra))], stations))
    level = {
        m.measure_id
        for s in stations
        if s.status not in {StationStatus.SUSPENDED, StationStatus.CLOSED}
        for m in s.measures
    }
    assert {g.measure_id for g in model.gauges} == level
    assert model.unknown == 0
    assert model.judged == len(level)
    assert all(g.measure.parameter == "level" for g in model.gauges)
