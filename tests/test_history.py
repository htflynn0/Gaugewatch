"""Tests for change tracking across daily summaries."""

import gzip
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from gaugewatch.history import (
    Change,
    ProblemHistory,
    load_summaries,
    track,
)
from gaugewatch.summary import HEADER, Rule, SummaryRow, write_summary

D1 = date(2026, 12, 10)
NOON = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
F, R = Rule.FRESHNESS, Rule.RANGE


def day(n: int) -> date:
    """Day ``n`` of the test calendar, from 1."""
    return D1 + timedelta(days=n - 1)


def row(measure: str, state: str, rule: Rule = F) -> SummaryRow:
    return SummaryRow(measure, rule, state, 0.5, NOON, NOON)


def days(*summaries: tuple[int, list[SummaryRow]]) -> dict[date, list[SummaryRow]]:
    return {day(n): rows for n, rows in summaries}


def one(found: list[ProblemHistory], measure: str) -> ProblemHistory:
    (match,) = [h for h in found if h.measure_id == measure]
    return match


# New, ongoing and resolved


def test_new_ongoing_and_resolved() -> None:
    found = track(
        days(
            (1, [row("a", "fresh"), row("b", "late"), row("c", "stale")]),
            (2, [row("a", "late"), row("b", "stale"), row("c", "fresh")]),
        ),
        day(2),
    )
    assert [(h.measure_id, h.change, h.state) for h in found] == [
        ("a", Change.NEW, "late"),
        ("b", Change.ONGOING, "stale"),
        ("c", Change.RESOLVED, "stale"),
    ]
    a, b, c = found
    assert (a.since, a.days_unhealthy, a.uncertain) == (day(2), 1, False)
    # b was flagged on the first summary there is, so it may have started earlier.
    assert (b.since, b.days_unhealthy, b.uncertain) == (day(1), 2, True)
    assert (c.since, c.days_unhealthy, c.uncertain) == (day(1), 1, True)


def test_days_unhealthy_counts_the_unbroken_run() -> None:
    found = track(
        days(
            (1, [row("a", "late")]),
            (2, [row("a", "fresh")]),
            (3, [row("a", "late")]),
            (4, [row("a", "stale")]),
            (5, [row("a", "stale")]),
        ),
        day(5),
    )
    (a,) = found
    assert (a.change, a.since, a.days_unhealthy, a.uncertain) == (
        Change.ONGOING,
        day(3),
        3,
        False,
    )


def test_a_resolved_problem_counts_up_to_its_last_flagged_day() -> None:
    found = track(
        days(
            (1, [row("a", "fresh")]),
            (2, [row("a", "out-of-range", R)]),
            (3, [row("a", "out-of-range", R)]),
            (4, [row("a", "within", R)]),
        ),
        day(4),
    )
    (a,) = found
    assert (a.change, a.rule, a.state) == (Change.RESOLVED, R, "out-of-range")
    assert (a.since, a.days_unhealthy, a.uncertain) == (day(2), 2, False)


def test_each_rule_is_a_separate_problem() -> None:
    found = track(
        days(
            (1, [row("a", "fresh"), row("a", "out-of-range", R)]),
            (2, [row("a", "stale"), row("a", "out-of-range", R)]),
        ),
        day(2),
    )
    assert [(h.rule, h.change) for h in found] == [
        (F, Change.NEW),
        (R, Change.ONGOING),
    ]


def test_a_bad_record_is_not_a_problem() -> None:
    found = track(
        days((1, [row("a", "bad-record", R)]), (2, [row("a", "bad-record", R)])),
        day(2),
    )
    assert found == []


def test_a_change_of_flagged_state_is_the_same_problem() -> None:
    found = track(
        days(
            (1, [row("a", "fresh")]), (2, [row("a", "late")]), (3, [row("a", "stale")])
        ),
        day(3),
    )
    (a,) = found
    assert (a.change, a.state, a.days_unhealthy) == (Change.ONGOING, "stale", 2)


