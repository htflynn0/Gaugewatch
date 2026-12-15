"""``gaugewatch report``: judge the newest snapshot and write a Markdown report."""

import argparse
import sys
from pathlib import Path
from typing import Any

from gaugewatch.commands.common import Context, add_snapshots_argument, print_problems
from gaugewatch.report import render_report
from gaugewatch.rules import judge_freshness, judge_range
from gaugewatch.snapshots import load_window
from gaugewatch.stations import load_stations, measure_index


def register(subparsers: Any) -> None:
    """Add the ``report`` sub-command."""
    parser: argparse.ArgumentParser = subparsers.add_parser(
        "report",
        help="judge the latest snapshot and write a Markdown report",
        description=(
            "Judge how fresh each measure's latest reading is in the most recent "
            "snapshot, and write the report as Markdown. Makes no network requests."
        ),
    )
    add_snapshots_argument(parser)
    parser.add_argument(
        "--output",
        type=Path,
        help="write the report to this file instead of standard output",
    )
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace, context: Context) -> int:
    """Write the report; return 1 if there's no recent snapshot."""
    directory: Path = args.snapshots
    snapshots, problems = load_window(directory, context.clock())
    print_problems(problems, prefix="gaugewatch: skipped ")
    if not snapshots:
        print(
            f"gaugewatch: no snapshot from the last 14 days in {directory}; "
            "run 'gaugewatch collect' first",
            file=sys.stderr,
        )
        return 1
    latest = snapshots[-1]
    stored = load_stations(directory)
    pairs = measure_index(stored[0]) if stored else None
    by_measure = {k: v[0] for k, v in pairs.items()} if pairs is not None else None
    text = render_report(
        judge_freshness(latest.readings, latest.taken_at),
        latest.taken_at,
        by_measure,
        judge_range(latest.readings, pairs) if pairs is not None else None,
    )
    output: Path | None = args.output
    if output is None:
        print(text, end="")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        print(f"Wrote the report to {output}.")
    return 0
