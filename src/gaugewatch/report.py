"""Render the Gaugewatch report as Markdown."""

from collections import Counter
from datetime import datetime, timedelta

from gaugewatch.rules import (
    LATE_AFTER,
    STALE_AFTER,
    Freshness,
    FreshnessJudgement,
)

MEASURE_PREFIX = "http://environment.data.gov.uk/flood-monitoring/id/measures/"
# Beyond this many stale measures, the report summarises the rest.
LIST_LIMIT = 50
ATTRIBUTION = (
    "This report uses Environment Agency flood and river level data from the "
    "real-time data API (Beta), licensed under the "
    "[Open Government Licence v3.0]"
    "(https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). "
    "Gaugewatch is not endorsed by the Environment Agency."
)


def render_report(judgements: list[FreshnessJudgement], taken_at: datetime) -> str:
    """Render a Markdown report of measure freshness.

    Args:
        judgements: One freshness judgement per measure, from one snapshot.
        taken_at: When that snapshot was taken.

    Returns:
        The report as Markdown, ending with a newline.
    """
    counts = Counter(j.freshness for j in judgements)
    total = len(judgements)
    stale = [j for j in judgements if j.freshness is Freshness.STALE]
    lines = [
        "# Gaugewatch report",
        "",
        f"Snapshot taken {taken_at:%Y-%m-%d %H:%M} UTC: {total:,} measures.",
        "",
        "## Freshness of the latest reading",
        "",
        "| Freshness | Rule | Measures | Share |",
        "| --- | --- | ---: | ---: |",
        _row("Fresh", f"under {_hours(LATE_AFTER)}", counts[Freshness.FRESH], total),
        _row(
            "Late",
            f"{_hours(LATE_AFTER)} to {_hours(STALE_AFTER)}",
            counts[Freshness.LATE],
            total,
        ),
        _row("Stale", f"{_hours(STALE_AFTER)} or more", counts[Freshness.STALE], total),
        "",
        "## Stale measures, longest silent first",
        "",
    ]
    if not stale:
        lines.append("None.")
    else:
        lines += [
            "| Measure | Last reading (UTC) | Silent for |",
            "| --- | --- | ---: |",
        ]
        lines += [
            f"| `{_short(j.measure_id)}` | {j.last_reading:%Y-%m-%d %H:%M} "
            f"| {_duration(j.age)} |"
            for j in stale[:LIST_LIMIT]
        ]
        if len(stale) > LIST_LIMIT:
            lines += ["", f"...and {len(stale) - LIST_LIMIT:,} more."]
    lines += ["", "---", "", ATTRIBUTION]
    return "\n".join(lines) + "\n"


def _row(label: str, rule: str, count: int, total: int) -> str:
    share = f"{count / total:.1%}" if total else "-"
    return f"| {label} | {rule} | {count:,} | {share} |"


def _short(measure_id: str) -> str:
    return measure_id.removeprefix(MEASURE_PREFIX)


def _hours(delta: timedelta) -> str:
    return f"{delta.total_seconds() / 3600:g} h"


def _duration(age: timedelta) -> str:
    days, seconds = divmod(int(age.total_seconds()), 86400)
    hours = seconds // 3600
    return f"{days} d {hours} h" if days else f"{hours} h"
