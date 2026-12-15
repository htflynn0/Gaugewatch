"""Tests for the freshness rule."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from gaugewatch.models import Reading
from gaugewatch.parse import parse_readings
from gaugewatch.rules import Freshness, classify_age, judge_freshness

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
