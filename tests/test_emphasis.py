"""Palette emphasis (v0.7 R51, issue #162; `emphasis.py`): `emphasis: series` colours a
list's, stepper's, timeline's or feature-grid's items from the look's series ramp, `accent`
one item (`item`); a connector takes one colour. Series colours meet 3:1 on `bg` and `panel`
over every theme × palette × tone (the v0.6 matrix), and ink stays 4.5:1 on a tile's tint.
"""

import copy
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from reelspec import canvas, emphasis, palettes, timeline
from reelspec.look import resolve_theme
from reelspec.resolve import _file, resolve
from reelspec.runtime import Session

SIZE = (1280, 720)


@pytest.fixture(autouse=True)
def _parsed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    parsed = cache(canvas._data_files)
    monkeypatch.setattr(canvas, "_data_files", lambda kind: copy.deepcopy(parsed(kind)))


def _mix(colour: str, ground: str, share: float) -> str:
    a, b = palettes._rgb(colour), palettes._rgb(ground)
    mixed = (x * share + y * (1 - share) for x, y in zip(a, b, strict=True))
    return "#" + "".join(f"{round(v * 255):02x}" for v in mixed)


def _failures(theme: Any, tmp: Path) -> list[str]:
    board = {"version": 1, "title": "emphasis", "theme": theme, "scenes": []}
    flat = resolve_theme(board, tmp, _file)[0]["theme"]
    ramp = emphasis.series(flat)
    bad = [] if len(set(ramp)) == emphasis.SERIES_N else [f"only {len(set(ramp))} colours"]
    for c in ramp:
        for ground in ("bg", "panel"):
            if (r := palettes.contrast(c, flat[ground])) < emphasis.FLOOR:
                bad.append(f"{c}/{ground} {r:.2f}")
        tint = _mix(c, flat["panel"], emphasis.TINT)
        if (r := palettes.contrast(flat["ink"], tint)) < 4.5:
            bad.append(f"ink on {c} tint {r:.2f}")
    return bad


def test_emphasis_series_colours_meet_contrast(tmp_path: Path) -> None:
    themes = canvas.registry_names()["theme"]
    looks: list[Any] = [{"name": t} for t in themes]
    looks += [
        {"name": t, "palette": p, "tone": tone}
        for t in themes
        for p in palettes.builtin_names()
        for tone in palettes.TONES
    ]
    found = [f"{look}: {b}" for look in looks for b in _failures(look, tmp_path)]
    print(f"series_contrast_failures == {len(found)} ({len(looks)} looks x {emphasis.SERIES_N})")
    assert found == []


def _board(theme: Any = None) -> dict[str, Any]:
    rows = ["Plan", "Build", "Ship"]
    elements = [
        {"id": "l", "type": "list", "at": [40, 40, 400, 200], "items": rows, "emphasis": "series"},
        {"id": "a", "type": "list", "at": [40, 300, 400, 200], "items": rows,
         "emphasis": "accent", "item": 1},
        {"id": "s", "type": "stepper", "at": [500, 40, 400, 200], "items": rows,
         "emphasis": "series"},
        {"id": "c", "type": "connector", "from": "l.right", "to": "s.left", "emphasis": "series",
         "item": 2},
        {"id": "f", "type": "feature-grid", "at": [500, 300, 700, 300], "cols": 3,
         "items": [{"icon": "zap", "title": t} for t in rows], "emphasis": "series"},
    ]  # fmt: skip
    scene = {"dur": 2, "canvas": {"size": list(SIZE), "elements": elements, "timeline": []}}
    board: dict[str, Any] = {"version": 1, "title": "emphasis", "scenes": [scene]}
    if theme:
        board["theme"] = theme
    return board


def test_emphasis_stamps_series_and_accent(tmp_path: Path) -> None:
    out = resolve(_board({"name": "calm"}), tmp_path, font_mode="offline")
    assert out.ok, out.findings
    els = {e["id"]: e for e in out.board["scenes"][0]["canvas"]["elements"]}
    ramp = emphasis.series(out.board["theme"])
    assert els["l"]["_emph"] == ramp[:3]
    assert els["a"]["_emph"] == [None, ramp[0], None]
    assert els["c"]["_emph"] == [ramp[2]]


def test_emphasis_unknown_mode_is_a_schema_error(tmp_path: Path) -> None:
    board = _board()
    board["scenes"][0]["canvas"]["elements"][0]["emphasis"] = "rainbow"
    assert not resolve(board, tmp_path, font_mode="offline").ok


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


COLOURS = """() => {
  const all = (sel, k) => [...document.querySelectorAll(sel)].map((n) => getComputedStyle(n)[k]);
  return {
    list: all('[data-el="l"] [data-row] span', 'backgroundColor'),
    hi: all('[data-el="a"] [data-row] > div', 'backgroundColor'),
    dots: all('[data-el="s"] [data-dot]', 'borderTopColor'),
    line: all('[data-el="c"] path', 'stroke')[0],
  };
}"""


def _rgb(hex_: str) -> str:
    r, g, b = (round(x * 255) for x in palettes._rgb(hex_))
    return f"rgb({r}, {g}, {b})"


def test_emphasis_renders_item_colours(session: Session, tmp_path: Path) -> None:
    out = resolve(_board({"name": "calm"}), tmp_path, font_mode="offline")
    timeline.load(session, out.board)
    session.seek(1)
    got = session.page.evaluate(COLOURS)
    ramp = [_rgb(c) for c in emphasis.series(out.board["theme"])]
    assert [c for c in got["list"] if c in ramp] == ramp[:3]
    assert got["dots"] == ramp[:3]
    assert got["line"] == ramp[2]
    tinted = [c not in ("rgba(0, 0, 0, 0)", "transparent") for c in got["hi"]]
    assert tinted == [False, True, False]
