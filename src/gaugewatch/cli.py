"""The ``gaugewatch`` command line."""

import argparse
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from gaugewatch.client import EAClient, TruncatedResponseError
from gaugewatch.collect import ReadingSource, collect
from gaugewatch.parse import ResponseShapeError
from gaugewatch.report import render_report
from gaugewatch.rules import judge_freshness, judge_range
from gaugewatch.snapshots import load_window
from gaugewatch.stations import load_stations
from gaugewatch.transport import FetchError, UrllibTransport

DEFAULT_SNAPSHOTS = Path("data/snapshots")
# How many skipped items to list before summarising the rest.
SHOW_PROBLEMS = 5


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``gaugewatch`` command."""
    parser = argparse.ArgumentParser(
        prog="gaugewatch",
        description="Audit the health of England's river-level gauges.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('gaugewatch')}"
    )
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    collect_parser = commands.add_parser(
        "collect",
        help="fetch the latest readings and save an hourly snapshot",
        description=(
            "Fetch every gauge's latest reading from the Environment Agency API (one "
            "request), save it as a snapshot and delete snapshots older than 14 days."
        ),
    )
    collect_parser.add_argument(
        "--snapshots",
        type=Path,
        default=DEFAULT_SNAPSHOTS,
        help=f"snapshot folder (default: {DEFAULT_SNAPSHOTS})",
    )
    report_parser = commands.add_parser(
        "report",
        help="judge the latest snapshot and write a Markdown report",
        description=(
            "Judge how fresh each measure's latest reading is in the most recent "
            "snapshot, and write the report as Markdown. Makes no network requests."
        ),
    )
    report_parser.add_argument(
        "--snapshots",
        type=Path,
        default=DEFAULT_SNAPSHOTS,
        help=f"snapshot folder (default: {DEFAULT_SNAPSHOTS})",
    )
    report_parser.add_argument(
        "--output",
        type=Path,
        help="write the report to this file instead of standard output",
    )
    return parser


def _default_source() -> ReadingSource:
    return EAClient(UrllibTransport())


def main(
    argv: list[str] | None = None,
    *,
    source_factory: Callable[[], ReadingSource] = _default_source,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """Run the command line and return the process exit code.

    Args:
        argv: Arguments without the program name; defaults to ``sys.argv[1:]``.
        source_factory: Makes the reading source; replaced in tests.
        clock: Returns the current time; replaced in tests.

    Returns:
        The exit code: 0 on success, 1 if the data couldn't be fetched.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "report":
        return _report(args.snapshots, args.output, clock())
    if args.command != "collect":
        parser.print_help()
        return 0
    try:
        result = collect(source_factory(), args.snapshots, clock())
    except (FetchError, TruncatedResponseError, ResponseShapeError) as err:
        print(f"gaugewatch: collect failed: {err}", file=sys.stderr)
        return 1
    print(
        f"Saved {result.readings} readings to {result.path}; "
        f"pruned {result.pruned} old file(s)."
    )
    if result.stations_refreshed:
        print("Refreshed the station list.")
    if result.stations_error:
        print(
            f"gaugewatch: warning: station list not refreshed: {result.stations_error}",
            file=sys.stderr,
        )
    if result.problems:
        print(f"Skipped {len(result.problems)} item(s):", file=sys.stderr)
        for problem in result.problems[:SHOW_PROBLEMS]:
            print(f"  {problem.item_id}: {problem.reason}", file=sys.stderr)
        if len(result.problems) > SHOW_PROBLEMS:
            print(
                f"  ... and {len(result.problems) - SHOW_PROBLEMS} more",
                file=sys.stderr,
            )
    return 0


def _report(directory: Path, output: Path | None, now: datetime) -> int:
    snapshots, problems = load_window(directory, now)
    for problem in problems[:SHOW_PROBLEMS]:
        print(
            f"gaugewatch: skipped {problem.item_id}: {problem.reason}", file=sys.stderr
        )
    if not snapshots:
        print(
            f"gaugewatch: no snapshot from the last 14 days in {directory}; "
            "run 'gaugewatch collect' first",
            file=sys.stderr,
        )
        return 1
    latest = snapshots[-1]
    stored = load_stations(directory)
    pairs = (
        {m.measure_id: (station, m) for station in stored[0] for m in station.measures}
        if stored
        else None
    )
    by_measure = {k: v[0] for k, v in pairs.items()} if pairs is not None else None
    text = render_report(
        judge_freshness(latest.readings, latest.taken_at),
        latest.taken_at,
        by_measure,
        judge_range(latest.readings, pairs) if pairs is not None else None,
    )
    if output is None:
        print(text, end="")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        print(f"Wrote the report to {output}.")
    return 0
