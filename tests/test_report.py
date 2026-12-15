"""Tests for the Markdown report and the ``gaugewatch report`` command."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from gaugewatch import report
from gaugewatch.cli import main
from gaugewatch.models import Reading, Station, StationStatus
from gaugewatch.report import MEASURE_PREFIX, render_report
from gaugewatch.rules import RangeJudgement, RangeStatus, judge_freshness
from gaugewatch.snapshots import write_snapshot
from gaugewatch.stations import write_stations

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)


def _reading(name: str, age: timedelta) -> Reading:
    return Reading(MEASURE_PREFIX + name, NOW - age, 1.0)


READINGS = [
    _reading("fresh-1", timedelta(minutes=15)),
    _reading("fresh-2", timedelta(hours=1)),
    _reading("late", timedelta(hours=7)),
    _reading("stale", timedelta(days=3, hours=5)),
]


def test_counts_shares_and_stale_list() -> None:
    text = render_report(judge_freshness(READINGS, NOW), NOW)
    assert "Snapshot taken 2026-12-15 18:00 UTC: 4 measures judged." in text
    assert "No station list yet" in text
    assert "| Fresh | under 6 h | 2 | 50.0% |" in text
    assert "| Late | 6 h to 48 h | 1 | 25.0% |" in text
    assert "| Stale | 48 h or more | 1 | 25.0% |" in text
    assert "| - | `stale` | 2026-12-12 13:00 | 3 d 5 h |" in text


def test_always_carries_the_licence_attribution() -> None:
    text = render_report([], NOW)
    assert "Open Government Licence v3.0" in text
    assert "not endorsed by the Environment Agency" in text


def test_an_empty_snapshot_has_no_shares_and_no_stale_list() -> None:
    text = render_report([], NOW)
    assert "| Fresh | under 6 h | 0 | - |" in text
    assert "None." in text


def test_a_long_stale_list_is_cut_short(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "LIST_LIMIT", 2)
    stale = [_reading(f"s{i}", timedelta(days=3, hours=i)) for i in range(5)]
    text = render_report(judge_freshness(stale, NOW), NOW)
    assert text.count("| - | `s") == 2
    assert "...and 3 more." in text


def test_short_silences_show_hours_only() -> None:
    almost = [_reading("x", timedelta(hours=49))]
    assert "| 2 d 1 h |" in render_report(judge_freshness(almost, NOW), NOW)


def test_the_command_reports_the_newest_snapshot(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_snapshot(tmp_path, NOW - timedelta(hours=1), [])
    write_snapshot(tmp_path, NOW, READINGS)
    assert main(["report", "--snapshots", str(tmp_path)], clock=lambda: NOW) == 0
    assert "4 measures judged" in capsys.readouterr().out


def test_the_command_writes_a_file(tmp_path: Path) -> None:
    write_snapshot(tmp_path / "s", NOW, READINGS)
    out = tmp_path / "site" / "report.md"
    code = main(
        ["report", "--snapshots", str(tmp_path / "s"), "--output", str(out)],
        clock=lambda: NOW,
    )
    assert code == 0
    assert out.read_text(encoding="utf-8").startswith("# Gaugewatch report")


def test_the_command_fails_without_a_recent_snapshot(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_snapshot(tmp_path, NOW - timedelta(days=20), READINGS)
    (tmp_path / "20261215T1700Z.csv.gz").write_bytes(b"corrupt")
    assert main(["report", "--snapshots", str(tmp_path)], clock=lambda: NOW) == 1
    err = capsys.readouterr().err
    assert "skipped 20261215T1700Z.csv.gz" in err
    assert "run 'gaugewatch collect' first" in err


def _station(label: str, river: str | None, status: StationStatus) -> Station:
    return Station("S", label, river, status, (), None)


def test_with_stations_only_level_gauges_at_working_stations_are_judged() -> None:
    stations = {
        MEASURE_PREFIX + "fresh-1": _station("A", "Aire", StationStatus.ACTIVE),
        MEASURE_PREFIX + "late": _station("B", None, StationStatus.UNKNOWN),
        MEASURE_PREFIX + "stale": _station("C | x", "Calder", StationStatus.ACTIVE),
        MEASURE_PREFIX + "fresh-2": _station("D", "Don", StationStatus.SUSPENDED),
    }
    text = render_report(judge_freshness(READINGS, NOW), NOW, stations)
    assert "3 measures judged" in text
    assert "1 more at suspended or closed stations" in text
    assert "| C / x (Calder) | `stale` |" in text


def test_a_stale_gauge_without_a_river_shows_its_name_only() -> None:
    stations = {MEASURE_PREFIX + "stale": _station("C", None, StationStatus.ACTIVE)}
    text = render_report(judge_freshness(READINGS, NOW), NOW, stations)
    assert "| C | `stale` |" in text


def test_the_command_uses_the_stored_station_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_snapshot(tmp_path, NOW, READINGS)
    payload = {
        "items": [
            {
                "stationReference": "S9",
                "label": "Weir Gauge",
                "riverName": "Wharfe",
                "measures": [{"@id": MEASURE_PREFIX + "stale", "parameter": "level"}],
            }
        ]
    }
    write_stations(tmp_path, NOW, payload)
    assert main(["report", "--snapshots", str(tmp_path)], clock=lambda: NOW) == 0
    out = capsys.readouterr().out
    assert "1 measures judged" in out
    assert "| Weir Gauge (Wharfe) | `stale` |" in out


def _range(
    name: str, value: float, low: float, high: float, status: RangeStatus
) -> RangeJudgement:
    return RangeJudgement(MEASURE_PREFIX + name, value, low, high, status)


RANGE_STATIONS = {
    MEASURE_PREFIX + name: _station(name.title(), "Test", status)
    for name, status in [
        ("low", StationStatus.ACTIVE),
        ("inside", StationStatus.UNKNOWN),
        ("broken", StationStatus.ACTIVE),
        ("closed", StationStatus.CLOSED),
    ]
}


def test_range_sections_list_breaches_and_bad_records() -> None:
    ranges = [
        _range("broken", 0.3, 102.7, 0.5, RangeStatus.BAD_RECORD),
        _range("low", -27.654, 0.382, 1.735, RangeStatus.OUT_OF_RANGE),
        _range("inside", 0.5, 0, 1, RangeStatus.WITHIN),
        _range("closed", -50, 0, 1, RangeStatus.OUT_OF_RANGE),
    ]
    text = render_report([], NOW, RANGE_STATIONS, ranges)
    assert "1 of 2 gauges with a usable record" in text
    assert "| Low (Test) | `low` | -27.654 | 0.382 to 1.735 | 2,072% |" in text
    assert "| Broken (Test) | `broken` | 102.7 | 0.5 |" in text
    assert "`closed`" not in text


def test_range_sections_say_none_when_clean() -> None:
    text = render_report(
        [], NOW, RANGE_STATIONS, [_range("inside", 0.5, 0, 1, RangeStatus.WITHIN)]
    )
    section = text.split("## Readings far outside")[1]
    assert section.count("None.") == 2


def test_long_range_lists_are_cut_short(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "LIST_LIMIT", 1)
    stations = {
        MEASURE_PREFIX + f"g{i}": _station(f"G{i}", None, StationStatus.ACTIVE)
        for i in range(4)
    }
    ranges = [
        _range("g0", 9, 0, 1, RangeStatus.OUT_OF_RANGE),
        _range("g1", 8, 0, 1, RangeStatus.OUT_OF_RANGE),
        _range("g2", 0, 2, 1, RangeStatus.BAD_RECORD),
        _range("g3", 0, 3, 1, RangeStatus.BAD_RECORD),
    ]
    text = render_report([], NOW, stations, ranges)
    assert text.count("...and 1 more.") == 2


def test_without_stations_there_are_no_range_sections() -> None:
    ranges = [_range("low", -27, 0, 1, RangeStatus.OUT_OF_RANGE)]
    assert "far outside" not in render_report([], NOW, None, ranges)


def test_the_command_reports_out_of_range_gauges(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_snapshot(tmp_path, NOW, [Reading(MEASURE_PREFIX + "deep", NOW, -27.0)])
    payload = {
        "items": [
            {
                "stationReference": "S1",
                "label": "Deep Gauge",
                "measures": [
                    {
                        "@id": MEASURE_PREFIX + "deep",
                        "parameter": "level",
                        "qualifier": "Stage",
                    }
                ],
                "stageScale": {
                    "minOnRecord": {"value": 0.4},
                    "maxOnRecord": {"value": 1.7},
                },
            }
        ]
    }
    write_stations(tmp_path, NOW, payload)
    assert main(["report", "--snapshots", str(tmp_path)], clock=lambda: NOW) == 0
    assert "| Deep Gauge | `deep` | -27 | 0.4 to 1.7 |" in capsys.readouterr().out
