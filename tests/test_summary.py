"""Tests for the daily summary and the ``gaugewatch summarise`` command."""

import gzip
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from gaugewatch.cli import main
from gaugewatch.models import Reading
from gaugewatch.report import MEASURE_PREFIX
from gaugewatch.rules import (
    Freshness,
    FreshnessJudgement,
    RangeJudgement,
    RangeStatus,
)
from gaugewatch.snapshots import write_snapshot
from gaugewatch.stations import write_stations
from gaugewatch.summary import (
    HEADER,
    Rule,
    SummaryRow,
    read_summary,
    summarise,
    write_summary,
)

NOW = datetime(2026, 12, 16, 6, 53, tzinfo=UTC)
HEADER_LINE = ",".join(HEADER)
# NOW as it is written in a summary file.
T = "2026-12-16T06:53:00+00:00"


def _reading(name: str, hours_ago: float, value: float = 1.0) -> Reading:
    return Reading(MEASURE_PREFIX + name, NOW - timedelta(hours=hours_ago), value)


def _fresh(name: str, freshness: Freshness, hours_ago: float) -> FreshnessJudgement:
    age = timedelta(hours=hours_ago)
    return FreshnessJudgement(MEASURE_PREFIX + name, NOW - age, age, freshness)


def _range(name: str, value: float, status: RangeStatus) -> RangeJudgement:
    return RangeJudgement(MEASURE_PREFIX + name, value, 0.0, 1.0, status)


def _row(name: str, rule: Rule, state: str) -> SummaryRow:
    return SummaryRow(MEASURE_PREFIX + name, rule, state, 0.5, NOW, NOW)


def _write_text(path: Path, text: str) -> Path:
    path.write_bytes(gzip.compress(text.encode(), mtime=0))
    return path


# Building rows


def test_one_row_per_measure_and_rule_with_every_state() -> None:
    readings = [
        _reading("a", 0.5, 0.25),
        _reading("b", 7),
        _reading("c", 72, -3.5),
        _reading("d", 0.5),
    ]
    rows = summarise(
        readings,
        NOW,
        [
            _fresh("a", Freshness.FRESH, 0.5),
            _fresh("b", Freshness.LATE, 7),
            _fresh("c", Freshness.STALE, 72),
        ],
        [
            _range("a", 0.25, RangeStatus.WITHIN),
            _range("c", -3.5, RangeStatus.OUT_OF_RANGE),
            _range("d", 1.0, RangeStatus.BAD_RECORD),
        ],
    )
    assert [
        (r.measure_id.removeprefix(MEASURE_PREFIX), r.rule, r.state) for r in rows
    ] == [
        ("a", Rule.FRESHNESS, "fresh"),
        ("a", Rule.RANGE, "within"),
        ("b", Rule.FRESHNESS, "late"),
        ("c", Rule.FRESHNESS, "stale"),
        ("c", Rule.RANGE, "out-of-range"),
        ("d", Rule.RANGE, "bad-record"),
    ]
    stale = rows[3]
    assert stale.value == -3.5
    assert stale.last_reading == NOW - timedelta(hours=72)
    assert stale.run_at == NOW


def test_rows_use_each_measures_newest_reading() -> None:
    readings = [_reading("a", 2, 9.0), _reading("a", 1, 3.0), _reading("a", 3, 7.0)]
    (row,) = summarise(readings, NOW, [_fresh("a", Freshness.FRESH, 1)], [])
    assert row.value == 3.0
    assert row.last_reading == NOW - timedelta(hours=1)


def test_a_judgement_without_a_reading_is_left_out() -> None:
    rows = summarise(
        [],
        NOW,
        [_fresh("gone", Freshness.FRESH, 1)],
        [_range("gone", 0.5, RangeStatus.WITHIN)],
    )
    assert rows == []


def test_times_are_stored_in_utc() -> None:
    plus_one = datetime(2026, 12, 16, 8, 53, tzinfo=timezone(timedelta(hours=1)))
    (row,) = summarise(
        [_reading("a", 1)], plus_one, [_fresh("a", Freshness.FRESH, 1)], []
    )
    assert row.run_at.tzinfo is UTC
    assert row.run_at == datetime(2026, 12, 16, 7, 53, tzinfo=UTC)


def test_the_run_time_must_have_a_time_zone() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        summarise([], NOW.replace(tzinfo=None), [], [])


# Writing and reading back


def test_a_summary_reads_back_as_written(tmp_path: Path) -> None:
    rows = [
        _row("b", Rule.FRESHNESS, "stale"),
        _row("a", Rule.RANGE, "out-of-range"),
        _row("a", Rule.FRESHNESS, "fresh"),
    ]
    path = write_summary(tmp_path / "summaries" / "2026-12-16.csv.gz", rows)
    back, problems = read_summary(path)
    assert problems == []
    assert back == sorted(rows, key=lambda r: (r.measure_id, r.rule.value))
    assert not list(path.parent.glob("*.tmp"))


def test_the_file_is_sorted_csv_with_the_run_time(tmp_path: Path) -> None:
    path = write_summary(
        tmp_path / "s.csv.gz",
        [_row("b", Rule.FRESHNESS, "late"), _row("a", Rule.FRESHNESS, "fresh")],
    )
    lines = gzip.decompress(path.read_bytes()).decode().splitlines()
    assert lines == [
        HEADER_LINE,
        f"{MEASURE_PREFIX}a,freshness,fresh,0.5,{T},{T}",
        f"{MEASURE_PREFIX}b,freshness,late,0.5,{T},{T}",
    ]


