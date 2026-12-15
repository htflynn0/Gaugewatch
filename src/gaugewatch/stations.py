"""Keep the daily station list next to the snapshots (ADR-0001).

The raw API response is stored gzipped, with the time it was fetched, and parsed
again with :func:`gaugewatch.parse.parse_stations` when it's read. That keeps one
parser and no second file format.
"""

import gzip
import json
import os
import zlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from gaugewatch.models import Measure, Problem, Station
from gaugewatch.parse import ResponseShapeError, parse_stations

FILE_NAME = "stations.json.gz"
REFRESH_AFTER = timedelta(hours=24)


def write_stations(directory: Path, fetched_at: datetime, payload: Any) -> Path:
    """Store a raw ``/id/stations`` response, replacing the previous one atomically."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / FILE_NAME
    body = json.dumps({"fetched_at": fetched_at.isoformat(), "payload": payload})
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(gzip.compress(body.encode(), mtime=0))
    os.replace(temporary, path)
    return path


def needs_refresh(directory: Path, now: datetime) -> bool:
    """Return whether the station list is missing, unreadable or 24 hours old."""
    stored = _read(directory)
    return stored is None or now - stored[0] >= REFRESH_AFTER


def load_stations(
    directory: Path,
) -> tuple[list[Station], list[Problem], datetime] | None:
    """Return the stored stations, any that didn't parse, and when they were fetched.

    Returns:
        None if there is no usable station list.
    """
    stored = _read(directory)
    if stored is None:
        return None
    when, payload = stored
    try:
        stations, problems = parse_stations(payload)
    except ResponseShapeError:
        return None
    return stations, problems, when


def _read(directory: Path) -> tuple[datetime, Any] | None:
    try:
        data = json.loads(gzip.decompress((directory / FILE_NAME).read_bytes()))
        return datetime.fromisoformat(data["fetched_at"]), data["payload"]
    except (
        OSError,
        EOFError,
        zlib.error,
        UnicodeDecodeError,
        ValueError,
        KeyError,
        TypeError,
    ):
        return None


def measure_index(stations: list[Station]) -> dict[str, tuple[Station, Measure]]:
    """Map each measure ID to its station and measure."""
    return {m.measure_id: (s, m) for s in stations for m in s.measures}
