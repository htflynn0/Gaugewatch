"""The ``gaugewatch`` command line."""

import argparse
from importlib.metadata import version


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``gaugewatch`` command."""
    parser = argparse.ArgumentParser(
        prog="gaugewatch",
        description="Audit the health of England's river-level gauges.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('gaugewatch')}"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command line and return the process exit code.

    Args:
        argv: Arguments without the program name; defaults to ``sys.argv[1:]``.

    Returns:
        The exit code: 0 on success.
    """
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0
