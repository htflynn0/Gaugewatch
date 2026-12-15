"""Tests for the collect run and the ``gaugewatch collect`` command."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from gaugewatch import cli
from gaugewatch.cli import main
from gaugewatch.client import EAClient, TruncatedResponseError
from gaugewatch.collect import collect
from gaugewatch.models import Problem, Reading
from gaugewatch.snapshots import load_window, write_snapshot
from gaugewatch.transport import FetchError

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)


class FakeSource:
    def __init__(
        self,
        readings: list[Reading] | None = None,
        problems: list[Problem] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.readings = readings or [Reading("m1", NOW, 1.0)]
        self.problems = problems or []
        self.error = error

    def latest_readings(self) -> tuple[list[Reading], list[Problem]]:
        if self.error:
            raise self.error
        return self.readings, self.problems


def test_collect_saves_a_snapshot_and_prunes(tmp_path: Path) -> None:
    write_snapshot(tmp_path, NOW - timedelta(days=20), [])
    result = collect(FakeSource(), tmp_path, NOW)
    assert result.readings == 1
    assert result.pruned == 1
    snapshots, _ = load_window(tmp_path, NOW)
    assert [s.taken_at for s in snapshots] == [NOW]


def test_the_command_reports_what_it_saved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        ["collect", "--snapshots", str(tmp_path)],
        source_factory=FakeSource,
        clock=lambda: NOW,
    )
    out, err = capsys.readouterr()
    assert code == 0
    assert "Saved 1 readings" in out
    assert "20261215T1800Z.csv.gz" in out
    assert err == ""


def test_the_command_lists_skipped_items(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    problems = [Problem(f"r{i}", "bad value") for i in range(7)]
    code = main(
        ["collect", "--snapshots", str(tmp_path)],
        source_factory=lambda: FakeSource(problems=problems),
        clock=lambda: NOW,
    )
    err = capsys.readouterr().err
    assert code == 0
    assert "Skipped 7 item(s)" in err
    assert "r4: bad value" in err
    assert "r5" not in err
    assert "and 2 more" in err


def test_the_command_lists_a_few_skipped_items_in_full(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(
        ["collect", "--snapshots", str(tmp_path)],
        source_factory=lambda: FakeSource(problems=[Problem("r0", "bad")]),
        clock=lambda: NOW,
    )
    assert "more" not in capsys.readouterr().err


@pytest.mark.parametrize(
    "error", [FetchError("HTTP 503"), TruncatedResponseError("hit the limit")]
)
def test_a_failed_fetch_exits_1_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], error: Exception
) -> None:
    code = main(
        ["collect", "--snapshots", str(tmp_path)],
        source_factory=lambda: FakeSource(error=error),
        clock=lambda: NOW,
    )
    assert code == 1
    assert "collect failed" in capsys.readouterr().err
    assert not tmp_path.exists() or not any(tmp_path.iterdir())


def test_the_default_source_is_the_ea_client() -> None:
    assert isinstance(cli._default_source(), EAClient)
