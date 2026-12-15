"""Rules that judge a gauge's health. First rule: how fresh is its latest reading?

Ages are measured from when the snapshot was taken, not from when the report runs, so
the same snapshot always gives the same result.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from gaugewatch.models import Reading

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
