"""`reelspec capture`: real screenshots plus named element boxes, written only when called."""

import argparse
import sys
from pathlib import Path
from typing import Any


def add_parser(sub: Any) -> None:
    """The `capture` verb and its targets (`web`; later `android`, `ios`, `desktop`)."""
    capture = sub.add_parser("capture", help="screenshots plus <shot>.boxes.json for box: targets")
    targets = capture.add_subparsers(dest="target", required=True)
    web = targets.add_parser("web", help="run Playwright steps from steps.yaml")
    web.add_argument("steps", type=Path, help="steps.yaml (url, size, steps)")
    web.add_argument("-o", type=Path, required=True, metavar="DIR", help="output folder")


def run(args: argparse.Namespace) -> int:
    """Exit 0 when every shot was written; 2 on invalid steps or a failed step."""
    from reelspec.capture import web  # Playwright loads only when capturing

    try:
        shots = web.capture_web(web.load_steps(args.steps), args.o)
    except web.StepsError as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    for png in shots:
        print(f"wrote {png} {png.with_suffix('.boxes.json')}", file=sys.stderr)
    return 0
