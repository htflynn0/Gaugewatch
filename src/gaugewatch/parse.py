"""Parse Environment Agency API responses into typed records.

Each parser returns the records it could build and a list of problems for the items it
had to skip, so one malformed item never sinks a batch of thousands. A response whose
overall shape is wrong raises :class:`ResponseShapeError` instead.

A station with an implausible grid coordinate is still returned, without that
coordinate, and the bad value is reported as a problem too.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from gaugewatch.models import (
    Measure,
    Problem,
    Reading,
    StageScale,
    Station,
    StationStatus,
)

# When a station reports several statuses, the most restrictive one wins.
_STATUS_ORDER = (
    StationStatus.CLOSED,
    StationStatus.SUSPENDED,
    StationStatus.ACTIVE,
)
_STATUS_SUFFIXES = {
    "statusActive": StationStatus.ACTIVE,
    "statusSuspended": StationStatus.SUSPENDED,
    "statusClosed": StationStatus.CLOSED,
}
# Plausible British National Grid ranges, in metres, inclusive.
_GRID_LIMITS = {"easting": 700_000.0, "northing": 1_300_000.0}
# Groundwater boreholes are filed as level measures, but they upload once or twice a
# day, so the river rules would wrongly call most of them late. They're left out until
# they have rules of their own (docs/research/2026-12-16-groundwater-measures.md).
NOT_RIVER_LEVEL = frozenset({"Groundwater"})


class ResponseShapeError(ValueError):
    """The response isn't shaped like an API list response at all."""


class ItemError(ValueError):
    """One item in a response can't be parsed."""


def parse_stations(
    payload: Mapping[str, Any],
) -> tuple[list[Station], list[Problem]]:
    """Parse a ``/id/stations`` response.

    Args:
        payload: The decoded JSON response.

    Returns:
        The stations that parsed, with their river-level measures only (not
        groundwater), and a problem for each item that didn't. A station
        whose ``easting`` or ``northing`` is invalid is kept with that coordinate set
        to None, and also gets a problem saying so.

    Raises:
        ResponseShapeError: If the response has no ``items`` list.
    """
    stations: list[Station] = []
    problems: list[Problem] = []
    for item in _items(payload):
        try:
            station, notes = _station(item)
        except ItemError as err:
            problems.append(Problem(_item_id(item), str(err)))
            continue
        stations.append(station)
        problems.extend(Problem(_item_id(item), note) for note in notes)
    return stations, problems


def parse_readings(
    payload: Mapping[str, Any],
) -> tuple[list[Reading], list[Problem]]:
    """Parse a ``/data/readings`` or ``/id/stations/{id}/readings`` response.

    Args:
        payload: The decoded JSON response.

    Returns:
        The readings that parsed, and a problem for each item that didn't.

    Raises:
        ResponseShapeError: If the response has no ``items`` list.
    """
    readings: list[Reading] = []
    problems: list[Problem] = []
    for item in _items(payload):
        try:
            readings.append(_reading(item))
        except ItemError as err:
            problems.append(Problem(_item_id(item), str(err)))
    return readings, problems


def parse_status(raw: object) -> StationStatus:
    """Turn the API's ``status`` field into a :class:`StationStatus`.

    The field is a URI string, missing, or a list of URIs. For a list, the most
    restrictive status wins, so a station that is both active and suspended counts
    as suspended.

    Args:
        raw: The ``status`` value from a station item, or None if it was missing.

    Returns:
        The status; UNKNOWN when it is missing or unrecognised.
    """
    values = raw if isinstance(raw, list) else [raw]
    found = {
        _STATUS_SUFFIXES.get(str(value).rsplit("/", 1)[-1], StationStatus.UNKNOWN)
        for value in values
        if value is not None
    }
    for status in _STATUS_ORDER:
        if status in found:
            return status
    return StationStatus.UNKNOWN


def _items(payload: Mapping[str, Any]) -> Sequence[Any]:
    items = payload.get("items") if isinstance(payload, Mapping) else None
    if not isinstance(items, list):
        msg = "response has no 'items' list"
        raise ResponseShapeError(msg)
    return items


def _item_id(item: object) -> str:
    if isinstance(item, Mapping):
        return str(item.get("@id", "<no @id>"))
    return f"<{type(item).__name__} item>"


