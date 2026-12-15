"""One collection run: fetch the latest readings, save a snapshot, prune the window."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from gaugewatch import snapshots
from gaugewatch.models import Problem, Reading


class ReadingSource(Protocol):
    """Anything that returns the latest readings, such as :class:`EAClient`."""

    def latest_readings(self) -> tuple[list[Reading], list[Problem]]:
        """Return the latest readings and any items that didn't parse."""
        ...


@dataclass(frozen=True)
class CollectResult:
    """What a collection run did."""

    path: Path
    readings: int
    problems: tuple[Problem, ...]
    pruned: int


def collect(source: ReadingSource, directory: Path, now: datetime) -> CollectResult:
    """Fetch the latest readings, write them as a snapshot, and prune old snapshots.

    Args:
        source: Where the readings come from.
        directory: The snapshot folder.
        now: The run time, used to name the snapshot and to prune. Timezone-aware.

    Returns:
        A summary of the run.
    """
    readings, problems = source.latest_readings()
    path = snapshots.write_snapshot(directory, now, readings)
    pruned = snapshots.prune(directory, now)
    return CollectResult(path, len(readings), tuple(problems), len(pruned))
