"""The ``gaugewatch`` command line: a thin shell over :mod:`gaugewatch.commands`."""

import argparse
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version

from gaugewatch.client import EAClient
from gaugewatch.collect import ReadingSource
from gaugewatch.commands import build_site, collect, report, summarise
from gaugewatch.commands.common import Context
from gaugewatch.transport import UrllibTransport

# Each module adds one sub-command; a new command is one line here.
COMMANDS = (collect, report, summarise, build_site)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``gaugewatch`` command."""
    parser = argparse.ArgumentParser(
        prog="gaugewatch",
        description="Audit the health of England's river-level gauges.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('gaugewatch')}"
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    for command in COMMANDS:
        command.register(subparsers)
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
        The exit code: 0 on success, 1 if the command failed.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 0
    exit_code: int = handler(args, Context(source_factory, clock))
    return exit_code