def _station(item: object) -> tuple[Station, list[str]]:
    if not isinstance(item, Mapping):
        msg = "item is not an object"
        raise ItemError(msg)
    reference = _required_str(item, "stationReference")
    raw_measures = item.get("measures", [])
    if isinstance(raw_measures, Mapping):
        raw_measures = [raw_measures]
    if not isinstance(raw_measures, list):
        msg = "'measures' is neither an object nor a list"
        raise ItemError(msg)
    measures = tuple(
        _measure(m)
        for m in raw_measures
        if isinstance(m, Mapping)
        and m.get("parameter") == "level"
        and m.get("qualifier") not in NOT_RIVER_LEVEL
    )
    scale = item.get("stageScale")
    downstage = item.get("downstageScale")
    notes: list[str] = []
    station = Station(
        reference=reference,
        label=str(item.get("label", reference)),
        river=_optional_str(item, "riverName"),
        status=parse_status(item.get("status")),
        measures=measures,
        stage_scale=_stage_scale(scale) if isinstance(scale, Mapping) else None,
        downstage_scale=(
            _stage_scale(downstage) if isinstance(downstage, Mapping) else None
        ),
        easting=_grid(item, "easting", notes),
        northing=_grid(item, "northing", notes),
    )
    return station, notes


def _grid(item: Mapping[str, Any], key: str, notes: list[str]) -> float | None:
    """Read a grid coordinate; note an invalid one and return None for it.

    The API sends a list of values for a few stations (as it does for ``status``),
    a few hundred metres apart. Every value must be valid, and the first is used.
    """
    raw = item.get(key)
    if raw is None:
        return None
    values = [_grid_value(v, _GRID_LIMITS[key]) for v in _as_list(raw)]
    if not values or None in values:
        notes.append(
            f"{key!r} is not a plausible grid coordinate: {raw!r} "
            "(station kept without it)"
        )
        return None
    return values[0]


def _as_list(raw: object) -> list[object]:
    return list(raw) if isinstance(raw, list) else [raw]


def _grid_value(raw: object, limit: float) -> float | None:
    value = _number(raw)
    if value is None and isinstance(raw, str):
        try:
            value = float(raw)
        except ValueError:
            return None
    if value is None or not 0.0 <= value <= limit:
        return None
    return value


def _measure(item: Mapping[str, Any]) -> Measure:
    period = item.get("period")
    return Measure(
        measure_id=_required_str(item, "@id"),
        parameter=str(item.get("parameter")),
        period_seconds=period
        if isinstance(period, int) and not isinstance(period, bool)
        else None,
        unit=_optional_str(item, "unitName"),
        qualifier=_optional_str(item, "qualifier"),
    )


def _stage_scale(item: Mapping[str, Any]) -> StageScale:
    return StageScale(
        typical_low=_number(item.get("typicalRangeLow")),
        typical_high=_number(item.get("typicalRangeHigh")),
        min_on_record=_record_value(item.get("minOnRecord")),
        max_on_record=_record_value(item.get("maxOnRecord")),
    )


def _record_value(raw: object) -> float | None:
    return _number(raw.get("value")) if isinstance(raw, Mapping) else None


def _reading(item: object) -> Reading:
    if not isinstance(item, Mapping):
        msg = "item is not an object"
        raise ItemError(msg)
    value = _number(item.get("value"))
    if value is None:
        msg = f"'value' is not a number: {item.get('value')!r}"
        raise ItemError(msg)
    return Reading(
        measure_id=_required_str(item, "measure"),
        time=_timestamp(_required_str(item, "dateTime")),
        value=value,
    )


def _timestamp(raw: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as err:
        msg = f"'dateTime' is not an ISO 8601 timestamp: {raw!r}"
        raise ItemError(msg) from err
    if parsed.tzinfo is None:
        msg = f"'dateTime' has no time zone: {raw!r}"
        raise ItemError(msg)
    return parsed


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    return float(raw)


def _required_str(item: Mapping[str, Any], key: str) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value:
        msg = f"missing or empty {key!r}"
        raise ItemError(msg)
    return value


def _optional_str(item: Mapping[str, Any], key: str) -> str | None:
    value = item.get(key)
    return value if isinstance(value, str) and value else None
