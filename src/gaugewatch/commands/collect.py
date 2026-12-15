"""``gaugewatch collect``: fetch the latest readings and save an hourly snapshot."""

import argparse
import sys
from typing import Any

from gaugewatch.client import TruncatedResponseError
from gaugewatch.collect import collect
from gaugewatch.commands.common import Context, add_snapshots_argument, print_problems
from gaugewatch.parse import ResponseShapeError
from gaugewatch.transport import FetchError


def register(subparsers: Any) -> None:
    """Add the ``collect`` sub-command."""
    parser: argparse.ArgumentParser = subparsers.add_parser(
        "collect",
        help="fetch the latest readings and save an hourly snapshot",
        description=(
            "Fetch every gauge's latest reading from the Environment Agency API (one "
            "request), save it as a snapshot and delete snapshots older than 14 days."
        ),
    )
    add_snapshots_argument(parser)
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace, context: Context) -> int:
    """Collect once; return 1 if the readings couldn't be fetched."""
    try:
        result = collect(context.source_factory(), args.snapshots, context.clock())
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
        print_problems(result.problems)
    return 0
