"""The self-timed explainer elements of issue #166: `run` (a line from start to goal whose
head pauses at each stop, with outcomes, detours, reroutes and ghosted ends), `sessions` (a
grid of statuses over time) and `edit-list` (a file's lines edited as a diff). Each times
itself, so a scene with no `dur` lasts until it ends, and `check` (no page) agrees.
"""

import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import canvas, timeline
from reelspec.canvas import canvas_checks
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
SPEED = 200.0
PART = "(p) => document.querySelector(`[data-el='r'] [data-part='${p}']`)"
HEAD = (
    f"() => {{ const h = ({PART})('head'); return ['cx', 'cy'].map((k) => +h.getAttribute(k)); }}"
)
SCALE = f"(p) => ({PART})(p).getAttribute('transform') || ''"
FILL = f"(p) => getComputedStyle(({PART})(p)).fill"


def _run(**fields: Any) -> dict[str, Any]:
    base = {"id": "r", "type": "run", "from": [100, 300], "to": [700, 300], "speed": SPEED}
    return base | fields


def _board(run: dict[str, Any]) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "elements": [run], "timeline": []}
    return {"version": 1, "title": "run", "scenes": [{"canvas": canvas}]}


def _load(session: Session, run: dict[str, Any]) -> timeline.Timeline:
    board = _board(run)
    assert canvas_checks(board) == []
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    return timeline.load(session, resolved.board)


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def test_run_schema_takes_outcomes_and_rejects_unknown() -> None:
    stop = {"label": "Read", "icon": "file", "outcome": "allow"}
    assert validate(_board(_run(stops=[stop]))) == []
    bad = validate(_board(_run(stops=[{**stop, "outcome": "maybe"}])))
    assert bad and bad[0].code == "E-SCHEMA"


def test_run_times_itself_and_pauses_at_stops(session: Session) -> None:
    # stops at 300 and 500; allow waits 0.8 s; legs of 200 px take 1 s at 200 px/s
    stops = [{"at": [300, 300], "outcome": "allow"}, {"at": [500, 300], "outcome": "allow"}]
    tl = _load(session, _run(start=0.5, stops=stops))
    end = 0.5 + 1 + 0.8 + 1 + 0.8 + 1 + 0.6
    assert tl.scenes[0].anim == pytest.approx(end, abs=0.01)
    session.seek(0.5 + 1 + 0.4)  # waiting at the first stop
    assert math.dist(session.page.evaluate(HEAD), (300, 300)) < 1
    session.seek(0.5 + 1 + 0.8 + 0.5)  # halfway along the second leg (eased: the midpoint)
    assert math.dist(session.page.evaluate(HEAD), (400, 300)) < 1
    session.seek(end)
    assert "scale(1)" in session.page.evaluate(SCALE, "badge0")


def test_run_block_ends_it_and_ask_lights_its_choice(session: Session) -> None:
    stops = [
        {"at": [300, 300], "outcome": "ask", "choice": "allow"},
        {"at": [500, 300], "outcome": "block"},
    ]
    tl = _load(session, _run(stops=stops))
    assert tl.scenes[0].anim == pytest.approx(1 + 1.6 + 1 + 1, abs=0.01)  # no last leg
    session.seek(1 + 1.2)
    assert session.page.evaluate(FILL, "allow") != session.page.evaluate(FILL, "deny")
    session.seek(tl.scenes[0].anim)
    assert math.dist(session.page.evaluate(HEAD), (500, 300)) < 1
    assert "scale(0)" not in session.page.evaluate(SCALE, "badge1")  # the shield shows


def test_run_prompt_labels_have_no_halo(session: Session) -> None:
    """A lit pill's white text would melt into a halo in the background colour (2026-12)."""
    _load(session, _run(stops=[{"label": "Edit", "outcome": "ask"}]))
    strokes = session.page.evaluate(
        "() => [...document.querySelectorAll(`[data-el='r'] text`)]"
        ".filter((e) => ['Allow', 'Deny'].includes(e.textContent))"
        ".map((e) => getComputedStyle(e).stroke)"
    )
    assert strokes == ["none", "none"]


def test_run_fail_reroutes_then_passes(session: Session) -> None:
    stop = {"at": [300, 300], "outcome": "fail", "reroute": [[100, 400], [300, 400]]}
    tl = _load(session, _run(stops=[stop]))
    # leg 1 s, fail 1 s, back 1 s, reroute 100+200+100 px = 2 s, pass 0.8 s, last leg 2 s
    assert tl.scenes[0].anim == pytest.approx(1 + 1 + 1 + 2 + 0.8 + 2 + 0.6, abs=0.01)
    session.seek(1 + 1 + 1 + 1)  # halfway through the reroute
    x, y = session.page.evaluate(HEAD)
    assert y == pytest.approx(400, abs=1)
    session.seek(tl.scenes[0].anim)
    assert "scale(0)" in session.page.evaluate(SCALE, "badge0")
    assert "scale(1)" in session.page.evaluate(SCALE, "pass0")


STATUS = "(i) => document.querySelectorAll(`[data-el='g'] [data-status]`)[i].dataset.status"
LABEL = "(i) => document.querySelectorAll(`[data-el='g'] [data-status]`)[i].firstChild.textContent"


