"""Effects (`elements_effects.py`, `runtime/elements/effects.js`): `particles`, `shine`,
`bang` and `countdown`.

Gate: `renders_with_different_frames == 0`: the same board gives the same frames on a fresh
page and in any seek order.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.elements_effects import KINDS
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (640, 360)
TIMES = (0.0, 0.4, 0.45, 1.3, 2.7)
SPOT = {"id": "spot", "type": "shape", "kind": "rect", "at": [280, 160, 80, 40]}


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session(SIZE) as session:
        yield session


def _load(page: Session, *elements: Any, tl: Any = (), dur: float | None = 4) -> Any:
    canvas = {"size": list(SIZE), "bg": "#20243a", "elements": list(elements), "timeline": list(tl)}
    scene: dict[str, Any] = {"canvas": canvas, "transition": "cut"}
    if dur is not None:
        scene["dur"] = dur
    out = resolve({"version": 1, "title": "Effects", "scenes": [scene]}, Path.cwd())
    assert out.ok, out.findings
    timeline.load(page, out.board)
    return out.board


def _shots(page: Session, times: Any) -> list[bytes]:
    out = []
    for t in times:
        page.seek(t)
        out.append(page.screenshot("png"))
    return out


def _seen(page: Session, t: float) -> list[list[float]]:
    """[middle x, middle y] of each particle drawn at t, in page px."""
    page.seek(t)
    found: list[list[float]] = page.page.evaluate(
        """() => [...document.querySelectorAll('[data-particle]')]
          .filter((n) => n.style.display !== 'none' && +n.style.opacity > 0)
          .map((n) => n.getBoundingClientRect())
          .map((r) => [r.x + r.width / 2, r.y + r.height / 2])"""
    )
    return found


BOARDS: dict[str, list[dict[str, Any]]] = {
    **{k: [{"type": "particles", "kind": k}] for k in KINDS},
    **{f"{k} from": [SPOT, {"type": "particles", "kind": k, "target": "spot"}] for k in KINDS},
    "rays": [{"type": "shine", "target": "spot"}, SPOT],
    "lines": [SPOT, {"type": "shine", "kind": "lines", "target": "spot"}],
    "bang": [{"type": "bang", "text": "Bang!", "id": "x", "at": [100, 60, 300, 200]}],
    **{
        f"countdown {k}": [{"type": "countdown", "kind": k, "from": 3, "at": [200, 60, 200, 200]}]
        for k in ("digits", "ring", "clock")
    },
}


@pytest.mark.parametrize("name", BOARDS)
def test_particles_same_seed_any_seek_order_same_frame(name: str, page: Session) -> None:
    tl = [{"at": 0.3, "target": "x", "action": "burst"}] if name == "bang" else []
    _load(page, *BOARDS[name], tl=tl)
    forward = _shots(page, TIMES)
    assert len(set(forward)) > 2, "it moves"
    assert _shots(page, reversed(TIMES)) == forward[::-1]
    _load(page, *BOARDS[name], tl=tl)  # loaded again
    assert _shots(page, TIMES[2:3]) == forward[2:3]


@pytest.mark.parametrize("kind", KINDS)
def test_another_seed_draws_other_particles(kind: str, page: Session) -> None:
    seen = []
    for seed in (0, 1):
        _load(page, {"type": "particles", "kind": kind, "seed": seed})
        seen.append(_seen(page, 1.0))
    assert seen[0] and seen[0] != seen[1]


def test_neighbour_seeds_and_pieces_are_spread_evenly(page: Session) -> None:
    """Snow fills the canvas: every quarter of its width and height gets its share."""
    for seed in range(4):
        _load(page, {"type": "particles", "kind": "snow", "count": 400, "seed": seed})
        spots = _seen(page, 1.0)
        for axis in (0, 1):
            size = SIZE[axis]
            inside = [p[axis] for p in spots if 0 <= p[axis] < size]
            shares = [sum(q * size / 4 <= v < (q + 1) * size / 4 for v in inside) for q in range(4)]
            assert min(shares) > len(inside) / 4 * 0.7, (seed, axis, shares)


def test_particles_go_once_or_go_on(page: Session) -> None:
    def count(t: float, **more: Any) -> int:
        _load(page, {"type": "particles", "count": 40, **more}, dur=20)
        return len(_seen(page, t))

    assert count(1.9, kind="confetti", start=2) == 0
    assert count(2.6, kind="confetti", start=2) > 0
    assert count(19, kind="confetti", start=2) == 0
    assert count(0, kind="snow") > 30, "snow is already falling"
    assert count(0.9, kind="snow", start=1) == 0
    assert 0 < count(1.5, kind="snow", start=1) < 25
    assert count(19, kind="snow") > 30
    assert count(19, kind="smoke", start=1, dur=2) == 0
    assert count(4.5, kind="sparks", start=1, dur=4) > 0
    assert count(7.5, kind="sparks", start=1, dur=4) == 0


def test_particles_come_out_of_their_target_and_go_their_angle(page: Session) -> None:
    for angle, axis, sign in ((0, 0, 1), (180, 0, -1), (-90, 1, -1)):
        spark = {"type": "particles", "kind": "sparks", "angle": angle, "spread": 0, "dur": 0}
        _load(page, SPOT, {**spark, "target": "spot", "speed": 0.5})
        start, later = _seen(page, 0.02), _seen(page, 0.3)
        assert all(250 <= x <= 390 and 130 <= y <= 230 for x, y in start)
        mean = [sum(p[axis] for p in s) / len(s) for s in (start, later)]
        assert (mean[1] - mean[0]) * sign > 30


@pytest.mark.parametrize("at", [[160, 90, 200, 100], ["25%", "25%", 200, 100]])
def test_an_area_keeps_its_particles(at: Any, page: Session) -> None:
    def clip(x: int, y: int, w: int, h: int) -> bytes:
        page.seek(1.0)
        return page.page.screenshot(clip={"x": x, "y": y, "width": w, "height": h})

    rest = [(0, 0, 158, 360), (362, 0, 278, 360), (0, 0, 640, 88), (0, 192, 640, 168)]
    corner = {**SPOT, "at": [600, 330, 20, 20]}
    _load(page, corner)
    empty, inside = [clip(*r) for r in rest], clip(160, 90, 200, 100)
    for kind in KINDS:
        _load(page, corner, {"type": "particles", "kind": kind, "count": 60, "at": at})
        assert [clip(*r) for r in rest] == empty, kind
        assert clip(160, 90, 200, 100) != inside, kind


def test_an_area_from_a_point_goes_to_the_far_corner(page: Session) -> None:
    _load(page, {"type": "particles", "kind": "snow", "count": 300, "at": [320, 180]})
    spots = [p for p in _seen(page, 1.0) if p[0] < 640 and p[1] < 360]
    assert max(x for x, _ in spots) > 600 and max(y for _, y in spots) > 330


@pytest.mark.parametrize("kind", ["confetti", "snow", "wind"])
def test_what_crosses_the_canvas_takes_an_angle_and_a_spread(kind: str, page: Session) -> None:
    def path(**more: Any) -> list[list[float]]:
        _load(page, {"type": "particles", "kind": kind, "seed": 2, **more})
        return _seen(page, 1.0)

    plain = path()
    assert path(angle=30) != plain
    assert path(spread=60) != plain
    if kind != "wind":
        _load(page, {"type": "particles", "kind": kind, "angle": 0, "count": 200})
        page.seek(1.0)
        moved = page.page.evaluate(
            "() => [...document.querySelectorAll('[data-particle]')].map((n) => n.style.display"
            " === 'none' ? null : n.getBoundingClientRect().x)"
        )
        page.seek(1.1)
        after = page.page.evaluate(
            "() => [...document.querySelectorAll('[data-particle]')].map((n) => n.style.display"
            " === 'none' ? null : n.getBoundingClientRect().x)"
        )
        gone = [b - a for a, b in zip(moved, after, strict=True) if a is not None and b is not None]
        assert sum(d > 0 for d in gone) > 0.9 * len(gone), "to the right"


PLAN = {
    "id": "plan",
    "type": "diagram",
    "at": [40, 20, 160, 320],
    "spec": {
        "kind": "flow",
        "nodes": [{"id": "app", "text": "App"}, {"id": "data", "text": "Data"}],
        "edges": [{"from": "app", "to": "data"}],
    },
}
GO = {"at": 0.5, "action": "animate", "dur": 0.5}
CARRIED: dict[str, tuple[list[dict[str, Any]], str, list[dict[str, Any]]]] = {
    "itself": ([SPOT], "spot", [{**GO, "target": "spot", "to": {"at": [480, 260]}}]),
    "resized": ([SPOT], "spot", [{**GO, "target": "spot", "to": {"size": [200, 120]}}]),
    "turned": ([SPOT], "spot", [{**GO, "target": "spot", "to": {"rotate": 50, "scale": 1.5}}]),
    "in a group": (
        [SPOT, {"id": "g", "type": "group", "items": ["spot"]}],
        "spot",
        [{**GO, "target": "g", "to": {"at": [60, 40]}}],
    ),
    "in a card": (
        [
            {"id": "c", "type": "card", "at": [40, 40, 300, 280]},
            {**SPOT, "in": "c", "at": [20, 20, 80, 40]},
        ],
        "spot",
        [{**GO, "target": "c", "to": {"at": [300, 60], "scale": 0.8}}],
    ),
    "a part": ([PLAN], "plan#data", [{**GO, "target": "plan", "to": {"scale": 0.5}}]),
    "a moved part": (
        [PLAN],
        "plan#data",
        [
            {**GO, "target": "plan", "to": {"at": [380, 20]}},
            {**GO, "target": "plan#data", "to": {"opacity": 0.5}},
        ],
    ),
    "under the camera": (
        [SPOT],
        "spot",
        [{**GO, "target": "camera", "action": "zoom-to", "to": "spot", "scale": 2}],
    ),
}


@pytest.mark.parametrize("name", CARRIED)
def test_a_shine_goes_where_its_target_goes(name: str, page: Session) -> None:
    elements, target, tl = CARRIED[name]
    shine = {"id": "ring", "type": "shine", "kind": "lines", "target": target, "count": 36}
    _load(page, shine, *elements, tl=tl)

    def boxes(t: float) -> tuple[list[float], list[float]]:
        page.seek(t)
        a, b = page.page.evaluate(
            """([id, part]) => {
              const all = (query) => {
                const found = [...document.querySelectorAll(query)];
                const r = found.map((n) => n.getBoundingClientRect());
                const low = (k) => Math.min(...r.map((b) => b[k]));
                const high = (k) => Math.max(...r.map((b) => b[k]));
                return [low('left'), low('top'), high('right'), high('bottom')];
              };
              return [all('[data-ray]'), all(part ? `[data-id="${part}"]` : `[data-el="${id}"]`)];
            }""",
            [target.split("#")[0], target.partition("#")[2]],
        )
        return a, b

    for t in (0.2, 0.75, 1.5):
        ring, box = boxes(t)
        middle = [[(b[0] + b[2]) / 2, (b[1] + b[3]) / 2] for b in (ring, box)]
        assert middle[0] == pytest.approx(middle[1], abs=6), t
        assert ring[2] - ring[0] > 30


def test_a_shine_on_what_the_camera_leaves_alone(page: Session) -> None:
    cap = {"id": "spot", "type": "footnote", "text": "A small note"}
    zoom = {"at": 0.5, "target": "camera", "action": "zoom-to", "to": [100, 80], "scale": 2}
    _load(page, {"type": "shine", "kind": "lines", "target": "spot", "count": 60}, cap, tl=[zoom])
    times = (0.2, 0.8, 1.5)
    forward = _shots(page, times)
    assert _shots(page, reversed(times)) == forward[::-1]
    where = """() => { const r = [...document.querySelectorAll('[data-ray]')]
      .map((n) => n.getBoundingClientRect());
      return (Math.min(...r.map((b) => b.top)) + Math.max(...r.map((b) => b.bottom))) / 2; }"""
    page.seek(1.5)
    note = page.page.evaluate(
        "() => { const r = document.querySelector('[data-el=spot]').getBoundingClientRect();"
        " return r.y + r.height / 2; }"
    )
    assert page.page.evaluate(where) == pytest.approx(note, abs=8)


def test_a_shine_comes_with_its_target(page: Session) -> None:
    pop = {"at": 1, "target": "spot", "action": "scale-in", "dur": 0.5}
    for kind in ("rays", "lines"):
        _load(page, {"type": "shine", "kind": kind, "target": "spot"}, SPOT, tl=[pop])
        before, after = _shots(page, (0.4, 0.9))
        assert before == after, "no light around what is not there yet"
        assert _shots(page, (2.0,))[0] != before


def test_a_bang_stays_after_its_burst_and_fits_its_text(page: Session) -> None:
    at = [100, 60, 300, 200]
    _load(page, {"type": "bang", "text": "Bang!", "at": at})
    still = _shots(page, [2.0])[0]
    burst = {"at": 0.5, "target": "x", "action": "burst"}
    _load(page, {"id": "x", "type": "bang", "text": "Bang!", "at": at}, tl=[burst])
    before, during, after = _shots(page, [0.3, 0.7, 2.0])
    assert after == still
    assert len({before, during, after}) == 3
    for text in ("Pow", "A rather long surprise!"):
        _load(page, {"type": "bang", "text": text, "at": at})
        page.seek(1.0)
        w = page.page.evaluate("document.querySelector('[data-bang-text]').offsetWidth")
        assert 60 < w <= 0.6 * 300 + 1


@pytest.mark.parametrize(
    ("more", "said"),
    [
        ({"from": 3}, {0: "3", 0.9: "3", 1.5: "2", 2.9: "1", 3.5: "0"}),
        ({"from": 3, "end": "GO!", "kind": "ring"}, {2.9: "1", 3.5: "GO!"}),
        ({"from": 3, "end": "GO!", "kind": "clock"}, {1: "", 3.5: "GO!"}),
        ({"from": 3, "start": 1}, {0.5: "3", 1.5: "3", 2.5: "2"}),
        ({"from": 90, "dur": 3}, {0: "1:30", 1: "1:00", 2: "0:30", 3.5: "0:00"}),
    ],
)
def test_a_countdown_says_the_seconds_left(more: Any, said: Any, page: Session) -> None:
    _load(page, {"type": "countdown", "at": [200, 60, 200, 200], **more})
    for t, text in said.items():
        page.seek(t)
        assert page.page.evaluate("document.querySelector('[data-count]').textContent") == text, t


def test_a_scene_lasts_as_long_as_its_countdown() -> None:
    from reelspec.canvas import anim

    def last(**more: Any) -> float:
        el = {"type": "countdown", "at": [0, 0, 100, 100], **more}
        return anim({"canvas": {"elements": [el]}})

    assert last(**{"from": 5}) == 5
    assert last(**{"from": 5, "start": 1}) == 6
    assert last(**{"from": 60, "dur": 4}) == 4


def test_bubbles_rise_and_the_light_under_water_moves(page: Session) -> None:
    sea = {"id": "l", "type": "light", "kind": "underwater", "at": [0, 0, 640, 360]}
    air = {"id": "b", "type": "particles", "kind": "bubbles", "count": 12, "seed": 3}
    _load(page, sea, air)
    where = """() => [...document.querySelectorAll('[data-el="b"] path')].map((n) =>
      n.style.display === 'none' ? null : +/ (-?[\\d.]+)/.exec(n.getAttribute('d'))[1])"""
    light = "() => document.querySelector('[data-el=\"l\"] canvas').toDataURL()"
    page.seek(1)
    a, dim = page.page.evaluate(where), page.page.evaluate(light)
    page.seek(1.3)
    b, lit = page.page.evaluate(where), page.page.evaluate(light)
    both = [(x, y) for x, y in zip(a, b, strict=True) if x is not None and y is not None]
    assert len(both) > 5 and sum(y < x for x, y in both) >= len(both) - 2
    assert dim != lit


@pytest.mark.parametrize("angle", [-90, 0, 90, 180])
def test_bubbles_cross_the_picture_whichever_way_they_go(page: Session, angle: int) -> None:
    _load(page, {"id": "b", "type": "particles", "kind": "bubbles", "count": 40, "angle": angle})
    page.seek(2)
    seen = page.page.evaluate("""() => [...document.querySelectorAll('[data-el="b"] path')]
      .map((n) => n.getBoundingClientRect())
      .filter((r) => r.width && r.right > 0 && r.left < 640
        && r.bottom > 0 && r.top < 360).length""")
    assert seen > 8
