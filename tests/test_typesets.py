"""Type sets (v0.6 R39): named font pairings, pinned in the package's font lock, and the
`type` part's knobs `set`, `scale` and `weight` with per-role overrides.

Gate: `typesets_unpinned == 0`, the number of type set font files without a sha256 pin in
`src/reelspec/reelspec.fonts.lock`.
"""

import json
from pathlib import Path
from typing import Any

import yaml

from reelspec import fonts, render, timeline, typesets
from reelspec.look import resolve_theme
from reelspec.presets import preset
from reelspec.resolve import _file, resolve
from reelspec.runtime import Session

SETS = (
    "geometric",
    "humanist",
    "grotesk",
    "editorial",
    "classic-serif",
    "slab",
    "rounded",
    "condensed",
    "mono-tech",
    "handwritten",
)


def _board(theme: Any) -> dict[str, Any]:
    scenes = [{"title": {"text": "Heading"}}]
    return {"version": 1, "title": "t", "theme": theme, "scenes": scenes}


def _look(theme: Any, base: Path) -> tuple[dict[str, Any], list[Any]]:
    board, found = resolve_theme(_board(theme), base, _file)
    return board["theme"], found


def test_typesets_every_file_pinned_by_sha256() -> None:
    assert set(SETS) <= set(typesets.builtin_names())
    lock = json.loads(fonts.PACKAGE_LOCK.read_text())
    unpinned = []
    for name in typesets.builtin_names():
        entry = typesets.builtin(name)
        assert entry["doc"] and entry["tags"], name
        assert {"heading", "body", "code"} <= entry.keys(), name
        for role in typesets.ROLES:
            spec = entry.get(role)
            if spec is None:
                continue
            assert spec.startswith("google:"), (name, role)
            faces = lock.get(spec)
            if not faces or not all(fonts._valid(f, pinned=True) for f in faces):
                unpinned.append(f"{name}.{role}: {spec}")
    print(f"typesets_unpinned == {len(unpinned)}")
    assert unpinned == []


def test_typeset_offline_board_uses_package_pins(tmp_path: Path, monkeypatch: Any) -> None:
    # a board with no lock of its own: the package lock pins the set's faces, so offline
    # mode asks the cache for exactly those files (and the cache is empty here)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    spec = typesets.builtin("humanist")["heading"]
    lock: dict[str, Any] = {}
    try:
        fonts.google(spec, lock, "offline")
    except fonts.FontError as exc:
        assert "is not in the font cache" in str(exc) and "fonts.gstatic.com" in str(exc)
    else:
        raise AssertionError("offline with an empty cache must fail")


def test_type_set_gives_fonts_and_role_override_wins(tmp_path: Path) -> None:
    humanist = typesets.builtin("humanist")
    look = {"name": "calm", "type": {"set": "humanist", "heading": "google:Fraunces:600"}}
    theme, found = _look(look, tmp_path)
    theme_fonts = theme["fonts"]
    assert theme_fonts["body"] == humanist["body"] and theme_fonts["code"] == humanist["code"]
    assert theme_fonts["heading"] == "google:Fraunces:600"  # the per-role override
    assert "ui" not in theme_fonts  # ui follows body in the page
    info = {f.pointer: f.message for f in found if f.code == "I-LOOK"}
    assert info["/theme/type"] == "type set humanist (built-in); inline: heading"


def test_type_knobs_out_of_range_give_e_part(tmp_path: Path) -> None:
    bad = {"name": "calm", "type": {"set": "fancy", "scale": 2, "weight": "heavy"}}
    _, found = _look(bad, tmp_path)
    errors = sorted((f.code, f.pointer) for f in found if f.severity == "error")
    assert errors == [("E-PART", f"/theme/type/{k}") for k in ("scale", "set", "weight")]
    msgs = " ".join(f.message for f in found if f.severity == "error")
    assert "geometric" in msgs and "0.8" in msgs and "light" in msgs


def test_type_weight_sets_heading_and_body_weights(tmp_path: Path) -> None:
    theme, found = _look({"name": "calm", "type": {"weight": "bold"}}, tmp_path)
    assert theme["type_weights"] == typesets.WEIGHTS["bold"] and theme["fonts"]["heading"]
    assert "type_scale" not in theme  # an unset knob leaves the page's sizes alone


def _heading_px(tmp_path: Path, theme: Any) -> tuple[float, float]:
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(_board(theme)))
    board = resolve(yaml.safe_load(path.read_text()), path.parent).board
    size = "() => [...document.querySelectorAll('.scene h1')].map(h => parseFloat(getComputedStyle(h).fontSize))[0]"  # noqa: E501
    weight = "() => +getComputedStyle(document.querySelector('.scene h1')).fontWeight"
    with Session((1280, 720)) as session:
        timeline.load(session, render.page_board(board, preset("youtube")))
        session.seek(0.5)
        return session.page.evaluate(size), session.page.evaluate(weight)


def test_type_scale_changes_heading_size_proportionally(tmp_path: Path) -> None:
    base, w0 = _heading_px(tmp_path, "calm")
    big, w1 = _heading_px(tmp_path, {"name": "calm", "type": {"scale": 1.3, "weight": "light"}})
    assert abs(big / base - 1.3) < 0.01, (base, big)
    assert (w0, w1) == (800, typesets.WEIGHTS["light"]["h1"])
