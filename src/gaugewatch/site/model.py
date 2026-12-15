"""One health record per level gauge, built once for every page of the site.

Pages read :class:`SiteModel` and never call the rules in :mod:`gaugewatch.rules`
themselves, so every page agrees on which gauges are judged and how.

The model is pure: it works only from a :class:`~gaugewatch.site.build.SiteInput`,
with no file or network access.
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from gaugewatch.models import Measure, Reading, Station
from gaugewatch.report import NOT_JUDGED
from gaugewatch.rules import (
    Freshness,
    FreshnessJudgement,
    RangeJudgement,
    RangeStatus,
    judge_freshness,
    judge_range,
)
from gaugewatch.site.build import SiteInput

# Below this span of snapshots, pages say the history is still short.
MIN_HISTORY_HOURS = 24
LEVEL = "level"


class Health(Enum):
    """A gauge's overall health. The value is the CSS class suffix used site-wide."""

    HEALTHY = "healthy"
    LATE = "late"
    STALE = "stale"
    OUT_OF_RANGE = "out-of-range"
    UNKNOWN = "unknown"

    @property
    def css_class(self) -> str:
        """The CSS class for this health, such as ``gw-stale``."""
        return "gw-" + self.value


# Worst first: the order of the gauge list, and of the precedence in overall_health.
# UNKNOWN (no reading at all) isn't a judged fault, so it sorts just above HEALTHY.
SEVERITY = (
    Health.OUT_OF_RANGE,
    Health.STALE,
    Health.LATE,
    Health.UNKNOWN,
    Health.HEALTHY,
)
_RANK = {health: rank for rank, health in enumerate(SEVERITY)}


def overall_health(
    freshness: Freshness | None, range_status: RangeStatus | None
) -> Health:
    """Combine a gauge's rule results into one overall health.

    Precedence: no reading at all is UNKNOWN. Otherwise OUT_OF_RANGE wins, as the
    more specific, evidence-based fault, then STALE, then LATE, then HEALTHY. A
    ``BAD_RECORD`` range means the range couldn't be judged, so it doesn't change
    the health (it's counted separately).

    Args:
        freshness: The latest reading's freshness, or None if there's no reading.
        range_status: The range result, or None if the range wasn't judged.

    Returns:
        The overall health.
    """
    if freshness is None:
        return Health.UNKNOWN
    if range_status is RangeStatus.OUT_OF_RANGE:
        return Health.OUT_OF_RANGE
    if freshness is Freshness.STALE:
        return Health.STALE
    if freshness is Freshness.LATE:
        return Health.LATE
    return Health.HEALTHY


@dataclass(frozen=True)
class GaugeHealth:
    """One level gauge: its rule results, its series over the window, its health.

    Attributes:
        station: The station the measure belongs to.
        measure: The level measure.
        freshness: The latest reading's freshness, or None if there's no reading.
        range: The latest reading against the range on record, or None if not
            judged (no reading, no applicable scale, or no record).
        series: ``(time, value)`` points from every snapshot in the window, one per
            reading time, oldest first. A silent gauge's repeated reading is one point.
        health: The overall health, from :func:`overall_health`.
    """

    station: Station
    measure: Measure
    freshness: FreshnessJudgement | None
    range: RangeJudgement | None
    series: tuple[tuple[datetime, float], ...]
    health: Health

    @property
    def measure_id(self) -> str:
        """The measure's ID."""
        return self.measure.measure_id


@dataclass(frozen=True)
class SiteModel:
    """Every judged level gauge, and the headline counts for the overview.

    Attributes:
        gauges: Worst health first (see :data:`SEVERITY`), then by station label.
        taken_at: When the newest snapshot was taken, or None if there's none.
        has_stations: Whether a station list was available. Without one, no gauge
            can be named or judged, so ``gauges`` is empty.
        history_hours: Hours from the oldest to the newest snapshot in the window.
        counts: Gauges by health, with every health present.
        not_judged: Level measures at suspended or closed stations, left out.
        bad_records: Judged gauges whose range on record looks wrong (minimum not
            below maximum), so their range couldn't be judged.
    """

    gauges: tuple[GaugeHealth, ...]
    taken_at: datetime | None
    has_stations: bool
    history_hours: float
    counts: Mapping[Health, int]
    not_judged: int
    bad_records: int

    @property
    def judged(self) -> int:
        """Gauges with a reading, so judged by the rules."""
        return len(self.gauges) - self.counts[Health.UNKNOWN]

    @property
    def healthy(self) -> int:
        """Gauges judged healthy."""
        return self.counts[Health.HEALTHY]

    @property
    def late(self) -> int:
        """Gauges whose latest reading is late."""
        return self.counts[Health.LATE]

    @property
    def stale(self) -> int:
        """Gauges flagged as silent (stale)."""
        return self.counts[Health.STALE]

    @property
    def out_of_range(self) -> int:
        """Gauges whose latest reading is far outside their record."""
        return self.counts[Health.OUT_OF_RANGE]

    @property
    def unknown(self) -> int:
        """Gauges with no reading in the newest snapshot."""
        return self.counts[Health.UNKNOWN]

    @property
    def flagged(self) -> tuple[GaugeHealth, ...]:
        """Late, stale and out-of-range gauges, worst first."""
        return tuple(g for g in self.gauges if g.health in _FLAGGED)

    @property
    def short_history(self) -> bool:
        """Whether the window spans less than :data:`MIN_HISTORY_HOURS`."""
        return self.history_hours < MIN_HISTORY_HOURS


