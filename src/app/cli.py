"""Command-line entry point."""

import argparse
from collections.abc import Sequence

from . import __version__


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Example:
        >>> build_parser().prog
        'app'
    """
    parser = argparse.ArgumentParser(prog=__package__, description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the process exit code."""
    build_parser().parse_args(argv)
    return 0
