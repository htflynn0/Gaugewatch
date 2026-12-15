"""Rules that judge a gauge's health. First rule: how fresh is its latest reading?

Ages are measured from when the snapshot was taken, not from when the report runs, so
the same snapshot always gives the same result.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from gaugewatch.models import Measure, Reading, StageScale, Station

LATE_AFTER = timedelta(hours=6)
STALE_AFTER = timedelta(hours=48)


class Freshness(Enum):
    """How recent a measure's latest reading is."""

    FRESH = "fresh"
    LATE = "late"
    STALE = "stale"


@dataclass(frozen=True)
class FreshnessJudgement:
    """The freshness of one measure at the time of a snapshot."""

    measure_id: str
    last_reading: datetime
    age: timedelta
    freshness: Freshness


def classify_age(age: timedelta) -> Freshness:
    """Classify the age of a latest reading.

    Late from 6 hours, stale from 48 hours. A reading time-stamped after the snapshot
    (a negative age, from a gauge clock running fast) counts as fresh.
    """
    if age >= STALE_AFTER:
        return Freshness.STALE
    if age >= LATE_AFTER:
        return Freshness.LATE
    return Freshness.FRESH


def judge_freshness(
    readings: tuple[Reading, ...] | list[Reading], taken_at: datetime
) -> list[FreshnessJudgement]:
    """Judge every measure's freshness, oldest reading first.

    If a measure appears more than once, its newest reading is used.

    Args:
        readings: The readings in one snapshot.
        taken_at: When the snapshot was taken.

    Returns:
        One judgement per measure, oldest last reading first.
    """
    newest: dict[str, datetime] = {}
    for r in readings:
        if r.measure_id not in newest or r.time > newest[r.measure_id]:
            newest[r.measure_id] = r.time
    judgements = [
        FreshnessJudgement(
            measure, time, taken_at - time, classify_age(taken_at - time)
        )
        for measure, time in newest.items()
    ]
    return sorted(judgements, key=lambda j: (j.last_reading, j.measure_id))


# A reading is out of range when it lies beyond the range on record by more than this
# share of that range. Small breaches are common (records are incomplete, and low water
# sets new minimums), so only gross ones are flagged.
OUT_OF_RANGE_MARGIN = 0.5


class RangeStatus(Enum):
    """How a reading compares with its gauge's range on record."""

    WITHIN = "within"
    OUT_OF_RANGE = "out of range"
    BAD_RECORD = "bad record"


@dataclass(frozen=True)
class RangeJudgement:
    """One measure's latest reading against its range on record."""

    measure_id: str
    value: float
    record_low: float
    record_high: float
    status: RangeStatus

    @property
    def beyond(self) -> float:
        """How far outside the record the value is, as a share of the range."""
        return _beyond(self.value, self.record_low, self.record_high)


def _beyond(value: float, low: float, high: float) -> float:
    """Return the distance outside ``[low, high]`` as a share of its span."""
    span = high - low
    if span <= 0:
        return 0.0
    return max(low - value, value - high, 0.0) / span


def scale_for(station: Station, measure: Measure) -> StageScale | None:
    """Return the scale that applies to ``measure``, or None if none clearly does.

    "Stage" measures use the station's stage scale and "Downstream Stage" measures its
    downstage scale. Other qualifiers (tidal, groundwater, numbered) aren't judged.
    """
    if measure.qualifier == "Stage":
        return station.stage_scale
    if measure.qualifier == "Downstream Stage":
        return station.downstage_scale
    return None


def judge_range(
    readings: Iterable[Reading],
    stations: Mapping[str, tuple[Station, Measure]],
) -> list[RangeJudgement]:
    """Judge each reading against its gauge's range on record, worst first.

    Readings whose measure has no applicable scale, or whose scale lacks a minimum or
    maximum on record, are not judged. A record whose minimum isn't below its maximum
    is reported as ``BAD_RECORD``, since nothing can be judged against it.

    Args:
        readings: The latest readings, one per measure.
        stations: Each level measure's station and measure, by measure ID.

    Returns:
        One judgement per judged reading: bad records first, then the furthest
        out of range.
    """
    judgements = []
    for reading in readings:
        found = stations.get(reading.measure_id)
        if found is None:
            continue
        scale = scale_for(*found)
        if scale is None or scale.min_on_record is None or scale.max_on_record is None:
            continue
        low, high = scale.min_on_record, scale.max_on_record
        if high <= low:
            status = RangeStatus.BAD_RECORD
        elif _beyond(reading.value, low, high) > OUT_OF_RANGE_MARGIN:
            status = RangeStatus.OUT_OF_RANGE
        else:
            status = RangeStatus.WITHIN
        judgements.append(
            RangeJudgement(reading.measure_id, reading.value, low, high, status)
        )
    order = {
        RangeStatus.BAD_RECORD: 0,
        RangeStatus.OUT_OF_RANGE: 1,
        RangeStatus.WITHIN: 2,
    }
    return sorted(judgements, key=lambda j: (order[j.status], -j.beyond, j.measure_id))