_FLAGGED = frozenset({Health.LATE, Health.STALE, Health.OUT_OF_RANGE})


def build_model(site: SiteInput) -> SiteModel:
    """Judge every level gauge once, for all pages.

    Only level measures at stations that aren't suspended or closed are included,
    as in the Markdown report. With no snapshot, or no station list, the model has
    no gauges.

    Args:
        site: The snapshot window (oldest first) and the station list.

    Returns:
        The site model.
    """
    latest = site.latest
    if latest is None:
        return _empty(taken_at=None, has_stations=site.stations is not None, hours=0.0)
    hours = (latest.taken_at - site.snapshots[0].taken_at).total_seconds() / 3600
    if site.stations is None:
        return _empty(taken_at=latest.taken_at, has_stations=False, hours=hours)

    pairs: dict[str, tuple[Station, Measure]] = {}
    not_judged: set[str] = set()
    for station in site.stations:
        for measure in station.measures:
            if measure.parameter != LEVEL:
                continue
            if station.status in NOT_JUDGED:
                not_judged.add(measure.measure_id)
            else:
                pairs[measure.measure_id] = (station, measure)
    not_judged -= pairs.keys()

    newest = _newest(latest.readings, pairs)
    freshness = {j.measure_id: j for j in judge_freshness(newest, latest.taken_at)}
    ranges = {j.measure_id: j for j in judge_range(newest, pairs)}
    series = _series(site, pairs)

    gauges = []
    for measure_id, (station, measure) in pairs.items():
        fresh = freshness.get(measure_id)
        judged_range = ranges.get(measure_id)
        health = overall_health(
            fresh.freshness if fresh else None,
            judged_range.status if judged_range else None,
        )
        points = series.get(measure_id, {})
        gauges.append(
            GaugeHealth(
                station=station,
                measure=measure,
                freshness=fresh,
                range=judged_range,
                series=tuple(sorted(points.items())),
                health=health,
            )
        )
    gauges.sort(
        key=lambda g: (_RANK[g.health], g.station.label.casefold(), g.measure_id)
    )
    return SiteModel(
        gauges=tuple(gauges),
        taken_at=latest.taken_at,
        has_stations=True,
        history_hours=hours,
        counts=_counts(g.health for g in gauges),
        not_judged=len(not_judged),
        bad_records=sum(
            1 for j in ranges.values() if j.status is RangeStatus.BAD_RECORD
        ),
    )


def _empty(*, taken_at: datetime | None, has_stations: bool, hours: float) -> SiteModel:
    return SiteModel(
        gauges=(),
        taken_at=taken_at,
        has_stations=has_stations,
        history_hours=hours,
        counts=_counts(()),
        not_judged=0,
        bad_records=0,
    )


def _counts(healths: Iterable[Health]) -> dict[Health, int]:
    found = Counter(healths)
    return {health: found[health] for health in Health}


def _newest(
    readings: tuple[Reading, ...], wanted: Mapping[str, object]
) -> list[Reading]:
    """Keep the newest reading of each wanted measure."""
    newest: dict[str, Reading] = {}
    for r in readings:
        if r.measure_id in wanted:
            kept = newest.get(r.measure_id)
            if kept is None or r.time > kept.time:
                newest[r.measure_id] = r
    return list(newest.values())


def _series(
    site: SiteInput, wanted: Mapping[str, object]
) -> dict[str, dict[datetime, float]]:
    """Collect each wanted measure's readings across the window, one per time.

    One pass over every reading. A later snapshot's value for the same reading time
    replaces an earlier one, in case the EA revised it.
    """
    series: dict[str, dict[datetime, float]] = {}
    for snapshot in site.snapshots:
        for r in snapshot.readings:
            if r.measure_id in wanted:
                series.setdefault(r.measure_id, {})[r.time] = r.value
    return series
