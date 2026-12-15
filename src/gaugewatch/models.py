"""Typed records for the Environment Agency data Gaugewatch works with."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class StationStatus(Enum):
    """A station's status, as the API reports it."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Measure:
    """One thing a station measures, such as river level at 15-minute intervals."""

    measure_id: str
    parameter: str
    period_seconds: int | None
    unit: str | None
    qualifier: str | None = None


@dataclass(frozen=True)
class StageScale:
    """A station's typical range and the extremes on record, in the measure's units."""

    typical_low: float | None
    typical_high: float | None
    min_on_record: float | None
    max_on_record: float | None


@dataclass(frozen=True)
class Station:
    """A monitoring station and its level measures."""

    reference: str
    label: str
    river: str | None
    status: StationStatus
    measures: tuple[Measure, ...]
    stage_scale: StageScale | None
    downstage_scale: StageScale | None = None


@dataclass(frozen=True)
class Reading:
    """One value of one measure at one time."""

    measure_id: str
    time: datetime
    value: float


@dataclass(frozen=True)
class Problem:
    """An item the parser skipped, and why: reported, never silently dropped."""

    item_id: str
    reason: str
