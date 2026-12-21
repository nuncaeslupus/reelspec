"""Mood themes (v0.6 R40): 16 generic themes named by mood, each with a doc line, tags,
default parts, dial defaults and a dial map.

Gate: `theme_variant_distance_min >= 0.08`. Every mood is at least 0.08 (mean pixel
distance, 0-1, at 160x90, the v0.3 metric) from every other mood, and two variants made
with its own dials only (`tone` flipped; `texture` at the far end from its default) are
0.08 from the base and from each other.
"""

import io
from collections.abc import Iterator
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops, ImageStat

from reelspec.canvas import data_entry, registry_names
from reelspec.look import resolve_theme
from reelspec.model import validate
from reelspec.resolve import _file, resolve
from reelspec.runtime import Session
from reelspec.templates import DIALS

MOODS = ["clean", "calm", "bold", "warm", "optimistic", "technical", "elegant", "gentle",
         "playful", "editorial", "night", "retro", "minimal", "natural", "cinematic",
         "futuristic"]  # fmt: skip
MIN_DISTANCE = 0.08
MAX_DIAL_LINES = 6
STILL_T = 5.5  # inside the second scene, after its entrance (as tests/test_styles.py)
SHOW: list[dict[str, Any]] = [
    {"title": {"text": "Ship faster", "sub": "Storyboards an agent can check"}, "dur": 2.4},
    {
        "terminal": {
            "title": "Render every format",
            "w": 760,
            "h": 260,
            "fontSize": 24,
            "lines": [
                {"cmd": "uvx reelspec render launch.yaml"},
                {"out": "launch.gif  2.1 MB  12.0 s"},
                {"out": "launch.mp4  1.4 MB"},
            ],
        },
        "dur": 4.5,
    },
]


def variants(name: str) -> list[dict[str, Any]]:
    """Two looks of mood `name` made with its dials only: the other tone, and texture at the
    far end from the default (a plain ground, or a busy one when the default is plain)."""
    dials = data_entry("theme", name).get("dials", {})
    tone = "light" if dials.get("tone") == "dark" else "dark"
    texture = 0 if dials.get("texture", 0) >= 0.5 else 1
    return [{"name": name, "tone": tone}, {"name": name, "texture": texture}]


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _still(session: Session, theme: Any, tmp: Path) -> Image.Image:
    out = resolve({"version": 1, "title": "moods", "theme": theme, "scenes": SHOW}, tmp)
    assert [f for f in out.findings if f.severity == "error"] == [], (theme, out.findings)
    session.load(out.board)
    session.seek(STILL_T)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    return img.resize((160, 90), Image.Resampling.BOX)


def _distance(a: Image.Image, b: Image.Image) -> float:
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3 / 255


def test_moods_have_doc_tags_parts_and_dial_maps(tmp_path: Path) -> None:
    assert set(MOODS) <= set(registry_names()["theme"])
    for name in MOODS:
        entry = data_entry("theme", name)
        assert entry["doc"] and "\n" not in entry["doc"], name
        assert len(entry["tags"]) >= 3 and name in entry["tags"], name
        assert set(entry["dial_map"]) <= set(DIALS), name
        assert {"tone", "texture", "energy"} <= set(entry["dial_map"]), name
        own = {k: v for k, v in entry.items() if k != "doc"}
        assert validate({"version": 1, "title": "t", "theme": own, "scenes": SHOW}) == [], name
        for look in (name, *variants(name)):
            board = {"version": 1, "title": "t", "theme": look, "scenes": SHOW}
            _, found = resolve_theme(board, tmp_path, _file)
            assert [f for f in found if f.severity == "error"] == [], (look, found)


def test_moods_parts_swap_without_losing_the_mood(tmp_path: Path) -> None:
    """A palette or background given in the look replaces the mood's; its dials still work."""
    look = {"name": "warm", "palette": "forest", "background": {"type": "solid"}, "energy": 1}
    board = {"version": 1, "title": "t", "theme": look, "scenes": SHOW}
    flat = resolve_theme(board, tmp_path, _file)[0]["theme"]
    base = resolve_theme({**board, "theme": "warm"}, tmp_path, _file)[0]["theme"]
    assert flat["background"] == {"type": "solid"}
    assert flat["accent"] != base["accent"] and flat["fonts"] == base["fonts"]
    assert flat["motion"]["speed"] == 1.6 and flat["transition"] != base["transition"]


def test_moods_pairwise_distance_at_least_0_08(session: Session, tmp_path: Path) -> None:
    stills = {name: _still(session, name, tmp_path) for name in MOODS}
    pairs = {(a, b): _distance(stills[a], stills[b]) for a, b in combinations(MOODS, 2)}
    (a, b), low = min(pairs.items(), key=lambda kv: kv[1])
    print(f"mood_pair_distance_min == {low:.3f} ({a}, {b}; {len(MOODS)} moods)")
    assert low >= MIN_DISTANCE


def test_moods_two_dial_variants_differ_from_base_and_each_other(
    session: Session, tmp_path: Path
) -> None:
    lows = []
    for name in MOODS:
        looks = variants(name)
        assert all(len(look) - 1 <= MAX_DIAL_LINES for look in looks)
        assert all(set(look) - {"name"} <= set(DIALS) for look in looks)
        base, one, two = (_still(session, t, tmp_path) for t in (name, *looks))
        dists = (_distance(base, one), _distance(base, two), _distance(one, two))
        lows.append((min(dists), name))
    low, name = min(lows)
    print(f"theme_variant_distance_min == {low:.3f} ({name}; {len(MOODS)} moods x 2 variants)")
    assert low >= MIN_DISTANCE
