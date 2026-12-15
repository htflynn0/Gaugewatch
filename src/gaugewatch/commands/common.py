"""What the sub-commands share."""

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from gaugewatch.collect import ReadingSource
from gaugewatch.models import Problem

DEFAULT_SNAPSHOTS = Path("data/snapshots")
# How many skipped items to list before summarising the rest.
SHOW_PROBLEMS = 5


@dataclass(frozen=True)
class Context:
    """Things a command needs from outside, replaceable in tests."""

    source_factory: Callable[[], ReadingSource]
    clock: Callable[[], datetime]


def add_snapshots_argument(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--snapshots`` option to a sub-command's parser."""
    parser.add_argument(
        "--snapshots",
        type=Path,
        default=DEFAULT_SNAPSHOTS,
        help=f"snapshot folder (default: {DEFAULT_SNAPSHOTS})",
    )


def print_problems(problems: Sequence[Problem], prefix: str = "  ") -> None:
    """List the first few skipped items on standard error, then summarise the rest."""
    for problem in problems[:SHOW_PROBLEMS]:
        print(f"{prefix}{problem.item_id}: {problem.reason}", file=sys.stderr)
    if len(problems) > SHOW_PROBLEMS:
        print(f"{prefix}... and {len(problems) - SHOW_PROBLEMS} more", file=sys.stderr)