def test_a_measure_no_longer_judged_is_not_resolved() -> None:
    found = track(days((1, [row("a", "stale")]), (2, [row("b", "fresh")])), day(2))
    assert found == []


# Missing days


def test_a_missing_day_continues_the_run_but_is_uncertain() -> None:
    found = track(
        days(
            (1, [row("a", "fresh")]),
            (2, [row("a", "late")]),
            (4, [row("a", "late")]),
        ),
        day(4),
    )
    (a,) = found
    assert (a.change, a.since, a.days_unhealthy, a.uncertain) == (
        Change.ONGOING,
        day(2),
        3,
        True,
    )


def test_new_after_a_missing_day_may_have_started_earlier() -> None:
    found = track(
        days((1, [row("a", "fresh")]), (3, [row("a", "stale")])),
        day(3),
    )
    (a,) = found
    assert (a.change, a.since, a.days_unhealthy, a.uncertain) == (
        Change.NEW,
        day(3),
        1,
        True,
    )


def test_resolved_across_a_missing_day_is_uncertain() -> None:
    found = track(
        days(
            (1, [row("a", "fresh")]),
            (2, [row("a", "stale")]),
            (4, [row("a", "fresh")]),
        ),
        day(4),
    )
    (a,) = found
    assert (a.change, a.since, a.days_unhealthy, a.uncertain) == (
        Change.RESOLVED,
        day(2),
        1,
        True,
    )


def test_the_first_summary_is_new_and_uncertain() -> None:
    (a,) = track(days((1, [row("a", "late")])), day(1))
    assert (a.change, a.since, a.days_unhealthy, a.uncertain) == (
        Change.NEW,
        day(1),
        1,
        True,
    )


def test_later_summaries_are_ignored() -> None:
    found = track(
        days(
            (1, [row("a", "fresh")]), (2, [row("a", "late")]), (3, [row("a", "fresh")])
        ),
        day(2),
    )
    assert [(h.change, h.uncertain) for h in found] == [(Change.NEW, False)]


def test_today_must_have_a_summary() -> None:
    with pytest.raises(ValueError, match="no summary for 2026-12-11"):
        track(days((1, [])), day(2))


# Loading from a folder


def test_load_summaries_reads_each_day_and_skips_bad_files(tmp_path: Path) -> None:
    write_summary(tmp_path / "2026-12-10.csv.gz", [row("a", "late")])
    write_summary(tmp_path / "2026-12-11.csv.gz", [])
    (tmp_path / "2026-12-12.csv.gz").write_bytes(b"not gzip")
    (tmp_path / "notes.csv.gz").write_bytes(b"ignored: not a date")
    (tmp_path / "README.md").write_text("ignored: not a summary")
    loaded, problems = load_summaries(tmp_path)
    assert loaded == {day(1): [row("a", "late")], day(2): []}
    assert [p.item_id for p in problems] == ["2026-12-12.csv.gz"]


def test_load_summaries_keeps_a_day_with_some_bad_rows(tmp_path: Path) -> None:
    t = "2026-12-10T12:00:00+00:00"
    text = (
        ",".join(HEADER)
        + f"\na,freshness,late,0.5,{t},{t}\nb,freshness,odd,1,{t},{t}\n"
    )
    (tmp_path / "2026-12-10.csv.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    loaded, problems = load_summaries(tmp_path)
    assert loaded == {day(1): [row("a", "late")]}
    assert [p.item_id for p in problems] == ["2026-12-10.csv.gz:3"]


def test_a_missing_folder_has_no_summaries(tmp_path: Path) -> None:
    assert load_summaries(tmp_path / "nowhere") == ({}, [])


def test_loaded_summaries_track_end_to_end(tmp_path: Path) -> None:
    write_summary(tmp_path / "2026-12-10.csv.gz", [row("a", "fresh")])
    write_summary(tmp_path / "2026-12-11.csv.gz", [row("a", "stale")])
    loaded, _ = load_summaries(tmp_path)
    (a,) = track(loaded, day(2))
    assert (a.measure_id, a.change, a.uncertain) == ("a", Change.NEW, False)
