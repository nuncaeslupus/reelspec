"""Contrast matrix (v0.6 R37, R40): every built-in theme × every built-in palette × `tone`
resolves to colour roles whose text pairs meet the `W-CONTRAST` floors.

Gate: `contrast_failures == 0`. Contrast is computed in Python on the resolved flat theme
(no browser), so the whole matrix stays cheap enough for every CI run.
"""

import copy
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from reelspec import canvas, palettes
from reelspec.look import resolve_theme
from reelspec.resolve import _file

# (text role or hex, the role under it, floor): body text 4.5:1, large accent 3:1 (W-CONTRAST)
PAIRS = (
    ("ink", "bg", 4.5),
    ("ink", "panel", 4.5),
    ("#ffffff", "userBubble", 4.5),  # a user chat bubble: white text (runtime base.css)
    ("dim", "bg", 4.5),
    ("dim", "panel", 4.5),
    ("accent", "bg", 3.0),
    ("accent2", "bg", 3.0),
    ("k", "panel", 4.5),
    ("s", "panel", 4.5),
    ("n", "panel", 4.5),
)


@pytest.fixture(autouse=True)
def _parsed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parse the registry YAML once: the matrix resolves ~900 looks, each of which reads it."""
    parsed = cache(canvas._data_files)
    monkeypatch.setattr(canvas, "_data_files", lambda kind: copy.deepcopy(parsed(kind)))


def failures(theme: Any, tmp: Path) -> list[str]:
    """`role/on ratio` for each text pair of `theme` below its floor, and any error."""
    board = {"version": 1, "title": "matrix", "theme": theme, "scenes": []}
    out, found = resolve_theme(board, tmp, _file)
    bad = [f"{f.code} {f.message}" for f in found if f.severity == "error"]
    flat = out["theme"]
    for text, on, floor in PAIRS:
        ink = text if text.startswith("#") else flat.get(text)
        if ink is None or on not in flat:
            bad.append(f"{text}/{on} missing")
        elif (ratio := palettes.contrast(ink, flat[on])) < floor:
            bad.append(f"{text}/{on} {ratio:.2f} < {floor}")
    return bad


def test_matrix_every_theme_palette_tone_passes_contrast(tmp_path: Path) -> None:
    themes = canvas.registry_names()["theme"]
    names = palettes.builtin_names()
    found = [
        f"{theme}/{palette}/{tone}: {bad}"
        for theme in themes
        for palette in names
        for tone in palettes.TONES
        for bad in failures({"name": theme, "palette": palette, "tone": tone}, tmp_path)
    ]
    cells = len(themes) * len(names) * len(palettes.TONES)
    print(f"contrast_failures == {len(found)} ({len(themes)} themes x {len(names)} palettes"
          f" x {len(palettes.TONES)} tones = {cells} looks, {len(PAIRS)} pairs each)")  # fmt: skip
    assert len(themes) >= 26 and len(names) >= 16
    assert found == []


def test_matrix_flags_an_unreadable_override(tmp_path: Path) -> None:
    """The measure catches a bad mix: a full `roles` override with ink close to the ground."""
    palette = {"primary": "#0b5fff", "roles": {"ink": "#eeeeee", "bg": "#ffffff"}}
    bad = failures({"name": "clean", "palette": palette, "tone": "light"}, tmp_path)
    assert any(b.startswith("ink/bg ") for b in bad), bad
