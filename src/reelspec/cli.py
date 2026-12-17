"""Command-line entry point for reelspec."""

import argparse
from collections.abc import Sequence

from reelspec import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reelspec",
        description="Storyboards an agent can check, rendered to GIF and MP4.",
    )
    parser.add_argument("--version", action="version", version=f"reelspec {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0