def test_identical_input_gives_identical_bytes(tmp_path: Path) -> None:
    rows = [_row(name, Rule.FRESHNESS, "fresh") for name in ("c", "a", "b")]
    first = write_summary(tmp_path / "1.csv.gz", rows).read_bytes()
    second = write_summary(tmp_path / "2.csv.gz", list(reversed(rows))).read_bytes()
    assert first == second


def test_an_empty_summary_has_just_the_header(tmp_path: Path) -> None:
    path = write_summary(tmp_path / "s.csv.gz", [])
    assert gzip.decompress(path.read_bytes()).decode() == HEADER_LINE + "\n"
    assert read_summary(path) == ([], [])


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        (f"m,freshness,fresh,0.5,{T}", "expected 6 fields, found 5"),
        (f",freshness,fresh,0.5,{T},{T}", "no measure"),
        (f"m,flatline,flat,0.5,{T},{T}", "'flatline'"),
        (f"m,range,stale,0.5,{T},{T}", "unknown range state 'stale'"),
        (f"m,freshness,fresh,high,{T},{T}", "could not convert"),
        (f"m,freshness,fresh,0.5,yesterday,{T}", "yesterday"),
        (f"m,freshness,fresh,0.5,{T},2026-12-16T06:53:00", "without a time zone"),
    ],
)
def test_bad_rows_are_reported_and_the_rest_kept(
    tmp_path: Path, line: str, reason: str
) -> None:
    good = f"g,range,within,0.5,{T},{T}"
    path = _write_text(tmp_path / "s.csv.gz", f"{HEADER_LINE}\n{line}\n{good}\n")
    rows, problems = read_summary(path)
    assert [r.measure_id for r in rows] == ["g"]
    (problem,) = problems
    assert problem.item_id == "s.csv.gz:2"
    assert problem.reason.startswith("bad row: ")
    assert reason in problem.reason


def test_a_file_with_the_wrong_header_is_reported(tmp_path: Path) -> None:
    path = _write_text(tmp_path / "s.csv.gz", "measure,time,value\nm,t,1\n")
    rows, problems = read_summary(path)
    assert rows == []
    assert [(p.item_id, p.reason) for p in problems] == [
        ("s.csv.gz", "unexpected header")
    ]


@pytest.mark.parametrize(
    "content", [b"not gzip at all", gzip.compress(b"\xff\xfe\xfa", mtime=0), None]
)
def test_an_unreadable_file_is_reported(tmp_path: Path, content: bytes | None) -> None:
    path = tmp_path / "s.csv.gz"
    if content is not None:
        path.write_bytes(content)
    rows, problems = read_summary(path)
    assert rows == []
    (problem,) = problems
    assert problem.item_id == "s.csv.gz"
    assert problem.reason.startswith("unreadable summary: ")


# The command


def _level(reference: str, name: str, *, status: str = "Active") -> dict[str, object]:
    return {
        "stationReference": reference,
        "label": reference,
        "status": f"http://environment.data.gov.uk/flood-monitoring/def/core/status{status}",
        "measures": [
            {"@id": MEASURE_PREFIX + name, "parameter": "level", "qualifier": "Stage"}
        ],
        "stageScale": {"minOnRecord": {"value": 0.0}, "maxOnRecord": {"value": 1.0}},
    }


def test_the_command_summarises_the_gauges_the_site_judges(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_snapshot(
        tmp_path,
        NOW,
        [
            _reading("ok", 0.5, 0.5),
            _reading("deep", 72, -9.0),
            _reading("shut", 0.5),
            _reading("rain", 0.5),
        ],
    )
    rainfall = {
        "stationReference": "R1",
        "label": "Rain gauge",
        "measures": [{"@id": MEASURE_PREFIX + "rain", "parameter": "rainfall"}],
    }
    payload = {
        "items": [
            _level("S1", "ok"),
            _level("S2", "deep"),
            _level("S3", "shut", status="Closed"),
            rainfall,
        ]
    }
    write_stations(tmp_path, NOW, payload)
    output = tmp_path / "out" / "summaries" / "2026-12-16.csv.gz"
    args = ["summarise", "--snapshots", str(tmp_path), "--output", str(output)]
    assert main(args, clock=lambda: NOW) == 0
    assert f"Wrote 4 summary rows to {output}." in capsys.readouterr().out
    rows, problems = read_summary(output)
    assert problems == []
    assert [
        (r.measure_id.removeprefix(MEASURE_PREFIX), r.rule.value, r.state) for r in rows
    ] == [
        ("deep", "freshness", "stale"),
        ("deep", "range", "out-of-range"),
        ("ok", "freshness", "fresh"),
        ("ok", "range", "within"),
    ]
    assert {r.run_at for r in rows} == {NOW}


def test_the_command_needs_a_recent_snapshot(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "s.csv.gz"
    args = ["summarise", "--snapshots", str(tmp_path), "--output", str(output)]
    assert main(args, clock=lambda: NOW) == 1
    assert "no snapshot from the last 14 days" in capsys.readouterr().err
    assert not output.exists()


def test_the_command_needs_a_station_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_snapshot(tmp_path, NOW, [_reading("ok", 0.5)])
    (tmp_path / "20261216T0500Z.csv.gz").write_bytes(b"broken")
    output = tmp_path / "s.csv.gz"
    args = ["summarise", "--snapshots", str(tmp_path), "--output", str(output)]
    assert main(args, clock=lambda: NOW) == 1
    err = capsys.readouterr().err
    assert "gaugewatch: skipped 20261216T0500Z.csv.gz: unreadable snapshot" in err
    assert "no station list" in err
    assert not output.exists()


def test_the_output_option_is_required() -> None:
    with pytest.raises(SystemExit):
        main(["summarise"], clock=lambda: NOW)
