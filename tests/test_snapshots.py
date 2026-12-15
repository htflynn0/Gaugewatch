"""Tests for gaugewatch.snapshots: write, read back, window and prune."""

import gzip
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from gaugewatch.models import Reading
from gaugewatch.snapshots import (
    load_window,
    prune,
    snapshot_path,
    write_snapshot,
)

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)


def _readings(value: float = 1.25) -> list[Reading]:
    return [
        Reading("m2", NOW - timedelta(minutes=5), value),
        Reading("m1", NOW - timedelta(hours=50), -0.5),
    ]


def test_a_snapshot_round_trips(tmp_path: Path) -> None:
    write_snapshot(tmp_path, NOW, _readings())
    snapshots, problems = load_window(tmp_path, NOW)
    assert problems == []
    assert len(snapshots) == 1
    assert snapshots[0].taken_at == NOW
    assert sorted(snapshots[0].readings, key=lambda r: r.measure_id) == sorted(
        _readings(), key=lambda r: r.measure_id
    )


def test_files_are_named_by_utc_time(tmp_path: Path) -> None:
    plus_one = timezone(timedelta(hours=1))
    path = write_snapshot(tmp_path, datetime(2026, 12, 15, 20, 30, tzinfo=plus_one), [])
    assert path.name == "20261215T1930Z.csv.gz"


def test_identical_readings_give_identical_files(tmp_path: Path) -> None:
    first = write_snapshot(tmp_path / "a", NOW, _readings()).read_bytes()
    second = write_snapshot(tmp_path / "b", NOW, _readings()).read_bytes()
    assert first == second


def test_values_keep_full_precision(tmp_path: Path) -> None:
    write_snapshot(tmp_path, NOW, [Reading("m", NOW, 0.1 + 0.2)])
    (snapshot,), _ = load_window(tmp_path, NOW)
    assert snapshot.readings[0].value == 0.1 + 0.2


def test_naive_time_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        write_snapshot(tmp_path, datetime(2026, 12, 15), [])


def test_window_is_oldest_first_and_bounded(tmp_path: Path) -> None:
    for hours in (0, 1, 24 * 14, 24 * 14 + 1):
        write_snapshot(tmp_path, NOW - timedelta(hours=hours), [])
    write_snapshot(tmp_path, NOW + timedelta(hours=1), [])
    snapshots, _ = load_window(tmp_path, NOW)
    times = [s.taken_at for s in snapshots]
    assert times == [NOW - timedelta(days=14), NOW - timedelta(hours=1), NOW]


def test_a_missing_folder_is_an_empty_window(tmp_path: Path) -> None:
    assert load_window(tmp_path / "nope", NOW) == ([], [])
    assert prune(tmp_path / "nope", NOW) == []


def test_a_corrupt_file_is_reported_and_skipped(tmp_path: Path) -> None:
    write_snapshot(tmp_path, NOW, _readings())
    snapshot_path(tmp_path, NOW - timedelta(hours=1)).write_bytes(b"not gzip")
    snapshots, problems = load_window(tmp_path, NOW)
    assert len(snapshots) == 1
    assert "unreadable snapshot" in problems[0].reason


def test_a_wrong_header_is_reported(tmp_path: Path) -> None:
    snapshot_path(tmp_path, NOW).write_bytes(gzip.compress(b"a,b,c\n"))
    snapshots, problems = load_window(tmp_path, NOW)
    assert snapshots == []
    assert "unexpected header" in problems[0].reason


def test_a_bad_row_is_reported_and_the_rest_kept(tmp_path: Path) -> None:
    body = (
        "measure,time,value\n"
        "m1,2026-12-15T17:00:00+00:00,1.5\n"
        "m2,yesterday,1.5\n"
        "m3,2026-12-15T17:00:00+00:00\n"
    )
    snapshot_path(tmp_path, NOW).write_bytes(gzip.compress(body.encode()))
    (snapshot,), problems = load_window(tmp_path, NOW)
    assert [r.measure_id for r in snapshot.readings] == ["m1"]
    assert [p.item_id for p in problems] == [
        "20261215T1800Z.csv.gz:3",
        "20261215T1800Z.csv.gz:4",
    ]


def test_prune_deletes_only_old_snapshots_and_temp_files(tmp_path: Path) -> None:
    old = write_snapshot(tmp_path, NOW - timedelta(days=15), [])
    kept = write_snapshot(tmp_path, NOW - timedelta(days=1), [])
    leftover = tmp_path / "20261215T1700Z.csv.gz.tmp"
    leftover.write_bytes(b"")
    unrelated = tmp_path / "notes.csv.gz"
    unrelated.write_bytes(b"")
    removed = prune(tmp_path, NOW)
    assert set(removed) == {old, leftover}
    assert kept.exists()
    assert unrelated.exists()
