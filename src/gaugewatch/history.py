"""New, ongoing and resolved problems, from consecutive daily summaries.

A *problem* is a (measure, rule) pair whose state is flagged (:data:`FLAGGED`) in a
daily summary (:mod:`gaugewatch.summary`). Comparing today's summary with the nearest
earlier one that exists:

- *new*: flagged today, not on the earlier day;
- *ongoing*: flagged on both;
- *resolved*: flagged on the earlier day, judged and not flagged today.

*Days unhealthy* counts calendar days from the start of the problem's unbroken run of
flagged days up to today (or, if resolved, up to its last flagged day). A day with no
summary, such as a failed run, doesn't break the run: it is counted, and the result is
marked uncertain. So is a run that reaches back to the first summary there is, since
the problem may have started earlier.

A problem whose measure is missing from today's summary altogether (no longer judged,
for example) is neither ongoing nor resolved, and is left out.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from pathlib import Path

from gaugewatch.models import Problem
from gaugewatch.summary import Rule, SummaryRow, read_summary

# The states that count as a problem. A bad record is a fault in the EA's metadata,
# not in the gauge, so it isn't one.
FLAGGED = frozenset({"late", "stale", "out-of-range"})
SUFFIX = ".csv.gz"
ONE_DAY = timedelta(days=1)


class Change(Enum):
    """How a problem changed since the previous summary."""

    NEW = "new"
    ONGOING = "ongoing"
    RESOLVED = "resolved"


@dataclass(frozen=True)
class ProblemHistory:
    """One problem's change and how long it has lasted.

    Attributes:
        measure_id: The EA measure ID.
        rule: The rule that flagged it.
        state: The flagged state: today's, or the last one seen if resolved.
        change: New, ongoing or resolved.
        since: The first day of its run of flagged days.
        days_unhealthy: Calendar days from ``since`` to today, or to its last
            flagged day if resolved.
        uncertain: True if a missing day, or the start of the summaries, means
            the run may be longer (or, for a new problem, may have started earlier).
    """

    measure_id: str
    rule: Rule
    state: str
    change: Change
    since: date
    days_unhealthy: int
    uncertain: bool


Key = tuple[str, Rule]


def load_summaries(
    directory: Path,
) -> tuple[dict[date, list[SummaryRow]], list[Problem]]:
    """Load every daily summary in a folder, such as a clone of ``data/summaries``.

    Files are named ``YYYY-MM-DD.csv.gz``; other files are ignored. A file that
    can't be read is reported and left out, so its day counts as missing.

    Args:
        directory: The summaries folder. A missing folder has no summaries.

    Returns:
        Each day's rows, and a problem for each file or row skipped.
    """
    days: dict[date, list[SummaryRow]] = {}
    problems: list[Problem] = []
    if not directory.is_dir():
        return days, problems
    for path in sorted(directory.glob("*" + SUFFIX)):
        try:
            day = date.fromisoformat(path.name.removesuffix(SUFFIX))
        except ValueError:
            continue
        rows, skipped = read_summary(path)
        problems.extend(skipped)
        if any(p.item_id == path.name for p in skipped):
            continue  # unreadable as a whole: treat the day as missing
        days[day] = rows
    return days, problems


def track(
    summaries: Mapping[date, Iterable[SummaryRow]], today: date
) -> list[ProblemHistory]:
    """Classify each problem in today's and the previous summary.

    Args:
        summaries: Each day's summary rows. Today's must be present.
        today: The day to report on.

    Returns:
        The new and ongoing problems flagged today, and those resolved since the
        previous summary, sorted by measure and rule.

    Raises:
        ValueError: If there's no summary for ``today``.
    """
    if today not in summaries:
        msg = f"no summary for {today.isoformat()}"
        raise ValueError(msg)
    flagged = {day: _flagged(rows) for day, rows in summaries.items() if day <= today}
    judged_today = {(r.measure_id, r.rule) for r in summaries[today]}
    first = min(flagged)
    earlier = [day for day in flagged if day < today]
    previous = max(earlier) if earlier else None
    before = flagged[previous] if previous is not None else {}
    gap = previous is None or previous != today - ONE_DAY

    found = []
    for key, state in flagged[today].items():
        since, unsure = _run(key, today, flagged, first)
        change = Change.ONGOING if key in before else Change.NEW
        found.append(_history(key, state, change, since, today, unsure or gap))
    if previous is not None:
        for key, state in before.items():
            if key in flagged[today] or key not in judged_today:
                continue
            since, unsure = _run(key, previous, flagged, first)
            found.append(
                _history(key, state, Change.RESOLVED, since, previous, unsure or gap)
            )
    return sorted(found, key=lambda h: (h.measure_id, h.rule.value))


def _flagged(rows: Iterable[SummaryRow]) -> dict[Key, str]:
    return {(r.measure_id, r.rule): r.state for r in rows if r.state in FLAGGED}


def _run(
    key: Key, end: date, flagged: Mapping[date, Mapping[Key, str]], first: date
) -> tuple[date, bool]:
    """Return the first day of ``key``'s run of flagged days ending on ``end``.

    Missing days are stepped over and make the result uncertain; so does reaching
    the first summary.
    """
    since, uncertain, day = end, False, end - ONE_DAY
    while True:
        if day < first:
            return since, True
        if day not in flagged:
            uncertain, day = True, day - ONE_DAY
            continue
        if key not in flagged[day]:
            return since, uncertain
        since, day = day, day - ONE_DAY


def _history(
    key: Key, state: str, change: Change, since: date, end: date, uncertain: bool
) -> ProblemHistory:
    measure_id, rule = key
    return ProblemHistory(
        measure_id=measure_id,
        rule=rule,
        state=state,
        change=change,
        since=since,
        days_unhealthy=(end - since).days + 1,
        uncertain=uncertain,
    )
