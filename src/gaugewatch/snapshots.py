"""Store hourly snapshots of the latest readings as gzipped CSV files (ADR-0001).

Each collection run writes one file, named by the time it ran, for example
``20261215T1800Z.csv.gz``. The rolling window is simply the files newer than the
cut-off; older files are deleted by name. A file that can't be read is reported and
skipped, so one bad file never loses the rest of the window.
"""

import csv
import gzip
import io
import os
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from gaugewatch.models import Problem, Reading

SUFFIX = ".csv.gz"
NAME_FORMAT = "%Y%m%dT%H%MZ"
HEADER = ("measure", "time", "value")
WINDOW = timedelta(days=14)


@dataclass(frozen=True)
class Snapshot:
    """The readings from one collection run."""

    taken_at: datetime
    readings: tuple[Reading, ...]


def snapshot_path(directory: Path, taken_at: datetime) -> Path:
    """Return the file name for a snapshot taken at ``taken_at`` (UTC)."""
    return directory / (taken_at.astimezone(UTC).strftime(NAME_FORMAT) + SUFFIX)


def write_snapshot(
    directory: Path, taken_at: datetime, readings: Iterable[Reading]
) -> Path:
    """Write one snapshot, replacing any file with the same name.

    The file is written under a temporary name and then renamed, so a run that dies
    part-way never leaves a half-written snapshot in the window.

    Args:
        directory: The snapshot folder; created if it doesn't exist.
        taken_at: When the readings were collected. Must be timezone-aware.
        readings: The readings to store.

    Returns:
        The path written.

    Raises:
        ValueError: If ``taken_at`` has no time zone.
    """
    if taken_at.tzinfo is None:
        msg = "taken_at must be timezone-aware"
        raise ValueError(msg)
    directory.mkdir(parents=True, exist_ok=True)
    path = snapshot_path(directory, taken_at)
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(HEADER)
    for r in sorted(readings, key=lambda r: r.measure_id):
        writer.writerow(
            (r.measure_id, r.time.astimezone(UTC).isoformat(), repr(r.value))
        )
    temporary = path.with_name(path.name + ".tmp")
    # mtime=0 keeps the file byte-identical for identical readings.
    temporary.write_bytes(gzip.compress(text.getvalue().encode(), mtime=0))
    os.replace(temporary, path)
    return path


def load_window(
    directory: Path, now: datetime, window: timedelta = WINDOW
) -> tuple[list[Snapshot], list[Problem]]:
    """Load every snapshot taken within ``window`` before ``now``, oldest first.

    Args:
        directory: The snapshot folder. A missing folder is an empty window.
        now: The end of the window. Must be timezone-aware.
        window: How far back to look.

    Returns:
        The snapshots, oldest first, and a problem for each file or row skipped.
    """
    snapshots: list[Snapshot] = []
    problems: list[Problem] = []
    cutoff = now - window
    for path, taken_at in _snapshot_files(directory):
        if not cutoff <= taken_at <= now:
            continue
        try:
            readings = _read(path, problems)
        except (OSError, EOFError, zlib.error, UnicodeDecodeError, csv.Error) as err:
            problems.append(Problem(path.name, f"unreadable snapshot: {err}"))
            continue
        snapshots.append(Snapshot(taken_at, tuple(readings)))
    return snapshots, problems


def prune(directory: Path, now: datetime, window: timedelta = WINDOW) -> list[Path]:
    """Delete snapshots older than ``window`` before ``now``, and leftover temp files.

    Only files whose names match the snapshot pattern are touched.

    Returns:
        The paths deleted.
    """
    removed: list[Path] = []
    cutoff = now - window
    for path, taken_at in _snapshot_files(directory):
        if taken_at < cutoff:
            path.unlink()
            removed.append(path)
    if directory.is_dir():
        for temporary in directory.glob("*" + SUFFIX + ".tmp"):
            temporary.unlink()
            removed.append(temporary)
    return removed


def _snapshot_files(directory: Path) -> list[tuple[Path, datetime]]:
    if not directory.is_dir():
        return []
    found = []
    for path in directory.glob("*" + SUFFIX):
        stem = path.name.removesuffix(SUFFIX)
        try:
            taken_at = datetime.strptime(stem, NAME_FORMAT).replace(tzinfo=UTC)
        except ValueError:
            continue
        found.append((path, taken_at))
    return sorted(found, key=lambda item: item[1])


def _read(path: Path, problems: list[Problem]) -> list[Reading]:
    rows = csv.reader(io.StringIO(gzip.decompress(path.read_bytes()).decode()))
    if next(rows, None) != list(HEADER):
        msg = f"unexpected header in {path.name}"
        raise csv.Error(msg)
    readings = []
    for number, row in enumerate(rows, start=2):
        try:
            measure, time, value = row
            readings.append(
                Reading(measure, datetime.fromisoformat(time), float(value))
            )
        except ValueError as err:
            problems.append(Problem(f"{path.name}:{number}", f"bad row: {err}"))
    return readings
