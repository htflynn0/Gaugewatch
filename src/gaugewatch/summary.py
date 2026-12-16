"""The daily per-gauge summary: every judged measure's state for each rule.

Once a day the Collect workflow writes one gzipped CSV, ``summaries/YYYY-MM-DD.csv.gz``,
to the ``data`` branch, where it is kept forever. Each row is one (measure, rule)
pair: its state, its latest value and when that reading was taken, plus the time of
the snapshot it was judged from. Change tracking (new, ongoing and resolved problems)
compares one day's summary with the next.

Identical input gives a byte-identical file: rows are sorted and the gzip header has
no timestamp. The reader reports bad rows rather than failing, like the snapshots.
"""

import csv
import gzip
import io
import os
import zlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path

from gaugewatch.models import Problem, Reading
from gaugewatch.rules import Freshness, FreshnessJudgement, RangeJudgement, RangeStatus

HEADER = ("measure", "rule", "state", "value", "last_reading", "run_at")


class Rule(Enum):
    """The rules a summary records, by the name used in the file."""

    FRESHNESS = "freshness"
    RANGE = "range"


# The state written for each rule's outcome. Spelled out here, not taken from the
# rules' enums, so renaming an enum value can't silently change the stored history.
FRESHNESS_STATES = {
    Freshness.FRESH: "fresh",
    Freshness.LATE: "late",
    Freshness.STALE: "stale",
}
RANGE_STATES = {
    RangeStatus.WITHIN: "within",
    RangeStatus.OUT_OF_RANGE: "out-of-range",
    RangeStatus.BAD_RECORD: "bad-record",
}
STATES = {
    Rule.FRESHNESS: frozenset(FRESHNESS_STATES.values()),
    Rule.RANGE: frozenset(RANGE_STATES.values()),
}


@dataclass(frozen=True)
class SummaryRow:
    """One measure's state for one rule, on one day.

    Attributes:
        measure_id: The EA measure ID.
        rule: The rule judged.
        state: The outcome, one of :data:`STATES` for the rule.
        value: The latest reading's value.
        last_reading: When the latest reading was taken (UTC).
        run_at: When the snapshot judged was collected (UTC).
    """

    measure_id: str
    rule: Rule
    state: str
    value: float
    last_reading: datetime
    run_at: datetime


def summarise(
    readings: Iterable[Reading],
    run_at: datetime,
    freshness: Iterable[FreshnessJudgement],
    ranges: Iterable[RangeJudgement],
) -> list[SummaryRow]:
    """Turn one snapshot's judgements into summary rows, sorted by measure and rule.

    Args:
        readings: The snapshot's readings, for each measure's latest value.
        run_at: When the snapshot was collected. Must be timezone-aware.
        freshness: The freshness judgements of the snapshot.
        ranges: The range judgements of the snapshot.

    Returns:
        One row per (measure, rule) judged. A judgement for a measure with no
        reading in ``readings`` is left out.

    Raises:
        ValueError: If ``run_at`` has no time zone.
    """
    if run_at.tzinfo is None:
        msg = "run_at must be timezone-aware"
        raise ValueError(msg)
    latest = _latest(readings)
    run_at = run_at.astimezone(UTC)
    rows = []
    for judged in freshness:
        reading = latest.get(judged.measure_id)
        if reading is not None:
            state = FRESHNESS_STATES[judged.freshness]
            rows.append(_row(reading, Rule.FRESHNESS, state, run_at))
    for ranged in ranges:
        reading = latest.get(ranged.measure_id)
        if reading is not None:
            rows.append(_row(reading, Rule.RANGE, RANGE_STATES[ranged.status], run_at))
    return sorted(rows, key=lambda r: (r.measure_id, r.rule.value))


def write_summary(path: Path, rows: Iterable[SummaryRow]) -> Path:
    """Write a summary file, replacing any file at ``path``.

    The file is written under a temporary name and then renamed, so a run that dies
    part-way never leaves a half-written summary.

    Returns:
        The path written.
    """
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(HEADER)
    for row in sorted(rows, key=lambda r: (r.measure_id, r.rule.value)):
        writer.writerow(
            (
                row.measure_id,
                row.rule.value,
                row.state,
                repr(row.value),
                row.last_reading.astimezone(UTC).isoformat(),
                row.run_at.astimezone(UTC).isoformat(),
            )
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    # mtime=0 keeps the file byte-identical for identical rows.
    temporary.write_bytes(gzip.compress(text.getvalue().encode(), mtime=0))
    os.replace(temporary, path)
    return path


def read_summary(path: Path) -> tuple[list[SummaryRow], list[Problem]]:
    """Load a summary file back.

    Args:
        path: The summary file.

    Returns:
        The rows that could be read, in file order, and a problem for each row
        skipped. A file that can't be read at all gives no rows and one problem.
    """
    problems: list[Problem] = []
    try:
        text = gzip.decompress(path.read_bytes()).decode()
    except (OSError, EOFError, zlib.error, gzip.BadGzipFile, UnicodeDecodeError) as err:
        return [], [Problem(path.name, f"unreadable summary: {err}")]
    lines = csv.reader(io.StringIO(text))
    if next(lines, None) != list(HEADER):
        return [], [Problem(path.name, "unexpected header")]
    rows = []
    for number, fields in enumerate(lines, start=2):
        try:
            rows.append(_parse(fields))
        except ValueError as err:
            problems.append(Problem(f"{path.name}:{number}", f"bad row: {err}"))
    return rows, problems


def _parse(fields: list[str]) -> SummaryRow:
    if len(fields) != len(HEADER):
        msg = f"expected {len(HEADER)} fields, found {len(fields)}"
        raise ValueError(msg)
    measure, rule_name, state, value, last_reading, run_at = fields
    if not measure:
        msg = "no measure"
        raise ValueError(msg)
    rule = Rule(rule_name)
    if state not in STATES[rule]:
        msg = f"unknown {rule.value} state {state!r}"
        raise ValueError(msg)
    return SummaryRow(
        measure,
        rule,
        state,
        float(value),
        _utc(last_reading),
        _utc(run_at),
    )


def _utc(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        msg = f"time without a time zone: {text!r}"
        raise ValueError(msg)
    return moment.astimezone(UTC)


def _latest(readings: Iterable[Reading]) -> Mapping[str, Reading]:
    latest: dict[str, Reading] = {}
    for reading in readings:
        held = latest.get(reading.measure_id)
        if held is None or reading.time > held.time:
            latest[reading.measure_id] = reading
    return latest


def _row(reading: Reading, rule: Rule, state: str, run_at: datetime) -> SummaryRow:
    return SummaryRow(
        reading.measure_id,
        rule,
        state,
        reading.value,
        reading.time.astimezone(UTC),
        run_at,
    )
