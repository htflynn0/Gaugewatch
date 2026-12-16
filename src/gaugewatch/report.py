"""Render the Gaugewatch report as Markdown."""

from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timedelta

from gaugewatch.models import Station, StationStatus
from gaugewatch.rules import (
    LATE_AFTER,
    OUT_OF_RANGE_MARGIN,
    STALE_AFTER,
    Freshness,
    FreshnessJudgement,
    RangeJudgement,
    RangeStatus,
)

MEASURE_PREFIX = "http://environment.data.gov.uk/flood-monitoring/id/measures/"
# Beyond this many stale measures, the report summarises the rest.
LIST_LIMIT = 50
# Stations with these statuses aren't expected to report, so they aren't judged.
NOT_JUDGED = frozenset({StationStatus.SUSPENDED, StationStatus.CLOSED})
ATTRIBUTION = (
    "This report uses Environment Agency flood and river level data from the "
    "real-time data API (Beta), licensed under the "
    "[Open Government Licence v3.0]"
    "(https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). "
    "Gaugewatch is not endorsed by the Environment Agency."
)


def render_report(
    judgements: list[FreshnessJudgement],
    taken_at: datetime,
    stations: Mapping[str, Station] | None = None,
    ranges: list[RangeJudgement] | None = None,
) -> str:
    """Render a Markdown report of measure freshness.

    Args:
        judgements: One freshness judgement per measure, from one snapshot.
        taken_at: When that snapshot was taken.
        stations: Level stations by measure ID. When given, only their measures are
            judged, suspended and closed stations are left out, and stale gauges
            are named by station. When None, every measure is judged by its ID.
        ranges: Range judgements for the same snapshot. When given (with
            ``stations``), the report adds the out-of-range and bad-record sections.

    Returns:
        The report as Markdown, ending with a newline.
    """
    judged, note = _select(judgements, stations)
    counts = Counter(j.freshness for j in judged)
    total = len(judged)
    stale = [j for j in judged if j.freshness is Freshness.STALE]
    late, stale_after = _hours(LATE_AFTER), _hours(STALE_AFTER)
    lines = [
        "# Gaugewatch report",
        "",
        f"Snapshot taken {taken_at:%Y-%m-%d %H:%M} UTC: {total:,} measures judged.",
        note,
        "",
        "## Freshness of the latest reading",
        "",
        "| Freshness | Rule | Measures | Share |",
        "| --- | --- | ---: | ---: |",
        _row("Fresh", f"under {late}", counts[Freshness.FRESH], total),
        _row("Late", f"{late} to {stale_after}", counts[Freshness.LATE], total),
        _row("Stale", f"{stale_after} or more", counts[Freshness.STALE], total),
        "",
        "## Stale measures, longest silent first",
        "",
    ]
    if not stale:
        lines.append("None.")
    else:
        lines += [
            "| Gauge | Measure | Last reading (UTC) | Silent for |",
            "| --- | --- | --- | ---: |",
        ]
        lines += [
            f"| {_gauge(stations, j.measure_id)} | `{_short(j.measure_id)}` "
            f"| {j.last_reading:%Y-%m-%d %H:%M} | {_duration(j.age)} |"
            for j in stale[:LIST_LIMIT]
        ]
        if len(stale) > LIST_LIMIT:
            lines += ["", f"...and {len(stale) - LIST_LIMIT:,} more."]
    if ranges is not None and stations is not None:
        lines += _range_sections(ranges, stations)
    lines += ["", "---", "", ATTRIBUTION]
    return "\n".join(lines) + "\n"


def _select(
    judgements: list[FreshnessJudgement], stations: Mapping[str, Station] | None
) -> tuple[list[FreshnessJudgement], str]:
    if stations is None:
        return judgements, (
            "No station list yet, so every measure is judged, including rainfall, "
            "flow and groundwater."
        )
    level = [j for j in judgements if j.measure_id in stations]
    judged = [j for j in level if stations[j.measure_id].status not in NOT_JUDGED]
    return judged, (
        "River-level gauges only; groundwater boreholes are not judged yet. "
        f"{len(level) - len(judged):,} more at suspended or "
        "closed stations are not judged."
    )


def _range_sections(
    ranges: list[RangeJudgement], stations: Mapping[str, Station]
) -> list[str]:
    working = [
        j
        for j in ranges
        if j.measure_id in stations and stations[j.measure_id].status not in NOT_JUDGED
    ]
    judged = [j for j in working if j.status is not RangeStatus.BAD_RECORD]
    out = [j for j in judged if j.status is RangeStatus.OUT_OF_RANGE]
    bad = [j for j in working if j.status is RangeStatus.BAD_RECORD]
    lines = [
        "",
        "## Readings far outside their range on record",
        "",
        (
            f"Beyond the EA's range on record by more than {OUT_OF_RANGE_MARGIN:.0%} "
            f"of that range: {len(out):,} of {len(judged):,} gauges with a usable "
            "record."
        ),
        "",
    ]
    if not out:
        lines.append("None.")
    else:
        lines += [
            "| Gauge | Measure | Reading | Range on record | Beyond by |",
            "| --- | --- | ---: | --- | ---: |",
        ]
        lines += [
            f"| {_gauge(stations, j.measure_id)} | `{_short(j.measure_id)}` "
            f"| {j.value:g} | {j.record_low:g} to {j.record_high:g} | {j.beyond:,.0%} |"
            for j in out[:LIST_LIMIT]
        ]
        if len(out) > LIST_LIMIT:
            lines += ["", f"...and {len(out) - LIST_LIMIT:,} more."]
    lines += ["", "## EA records that look wrong", ""]
    if not bad:
        lines.append("None.")
    else:
        lines += [
            (
                "The minimum on record isn't below the maximum, so these gauges "
                "can't be judged for range."
            ),
            "",
            "| Gauge | Measure | Minimum on record | Maximum on record |",
            "| --- | --- | ---: | ---: |",
        ]
        lines += [
            f"| {_gauge(stations, j.measure_id)} | `{_short(j.measure_id)}` "
            f"| {j.record_low:g} | {j.record_high:g} |"
            for j in bad[:LIST_LIMIT]
        ]
        if len(bad) > LIST_LIMIT:
            lines += ["", f"...and {len(bad) - LIST_LIMIT:,} more."]
    return lines


def _row(label: str, rule: str, count: int, total: int) -> str:
    share = f"{count / total:.1%}" if total else "-"
    return f"| {label} | {rule} | {count:,} | {share} |"


def _gauge(stations: Mapping[str, Station] | None, measure_id: str) -> str:
    station = stations.get(measure_id) if stations else None
    if station is None:
        return "-"
    name = _cell(station.label)
    return f"{name} ({_cell(station.river)})" if station.river else name


def _cell(text: str) -> str:
    """Make API text safe inside a Markdown table cell."""
    return " ".join(text.replace("|", "/").split())


def _short(measure_id: str) -> str:
    return measure_id.removeprefix(MEASURE_PREFIX)


def _hours(delta: timedelta) -> str:
    return f"{delta.total_seconds() / 3600:g} h"


def _duration(age: timedelta) -> str:
    days, seconds = divmod(int(age.total_seconds()), 86400)
    hours = seconds // 3600
    return f"{days} d {hours} h" if days else f"{hours} h"
