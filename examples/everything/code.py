"""Writes code.html, board.yaml's own text in colours, for the scene that scrolls through it.

    python code.py

The page's height is in the board (`code`'s `at`): one line of 30 px each.
"""

import html
import re
from pathlib import Path

HERE = Path(__file__).parent
WIDE, NARROW = 84, 60  # characters shown; the last lines leave room for the labels beside them
LABELLED = 16


def coloured(line: str) -> str:
    text = html.escape(line, quote=False)
    if line.lstrip().startswith("#"):
        return f"<i style='color:#9fb0bd'>{text}</i>"
    text = re.sub(r'("[^"]*")', r"<b style='color:#ffc857'>\1</b>", text)
    return re.sub(
        r"(^|[\s{,])([A-Za-z_][\w-]*:)(?=\s|$)", r"\1<b style='color:#ff8d80'>\2</b>", text
    )


def page(board: str) -> str:
    lines = board.splitlines()
    rows = []
    for i, line in enumerate(lines, 1):
        width = WIDE if i <= len(lines) - LABELLED else NARROW
        shown = line if len(line) <= width else line[: width - 1] + "…"
        rows.append(f"<span style='color:#aaa3be'>{i:4d}  </span>{coloured(shown)}")
    return (
        "<style>.yc b,.yc i{font-weight:400;font-style:normal}</style><div class='yc' "
        "style='white-space:pre;overflow:hidden;font:20px/30px var(--font-code),monospace;"
        "color:#d6dbe4'>" + "\n".join(rows) + "</div>"
    )


if __name__ == "__main__":
    (HERE / "code.html").write_text(page((HERE / "board.yaml").read_text()))
