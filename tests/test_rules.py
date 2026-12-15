"""Tests for the freshness rule."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from gaugewatch.models import (
    Measure,
    Reading,
    StageScale,
    Station,
    StationStatus,
)
from gaugewatch.parse import parse_readings
from gaugewatch.rules import (
    Freshness,
    RangeStatus,
    classify_age,
    judge_freshness,
    judge_range,
    scale_for,
)

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (timedelta(minutes=-10), Freshness.FRESH),
        (timedelta(0), Freshness.FRESH),
        (timedelta(hours=6) - timedelta(seconds=1), Freshness.FRESH),
        (timedelta(hours=6), Freshness.LATE),
        (timedelta(hours=48) - timedelta(seconds=1), Freshness.LATE),
        (timedelta(hours=48), Freshness.STALE),
        (timedelta(days=30), Freshness.STALE),
    ],
)
def test_thresholds(age: timedelta, expected: Freshness) -> None:
    assert classify_age(age) is expected


def test_each_measure_is_judged_once_by_its_newest_reading() -> None:
    readings = [
        Reading("a", NOW - timedelta(hours=50), 1.0),
        Reading("a", NOW - timedelta(minutes=15), 1.1),
        Reading("b", NOW - timedelta(hours=7), 2.0),
        Reading("a", NOW - timedelta(hours=1), 1.2),
    ]
    judgements = judge_freshness(readings, NOW)
    assert [(j.measure_id, j.freshness) for j in judgements] == [
        ("b", Freshness.LATE),
        ("a", Freshness.FRESH),
    ]
    assert judgements[1].age == timedelta(minutes=15)


def test_ages_are_measured_from_the_snapshot_not_the_clock() -> None:
    old_snapshot = datetime(2020, 1, 1, tzinfo=UTC)
    reading = Reading("a", old_snapshot - timedelta(hours=1), 1.0)
    (judgement,) = judge_freshness([reading], old_snapshot)
    assert judgement.freshness is Freshness.FRESH


def test_the_recorded_stale_gauge_is_stale(ea_json: Callable[[str], Any]) -> None:
    readings, _ = parse_readings(ea_json("station-E4405-readings.json"))
    (judgement,) = judge_freshness(readings, datetime(2026, 12, 15, 18, 36, tzinfo=UTC))
    assert judgement.freshness is Freshness.STALE


# --- range on record ----------------------------------------------------------------


def _scale(low: float | None, high: float | None) -> StageScale:
    return StageScale(None, None, low, high)


def _pair(
    qualifier: str | None = "Stage",
    stage: StageScale | None = None,
    downstage: StageScale | None = None,
    measure_id: str = "m",
) -> tuple[Station, Measure]:
    measure = Measure(measure_id, "level", 900, "m", qualifier)
    station = Station(
        "S", "Gauge", None, StationStatus.ACTIVE, (measure,), stage, downstage
    )
    return station, measure


def test_each_qualifier_uses_its_own_scale() -> None:
    up, down = _scale(0, 1), _scale(5, 6)
    assert scale_for(*_pair("Stage", up, down)) is up
    assert scale_for(*_pair("Downstream Stage", up, down)) is down
    assert scale_for(*_pair("Tidal Level", up, down)) is None
    assert scale_for(*_pair(None, up, down)) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.5, RangeStatus.WITHIN),
        (-0.5, RangeStatus.WITHIN),  # exactly 50% below: not more than the margin
        (1.5, RangeStatus.WITHIN),
        (-0.51, RangeStatus.OUT_OF_RANGE),
        (1.51, RangeStatus.OUT_OF_RANGE),
        (-27.0, RangeStatus.OUT_OF_RANGE),
    ],
)
def test_only_gross_breaches_are_out_of_range(
    value: float, expected: RangeStatus
) -> None:
    (judgement,) = judge_range(
        [Reading("m", NOW, value)], {"m": _pair(stage=_scale(0, 1))}
    )
    assert judgement.status is expected


@pytest.mark.parametrize(("low", "high"), [(102.7, 0.5), (1.0, 1.0)])
def test_a_record_without_a_span_is_a_bad_record(low: float, high: float) -> None:
    (judgement,) = judge_range(
        [Reading("m", NOW, 0.3)], {"m": _pair(stage=_scale(low, high))}
    )
    assert judgement.status is RangeStatus.BAD_RECORD
    assert judgement.beyond == 0.0


@pytest.mark.parametrize(
    "pairs",
    [
        {},
        {"m": _pair("Groundwater", stage=_scale(0, 1))},
        {"m": _pair(stage=None)},
        {"m": _pair(stage=_scale(None, 1))},
        {"m": _pair(stage=_scale(0, None))},
    ],
)
def test_readings_without_a_usable_scale_are_not_judged(
    pairs: dict[str, tuple[Station, Measure]],
) -> None:
    assert judge_range([Reading("m", NOW, 99.0)], pairs) == []


def test_range_judgements_are_bad_records_first_then_worst() -> None:
    pairs = {
        "ok": _pair(stage=_scale(0, 1), measure_id="ok"),
        "far": _pair(stage=_scale(0, 1), measure_id="far"),
        "farther": _pair(stage=_scale(0, 1), measure_id="farther"),
        "bad": _pair(stage=_scale(2, 1), measure_id="bad"),
    }
    readings = [
        Reading("ok", NOW, 0.5),
        Reading("far", NOW, 3.0),
        Reading("farther", NOW, -9.0),
        Reading("bad", NOW, 0.5),
    ]
    order = [j.measure_id for j in judge_range(readings, pairs)]
    assert order == ["bad", "farther", "far", "ok"]
    assert judge_range([Reading("far", NOW, 3.0)], pairs)[0].beyond == 2.0
