"""Story elements II (v0.7 R49; `elements_story.py`, `runtime/elements/story.js`): `quote`
(text reveal, author fades), `team` (staggered in, initials when no photo), `logo-wall`
(staggered or marquee), `feature-grid` (staggered in), `before-after` (the wipe handle moves
to `split`) and `cta` (button pulse).

Gate: `reverse_seek_diffs == 0`, frames seeked backwards equal frames seeked forwards on a
board that lays all six out in containers.
"""

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)  # canvas size too, so page px are design px
NEW = ("quote", "team", "logo-wall", "feature-grid", "before-after", "cta")
RECTS = (
    "(sel) => [...document.querySelectorAll(sel)].map((n) => n.getBoundingClientRect().toJSON())"
)
TEXTS = "(sel) => [...document.querySelectorAll(sel)].map((n) => n.textContent)"
PEOPLE = [
    {"name": "Ada Lovelace", "role": "Founder"},
    {"name": "Grace Hopper", "role": "CTO", "photo": "grace.png"},
    {"name": "cher", "role": "Design"},
    {"name": "Jean-Luc de la Mer", "role": "Ops"},
]
FEATURES = [
    {"icon": "zap", "title": "Fast", "text": "Renders in seconds"},
    {"icon": "lock", "title": "Safe", "text": "Files stay in the board's folder"},
    {"icon": "check", "title": "Checked", "text": "Every value validated first"},
]


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A board folder with plain pictures: a photo, two halves and three logos."""
    d = tmp_path_factory.mktemp("story_b")
    for name, colour, size in [
        ("grace.png", (180, 120, 90), (96, 96)),
        ("old.png", (90, 90, 90), (320, 200)),
        ("new.png", (40, 160, 220), (320, 200)),
        ("a.png", (200, 60, 60), (200, 80)),
        ("b.png", (60, 200, 60), (160, 80)),
        ("c.png", (60, 60, 200), (120, 80)),
    ]:
        Image.new("RGB", size, colour).save(d / name)
    (d / "page.html").write_text("<b>no picture</b>")
    return d


def _board(elements: list[Any], **canvas: Any) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "elements": elements, "timeline": [], **canvas}
    return {"version": 1, "title": "story", "scenes": [{"canvas": canvas, "dur": 4}]}


def _resolve(base: Path, elements: list[Any], **canvas: Any) -> Any:
    return resolve(_board(elements, **canvas), base, font_mode="offline")


def _load(session: Session, base: Path, elements: list[Any], **canvas: Any) -> None:
    out = _resolve(base, elements, **canvas)
    assert out.ok, out.findings
    assert [f for f in static_checks(out.board) if f.severity == "error"] == []
    timeline.load(session, out.board)


def _rects(session: Session, sel: str) -> list[dict[str, float]]:
    rects: list[dict[str, float]] = session.page.evaluate(RECTS, sel)
    return rects


def _texts(session: Session, sel: str) -> list[str]:
    texts: list[str] = session.page.evaluate(TEXTS, sel)
    return texts


def _opacity(session: Session, sel: str) -> list[float]:
    js = "(sel) => [...document.querySelectorAll(sel)].map((n) => +getComputedStyle(n).opacity)"
    values: list[float] = session.page.evaluate(js, sel)
    return values


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def test_team_initials_when_no_photo(session: Session, base: Path) -> None:
    team = {"type": "team", "id": "team", "at": [40, 120], "people": PEOPLE, "cols": 4}
    _load(session, base, [team])
    session.seek(0)
    assert _opacity(session, "[data-person]") == [0, 0, 0, 0]  # staggered in
    session.seek(3)
    assert _opacity(session, "[data-person]") == [1, 1, 1, 1]
    assert _texts(session, "[data-initials]") == ["AL", "C", "JM"]
    photos = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-person]')]"
        ".map((n) => !!n.querySelector('[data-photo] img'))"
    )
    assert photos == [False, True, False, False]
    names = _texts(session, "[data-person-name]")
    assert names == [p["name"] for p in PEOPLE]


def test_before_after_wipe_at_split(session: Session, base: Path) -> None:
    pics = {"type": "before-after", "id": "ba", "at": [80, 80, 640, 400], "before": "old.png",
            "after": {"src": "new.png", "fit": "contain", "focal": [0, 0]}, "split": 0.3,
            "labels": ["Before", "After"], "dur": 1}  # fmt: skip
    _load(session, base, [pics])
    box = _rects(session, '[data-el="ba"]')[0]

    def handle_x() -> float:
        r = _rects(session, '[data-el="ba"] [data-wipe-handle]')[0]
        return r["x"] + r["width"] / 2

    session.seek(0)
    assert abs(handle_x() - (box["x"] + box["width"])) <= 1  # all "before" at first
    session.seek(0.5)
    mid = handle_x()
    assert box["x"] + 0.3 * box["width"] + 1 < mid < box["x"] + box["width"] - 1
    session.seek(1)
    assert abs(handle_x() - (box["x"] + 0.3 * box["width"])) <= 1
    session.seek(3)
    assert abs(handle_x() - (box["x"] + 0.3 * box["width"])) <= 1
    clip = session.page.evaluate(
        '() => document.querySelector(\'[data-el="ba"] [data-wipe="after"]\').style.clipPath'
    )
    assert clip == "inset(0px 0px 0px 30%)"
    assert _texts(session, '[data-el="ba"] [data-wipe-label]') == ["Before", "After"]


def test_before_after_wipes_elements_named_by_id(session: Session, base: Path) -> None:
    old = {"type": "shape", "id": "old", "at": [80, 80, 640, 400], "fill": "dim"}
    new = {"type": "shape", "id": "new", "at": [80, 80, 640, 400], "fill": "accent"}
    ba = {"type": "before-after", "id": "ba", "at": [80, 80, 640, 400], "before": {"id": "old"},
          "after": {"id": "new"}, "split": 0.5, "dur": 1}  # fmt: skip
    _load(session, base, [old, new, ba])
    mask = '(id) => getComputedStyle(document.querySelector(`[data-el="${id}"]`)).maskImage'
    session.seek(3)
    before, after = session.page.evaluate(mask, "old"), session.page.evaluate(mask, "new")
    assert "320px" in before and "320px" in after and before != after


def test_story_b_moves_with_t(session: Session, base: Path) -> None:
    quote = {"type": "quote", "id": "q", "at": [40, 40], "text": "It just works, every time.",
             "author": "Ada Lovelace", "role": "Founder", "avatar": "grace.png",
             "dur": 1}  # fmt: skip
    logos = {"type": "logo-wall", "id": "lw", "at": [40, 400, 1200, 140],
             "logos": ["a.png", "b.png", "c.png"], "marquee": True, "speed": 100}  # fmt: skip
    cta = {"type": "cta", "id": "cta", "at": [700, 40], "text": "Try it today",
           "button": "Get started", "url": "example.com/start", "start": 0.2}  # fmt: skip
    _load(session, base, [quote, logos, cta])
    session.seek(0)
    words = _opacity(session, "[data-quote-word]")
    assert len(words) == 5 and max(words) == 0
    assert _opacity(session, "[data-quote-author]") == [0]
    session.seek(0.5)
    words = _opacity(session, "[data-quote-word]")
    assert words[0] == 1 and words[-1] == 0  # revealed word by word
    session.seek(2)
    assert _opacity(session, "[data-quote-word]") == [1] * 5
    assert _opacity(session, "[data-quote-author]") == [1]
    assert _texts(session, "[data-cta-url]") == ["example.com/start"]
    track = '[data-el="lw"] [data-marquee]'
    session.seek(1)
    x1 = _rects(session, track)[0]["x"]
    session.seek(1.5)
    assert _rects(session, track)[0]["x"] == pytest.approx(x1 - 50, abs=1)  # speed px/s left
    session.seek(2.6)
    b1 = _rects(session, "[data-cta-button]")[0]["width"]
    session.seek(2.75)
    assert _rects(session, "[data-cta-button]")[0]["width"] != b1  # pulses


def test_story_b_reverse_seek_equal(session: Session, base: Path) -> None:
    top = {"type": "row", "id": "top", "items": [
        {"type": "quote", "id": "q", "text": "We shipped in a week.", "author": "Ada Lovelace",
         "role": "Founder", "avatar": "grace.png", "dur": 1.2},
        {"type": "cta", "id": "cta", "text": "Start free", "button": "Sign up",
         "url": "example.com", "start": 0.4},
        {"type": "before-after", "id": "ba", "before": "old.png", "after": "new.png",
         "split": 0.4, "start": 0.2, "dur": 1.5},
    ]}  # fmt: skip
    mid = {"type": "grid", "id": "mid", "cols": 2, "items": [
        {"type": "team", "id": "team", "people": PEOPLE, "cols": 4, "start": 0.3},
        {"type": "feature-grid", "id": "fg", "items": FEATURES, "cols": 3, "start": 0.5},
    ]}  # fmt: skip
    wall = {"type": "logo-wall", "id": "lw", "logos": ["a.png", "b.png", "c.png"],
            "marquee": True}  # fmt: skip
    _load(session, base, [top, mid, wall], layout="stack")
    times = [round(0.1 * i, 2) for i in range(36)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 25
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0


def _codes(out: Any) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in out.findings if f.severity == "error"]


def test_story_b_refuses_bad_values_in_python(base: Path) -> None:
    el = "/scenes/0/canvas/elements/0"
    html = {"type": "quote", "text": "x", "avatar": "page.html"}
    assert ("E-SCHEMA", f"{el}/avatar") in _codes(_resolve(base, [html]))
    missing = {"type": "team", "people": [{"name": "A", "photo": "nope.png"}]}
    assert ("E-ASSET", f"{el}/people/0/photo") in _codes(_resolve(base, [missing]))
    outside = {"type": "logo-wall", "logos": ["../x.png"]}
    assert ("E-ASSET", f"{el}/logos/0") in _codes(_resolve(base, [outside]))
    unknown = {"type": "before-after", "before": {"id": "nope"}, "after": "new.png"}
    assert ("E-SCHEMA", f"{el}/before/id") in _codes(_resolve(base, [unknown]))
    icon = {"type": "feature-grid", "items": [{"icon": "no-such-icon", "title": "x"}]}
    assert _codes(_resolve(base, [icon]))
    split = {"type": "before-after", "before": "old.png", "after": "new.png", "split": 1.5}
    assert ("E-SCHEMA", f"{el}/split") in _codes(_resolve(base, [split]))
    raw = {"type": "cta", "text": "x", "button": "y", "color": "red"}  # no colour fields
    assert _codes(_resolve(base, [raw]))


def test_story_b_registered_with_measure_and_style_keys() -> None:
    for name in NEW:
        entry = ELEMENTS[name]
        assert entry.measure is not None and entry.style_keys, name
        w, h = entry.measure(entry.example)
        assert w > 0 and h > 0, name
    team = ELEMENTS["team"].measure
    assert team is not None
    wide, tall = team({"people": PEOPLE, "cols": 4}), team({"people": PEOPLE, "cols": 1})
    assert wide[0] > tall[0] and tall[1] > wide[1]