def test_sessions_statuses_follow_events_and_slots_are_reused(session: Session) -> None:
    events = [
        {"at": 0.5, "slot": 0, "status": "running"},
        {"at": 1.0, "slot": 1, "status": "failed"},
        {"at": 2.0, "slot": 0, "status": "merged"},
        {"at": 3.0, "slot": 0, "status": "running", "label": "next"},
    ]
    grid = {"id": "g", "type": "sessions", "at": [100, 100, 600, 300], "slots": ["a", "b"]}
    canvas = {"size": list(SIZE), "elements": [grid | {"events": events}], "timeline": []}
    board = {"version": 1, "title": "grid", "scenes": [{"canvas": canvas}]}
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    tl = timeline.load(session, resolved.board)
    assert tl.scenes[0].anim == pytest.approx(3.3, abs=0.01)
    session.seek(0.2)
    assert session.page.evaluate(STATUS, 0) == "idle"
    session.seek(1.5)
    assert [session.page.evaluate(STATUS, i) for i in (0, 1)] == ["running", "failed"]
    session.seek(2.5)
    assert (session.page.evaluate(STATUS, 0), session.page.evaluate(LABEL, 0)) == ("merged", "a")
    session.seek(3.3)
    assert (session.page.evaluate(STATUS, 0), session.page.evaluate(LABEL, 0)) == (
        "running",
        "next",
    )


ROWS = (
    "() => [...document.querySelectorAll(`[data-el='d'] [data-h]`)]"
    ".map((r) => [r.textContent, +r.dataset.h])"
)


def test_edit_list_removes_rewords_and_adds_lines(session: Session) -> None:
    edits = [
        {"at": 0.5, "line": 0, "op": "remove"},
        {"at": 1.0, "line": 1, "op": "reword", "text": "B2"},
        {"at": 1.5, "line": 1, "op": "add", "text": "C"},
    ]
    doc = {"id": "d", "type": "edit-list", "at": [100, 100, 500, 300], "lines": ["A", "B"]}
    canvas = {"size": list(SIZE), "elements": [doc | {"edits": edits}], "timeline": []}
    board = {"version": 1, "title": "doc", "scenes": [{"canvas": canvas}]}
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    tl = timeline.load(session, resolved.board)
    assert tl.scenes[0].anim == pytest.approx(2.0, abs=0.01)
    session.seek(0.2)
    assert [h for _, h in session.page.evaluate(ROWS)] == [1, 1, 0]
    session.seek(2.0)
    rows = session.page.evaluate(ROWS)
    assert [h for _, h in rows] == [0, 1, 1]  # A closed up, C opened
    assert rows[1][0].endswith("B2") and rows[2][0] == "C"


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = [
    ROOT / "examples" / "explainers" / f"{n}.yaml" for n in ("run", "sessions", "edit-list")
]


def _timed(session: Session, board: dict[str, Any]) -> list[tuple[float, float]]:
    """(page anim, page-less anim) per scene."""
    resolved = resolve(board, ROOT)
    assert resolved.ok, resolved.findings
    tl = timeline.load(session, resolved.board)
    return [(s.anim, canvas.anim(sc)) for s, sc in zip(tl.scenes, board["scenes"], strict=True)]


def test_examples_time_the_same_with_and_without_the_page(session: Session) -> None:
    for path in EXAMPLES:
        for page, static in _timed(session, yaml.safe_load(path.read_text())):
            assert static == pytest.approx(page, abs=0.01), path.name


def test_run_paths_time_the_same_with_and_without_the_page(session: Session) -> None:
    stops = [
        {"outcome": "allow", "detour": [{"at": [200, 150]}, {"at": [300, 150], "beat": 0.2}]},
        {"at": [450, 400], "outcome": "fail", "reroute": [[300, 500]], "via": [[350, 300]]},
        {"outcome": "ask", "choice": "deny"},
    ]
    run = _run(stops=stops, route="elbow", ends=[{"at": [700, 100], "label": "x"}])
    for page, static in _timed(session, _board(run)):
        assert static == pytest.approx(page, abs=0.01)


def test_events_and_edits_that_name_nothing_are_e_target() -> None:
    grid = {"type": "sessions", "slots": 2, "events": [{"at": 1, "slot": 2, "status": "done"}]}
    doc = {"type": "edit-list", "lines": ["a"], "edits": [{"at": 1, "line": 1, "op": "strike"}]}
    canvas_ = {"size": list(SIZE), "elements": [grid, doc], "timeline": []}
    found = canvas_checks({"version": 1, "title": "x", "scenes": [{"canvas": canvas_}]})
    assert sorted(f.pointer for f in found if f.code == "E-TARGET") == [
        "/scenes/0/canvas/elements/0/events/0/slot",
        "/scenes/0/canvas/elements/1/edits/0/line",
    ]


def test_empty_point_lists_are_rejected() -> None:
    # run.js treats [] as given ([] is truthy) while `check` would not: the schema forbids it
    stop = {"outcome": "fail", "reroute": []}
    bad = validate(_board(_run(stops=[stop])))
    assert bad and bad[0].code == "E-SCHEMA"
