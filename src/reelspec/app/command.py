"""`reelspec app`: see a storyboard live in the browser and change it.

reelspec app                 the storyboards of this folder
reelspec app video.yaml      that one
reelspec app --no-open       only print the address, for another browser of this computer
"""

import argparse
import sys
import webbrowser
from pathlib import Path
from typing import Any


def add_parser(sub: Any) -> None:
    parser = sub.add_parser("app", help="see and change a storyboard in the browser, with a chat")
    parser.add_argument("path", nargs="?", type=Path, default=Path(), help="a storyboard or folder")
    parser.add_argument("--port", type=int, default=0, help="default: a free one")
    parser.add_argument("--no-open", action="store_true", help="print the address and open nothing")


def run(args: argparse.Namespace) -> int:
    from reelspec.app.server import App, Server, serve  # the browser's code loads only here

    path: Path = args.path
    if not path.exists():
        print(f"reelspec: there is no {path}", file=sys.stderr)
        return 2
    path = path.resolve()  # a link opens the storyboard it leads to
    app = App(path if path.is_dir() else path.parent)
    try:
        server = Server(app, args.port)
    except (OSError, OverflowError) as exc:
        print(f"reelspec: port {args.port}: {exc}", file=sys.stderr)
        return 2
    if path.is_file():
        app.open(path.name)
    print(f"reelspec app: {server.url}\nCtrl+C here, or Quit in the window, ends it.", flush=True)
    serve(app, server, lambda: None if args.no_open else webbrowser.open(server.url))
    return 0
