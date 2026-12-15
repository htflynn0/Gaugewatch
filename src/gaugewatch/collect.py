"""One collection run: save a snapshot, refresh the station list daily, prune."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from gaugewatch import snapshots, stations
from gaugewatch.client import TruncatedResponseError
from gaugewatch.models import Problem, Reading
from gaugewatch.parse import ResponseShapeError
from gaugewatch.transport import FetchError


class ReadingSource(Protocol):
    """Where the data comes from, such as :class:`gaugewatch.client.EAClient`."""

    def latest_readings(self) -> tuple[list[Reading], list[Problem]]:
        """Return the latest readings and any items that didn't parse."""
        ...

    def level_stations_payload(self) -> Any:
        """Return the raw level-station response."""
        ...


@dataclass(frozen=True)
class CollectResult:
    """What a collection run did."""

    path: Path
    readings: int
    problems: tuple[Problem, ...]
    pruned: int
    stations_refreshed: bool = False
    stations_error: str | None = None


def collect(source: ReadingSource, directory: Path, now: datetime) -> CollectResult:
    """Fetch and save the latest readings, refresh stale station data, prune.

    The readings are saved first. If the station refresh then fails, the readings
    are kept, the error is returned, and the previous station list stays in place.

    Args:
        source: Where the data comes from.
        directory: The snapshot folder.
        now: The run time, used to name the snapshot and to prune. Timezone-aware.

    Returns:
        A summary of the run.
    """
    readings, problems = source.latest_readings()
    path = snapshots.write_snapshot(directory, now, readings)
    pruned = snapshots.prune(directory, now)
    refreshed = False
    error = None
    if stations.needs_refresh(directory, now):
        try:
            payload = source.level_stations_payload()
            if not isinstance(payload, dict) or not isinstance(
                payload.get("items"), list
            ):
                msg = "station response has no 'items' list"
                raise ResponseShapeError(msg)
            stations.write_stations(directory, now, payload)
            refreshed = True
        except (FetchError, TruncatedResponseError, ResponseShapeError) as err:
            error = str(err)
    return CollectResult(
        path, len(readings), tuple(problems), len(pruned), refreshed, error
    )
