"""`repeat`, `stagger`, lists of targets and the eases with a strength, on every action
(`timing.py`, drawn by `runtime/canvas.js` and `runtime/tween.js`).

Gate: `actions_without_repeat_or_stagger == 0`: every registered action takes a list of
targets with `stagger`, and `repeat`, unless `timing` lists it with the reason.
"""

import copy
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from old_frames import action_board, element_board, files_named, write_file

from reelspec import timeline, timing
from reelspec.actions import ACTIONS, Action
from reelspec.canvas import canvas_checks, entry_dur, resolve_at
from reelspec.elements import ELEMENTS
from reelspec.model import validate
from reelspec.plugins import Api, PluginError
from reelspec.resolve import resolve
from reelspec.runtime import Session

Json = dict[str, Any]
STAGGER = 0.2
LISTED = [n for n in ACTIONS if n not in timing.NO_STAGGER]
REPEATED = [n for n in ACTIONS if n not in timing.NO_REPEAT]
EASE = "([spec, xs]) => xs.map(reelspec.tween.ease(spec))"
NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e-?\d+)?")


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _faults(board: Json) -> list[tuple[str, str, str]]:
    return [(f.pointer, f.code, f.message) for f in [*validate(board), *canvas_checks(board)]]


def _load(session: Session, board: Json, base: Path = Path(".")) -> None:
    resolved = resolve(copy.deepcopy(board), base)
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


def _page(session: Session, t: float) -> tuple[str, list[float]]:
    """The scene as drawn at t: its markup, and the numbers in it apart."""
    session.seek(t)
    html: str = session.page.evaluate("document.querySelector('.canvas-stage').outerHTML")
    html = re.sub(r"(id=\"|url\(&quot;#|url\(#)[\w-]+", r"\1", html)  # ids count up at each load
    return NUMBER.sub("#", html), [float(n) for n in NUMBER.findall(html)]


def _same(a: tuple[str, list[float]], b: tuple[str, list[float]]) -> bool:
    return a[0] == b[0] and a[1] == pytest.approx(b[1], abs=5e-3)  # the browser rounds an rgba()


def _doubled(name: str) -> Json:
    """The action's own example on two targets: its target and a second one like it."""
    board = action_board(name, {**ACTIONS[name].example, "at": 1, "dur": 0.6})
    canvas = board["scenes"][0]["canvas"]
    target = canvas["timeline"][-1]["target"]
    first = next(e for e in canvas["elements"] if e["id"] == target)
    if first["type"] == "group":  # an item is in one group only
        canvas["elements"].append({**canvas["elements"][0], "id": "other"})
        first = {**first, "items": ["other"]}
    canvas["elements"].append({**first, "id": "twin"})
    if name == "type":  # a cursor types where it clicked
        canvas["timeline"].insert(0, {"at": 0.2, "target": "twin", "action": "click"})
    canvas["timeline"][-1]["target"] = [target, "twin"]
    return board


def element_example(name: str) -> Json:
    """The element's own example, placed as the frame comparison places it."""
    canvas = element_board(name, ELEMENTS[name].example)["scenes"][0]["canvas"]
    made: Json = canvas["elements"][-1]
    return made


def _small(*entries: Json, dur: float | None = 4, **canvas: Any) -> Json:
    shape = {"type": "shape", "kind": "rect", "fill": "accent"}
    elements = [{"id": i, **shape, "at": [200 * n, 100, 100, 80]} for n, i in enumerate("abc")]
    made = {"size": [1280, 720], "elements": elements, "timeline": list(entries), **canvas}
    scene = {"canvas": made} | ({"dur": dur} if dur else {})
    return {"version": 1, "title": "t", "scenes": [scene]}


def _transform(session: Session, eid: str, t: float) -> str:
    session.seek(t)
    out: str = session.page.evaluate(
        "(i) => document.querySelector(`[data-el='${i}']`).style.transform", eid
    )
    return out


# --- every action ----------------------------------------------------------------------------


def test_every_action_repeat_stagger_accepted_or_listed() -> None:
    refused = []
    for name in ACTIONS:
        if name in LISTED:
            board = _doubled(name)
            board["scenes"][0]["canvas"]["timeline"][-1]["stagger"] = STAGGER
            refused += [(name, *f) for f in _faults(board)]
        example = {**ACTIONS[name].example, "at": 1, "dur": 0.6, "repeat": 2}
        faults = _faults(action_board(name, example))
        if name in REPEATED:
            refused += [(name, *f) for f in faults]
        else:
            assert any(timing.NO_REPEAT[name] in message for _, _, message in faults), name
    print(f"actions_without_repeat_or_stagger = {len({r[0] for r in refused})}")
    assert refused == []
    assert set(timing.NO_REPEAT) | set(timing.NO_STAGGER) <= set(ACTIONS)
    assert all([*timing.NO_REPEAT.values(), *timing.NO_STAGGER.values()])


@pytest.mark.parametrize("name", LISTED)
def test_list_with_stagger_draws_as_one_entry_per_target(session: Session, name: str) -> None:
    listed, apart = _doubled(name), _doubled(name)
    listed["scenes"][0]["canvas"]["timeline"][-1]["stagger"] = STAGGER
    line = apart["scenes"][0]["canvas"]["timeline"]
    entry = line.pop()
    line += [{**entry, "target": t, "at": 1 + STAGGER * n} for n, t in enumerate(entry["target"])]
    drawn = []
    for board in (listed, apart):
        _load(session, board)
        drawn.append([_page(session, t) for t in (0.5, 1.1, 1.35, 1.7, 3)])
    assert all(_same(a, b) for a, b in zip(*drawn, strict=True))


@pytest.mark.parametrize("name", REPEATED)
def test_repeat_draws_each_pass_as_the_first(session: Session, name: str) -> None:
    once = {**ACTIONS[name].example, "at": 1, "dur": 0.6}
    if name == "pose":
        once["pose"] = "point"  # a waving hand goes on with the scene's time
    drawn = []
    for entry in (once, {**once, "repeat": 3}, {**once, "repeat": "loop"}):
        _load(session, action_board(name, entry))
        times = [1.25, 1.85, 2.45] if "repeat" in entry else [1.25]
        drawn.append([_page(session, t) for t in [*times, 2.9]])
    first, repeated, looped = drawn
    if name != "along":  # its trail and its place run over every pass
        assert all(_same(first[0], p) for p in [*repeated[:3], *looped[:3]])
    assert _same(first[-1], repeated[-1])  # and it ends as one play does


# --- seconds ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("more", "seconds"),
    [
        ({}, 0.5),
        ({"repeat": 3}, 1.5),
        ({"repeat": 3.0}, 1.5),
        ({"repeat": "loop"}, 0.5),
        ({"target": ["a", "b", "c"], "stagger": 0.2}, 0.9),
        ({"target": ["a", "b", "c"], "stagger": 0.2, "repeat": 2}, 1.4),
    ],
)
def test_entry_seconds_count_passes_and_waits(session: Session, more: Json, seconds: float) -> None:
    entry = {"at": 0, "target": "a", "action": "pulse", "dur": 0.5, **more}
    assert entry_dur(entry) == pytest.approx(seconds)
    after = {"at": "+1", "target": "a", "action": "fade-out", "dur": 0.4}
    assert resolve_at([entry, after])[1][0] == pytest.approx(seconds + 1)
    # the page counts the same seconds
    _load(session, _small(entry, after, dur=None))
    loaded = session.page.evaluate("(b) => reelspec.load(b).then((r) => r.scenes[0].anim)",
                                   _small(entry, after))  # fmt: skip
    assert loaded == pytest.approx(seconds + 1.4)


@pytest.mark.parametrize("repeat", [2, "loop"])
def test_cursor_travel_is_measured_over_one_pass(session: Session, repeat: Any) -> None:
    ptr = {"id": "p", "type": "cursor", "at": [100, 600]}
    go = {"at": 0.5, "target": "p", "action": "move", "to": [700, 600, 0, 0], "dur": 0.5}
    travels = []
    for more in ({}, {"repeat": repeat}):
        _load(session, _small(go | more, elements=[ptr]))
        travels.append(session.page.evaluate("reelspec.motion()")[0])
    once, again = travels
    assert once["px"] > 0 and again["px"] == pytest.approx(once["px"], rel=0.01)
    assert again["dur"] == once["dur"]


def test_list_of_template_fields_moves_to_the_generated_elements() -> None:
    glow = {"at": 0, "target": ["/steps/items/0", "/steps/items/1"], "action": "glow"}
    note = {"type": "footnote", "text": "n"}
    overlays = {"elements": [note], "timeline": [glow]}
    scene = {"steps": {"items": ["One", "Two"]}, "overlays": overlays, "dur": 4}
    resolved = resolve({"version": 1, "title": "t", "scenes": [scene]}, Path("."))
    assert resolved.ok and canvas_checks(resolved.board) == []


def test_loop_runs_to_the_scene_end_and_rests_whole(session: Session) -> None:
    board = _small({"at": 0, "target": "a", "action": "slide-in", "dur": 0.5, "repeat": "loop"})
    _load(session, board)
    assert _transform(session, "a", 3.1) == _transform(session, "a", 0.1)
    # text and boxes are measured with the loop at the end of a pass, not midway
    assert _transform(session, "a", 4).startswith("translate(0px, 0px)")
    assert timing.moves_on(board["scenes"][0])


def test_loop_scene_has_no_static_hold(session: Session) -> None:
    fade = {"at": 0, "target": "a", "action": "fade-in", "dur": 0.4}
    pulse = {"at": 0.5, "target": "a", "action": "pulse"}
    for more, still in (({}, True), ({"repeat": "loop"}, False)):
        board = _small(fade, pulse | more, dur=9)
        codes = [f.code for f in timeline.load(session, board).findings]
        assert ("W-STATIC-HOLD" in codes) is still


# --- what is refused -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("entry", "at", "part"),
    [
        ({"target": "a", "action": "set", "fill": "ink", "repeat": 2}, "repeat", "once"),
        ({"target": "a", "action": "pulse", "stagger": 0.2}, "stagger", "needs a list"),
        ({"target": ["a", "camera"], "action": "pulse"}, "target", "entry of its own"),
        ({"target": ["camera"], "action": "shake"}, "target", "entry of its own"),
        ({"target": ["a", "gone"], "action": "pulse"}, "target", "'gone' names nothing"),
        ({"target": ["a", "b"], "action": "count", "to": 3}, "action", "'a' does not accept"),
        ({"target": "camera", "action": "shake", "stagger": 1}, "stagger", "one camera"),
    ],
)
def test_misused_setting_names_the_field(entry: Json, at: str, part: str) -> None:
    found = _faults(_small({"at": 0, **entry}))
    assert len(found) == 1 or entry["action"] == "count"  # one for each target that refuses
    assert found[0][0].endswith(f"/timeline/0/{at}") and part in found[0][2]


@pytest.mark.parametrize("more", [{"repeat": 0}, {"repeat": 1.5}, {"stagger": -1}])
def test_bad_value_gives_e_schema(more: Json) -> None:
    board = _small({"at": 0, "target": ["a", "b"], "action": "pulse", **more})
    assert [f.code for f in validate(board)] == ["E-SCHEMA"]


def test_overlapping_list_entries_give_e_timeline() -> None:
    a = {"at": 0, "target": ["a", "b"], "action": "pulse", "dur": 1, "repeat": 2}
    b = {"at": 1.5, "target": ["b", "c"], "action": "pulse"}
    assert [f[1] for f in _faults(_small(a, b))] == ["E-TIMELINE"]


def test_staggered_target_is_free_once_its_own_share_ends() -> None:
    pulses = {"at": 0, "target": ["a", "b"], "action": "pulse", "dur": 0.5, "stagger": 2}
    again = {"action": "pulse", "dur": 0.5}
    assert _faults(_small(pulses, {"at": 1, "target": "a", **again})) == []
    assert [f[1] for f in _faults(_small(pulses, {"at": 2.2, "target": "b", **again}))] == [
        "E-TIMELINE"
    ]


def test_what_a_loop_drives_is_taken_to_the_scene_end() -> None:
    loop = {"at": 0, "target": "a", "action": "pulse", "repeat": "loop"}
    assert _faults(_small(loop, {"at": 3, "target": "a", "action": "fade-out"})) == []
    found = _faults(_small(loop, {"at": 3, "target": "a", "action": "pop-out"}))
    assert [f[1] for f in found] == ["E-TIMELINE"] and "repeat: n" in found[0][2]


def test_each_cursor_of_a_list_types_after_its_own_click() -> None:
    fields = [{"id": f"f{c}", "type": "search", "at": [0, 90 * n, 400, 60]}
              for n, c in enumerate("pq")]  # fmt: skip
    cursors = [{"id": c, "type": "cursor", "target": f"f{c}"} for c in "pq"]
    click = {"at": 0, "target": ["p", "q"], "action": "click", "stagger": 1}
    for wait, faults in ((1, 0), (0, 1)):  # q types before its click when both type at 0.5
        types = {"at": 0.5, "target": ["p", "q"], "action": "type", "text": "x", "stagger": wait}
        found = _faults(_small(click, types, elements=[*fields, *cursors]))
        assert ["'q' types before a click" in f[2] for f in found] == [True] * faults


def test_plugin_action_with_its_own_repeat_is_refused() -> None:
    params = {"type": "object", "properties": {"repeat": {"type": "integer"}}}
    with pytest.raises(PluginError, match="rename its param 'repeat'"):
        Api("mine").action(Action("spin", "Spins", params, 1.0))


# --- fields that a list shares ---------------------------------------------------------------


def test_set_on_a_list_keeps_stagger_out_of_the_fields(session: Session) -> None:
    board = _small({"at": 1, "target": ["a", "b"], "action": "set", "opacity": 0.5, "stagger": 1})
    assert _faults(board) == []
    _load(session, board)
    session.seek(1.5)
    shown = "(i) => document.querySelector(`[data-el='${i}']`).style.opacity"
    assert [session.page.evaluate(shown, i) for i in "ab"] == ["0.5", "1"]


def test_stream_on_a_list_lasts_as_long_as_its_longest_text() -> None:
    says = [{"id": i, "type": "agent-message", "text": "x" * n, "at": [0, 200 * k, 600, 100]}
            for k, (i, n) in enumerate({"p": 30, "q": 90}.items())]  # fmt: skip
    board = _small({"at": 0, "target": ["p", "q"], "action": "stream", "cps": 30}, elements=says)
    resolved = resolve(board, Path("."))
    assert resolved.board["scenes"][0]["canvas"]["timeline"][0]["dur"] == 3


def test_theme_stagger_fills_named_lists_only() -> None:
    board = _small({"at": 0, "target": ["a"], "action": "fade-in"}, dur=3)
    note = {"at": 0, "target": [10, 10, 50, 50], "action": "glow"}
    board["scenes"][0]["overlays"] = {
        "elements": [{"type": "footnote", "text": "n"}],
        "timeline": [note],
    }
    board["theme"] = {"motion": {"stagger": 0.2}}
    resolved = resolve(board, Path("."))
    scene = resolved.board["scenes"][0]
    assert scene["canvas"]["timeline"][0]["stagger"] == 0.2
    assert "stagger" not in scene["overlays"]["timeline"][0]
    assert canvas_checks(resolved.board) == []


# --- eases -----------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["bounce", "elastic", "spring"])
def test_ease_strength_sets_how_far_it_swings(session: Session, name: str) -> None:
    xs = [i / 5000 for i in range(5001)]
    swings = []
    for k in (0.2, 0.5, 0.8):
        ys = session.page.evaluate(EASE, [{name: k}, xs])
        assert ys[0] == pytest.approx(0, abs=1e-6) and ys[-1] == pytest.approx(1)
        first = next(i for i, y in enumerate(ys) if y >= 0.995)  # when it first arrives
        swings.append(max(abs(y - 1) for y in ys[first:]))
        assert swings[-1] == pytest.approx(k, abs=0.06)
        assert max(abs(b - a) for a, b in zip(ys, ys[1:], strict=False)) < 0.05  # no jump
    assert swings == sorted(swings)
    assert max(session.page.evaluate(EASE, ["bounce", xs])) <= 1


@pytest.mark.parametrize("ease", [{"bounce": 0}, {"bounce": 2}, {"soft": 0.5}, {}, "wobble"])
def test_bad_strength_gives_e_schema(ease: Any) -> None:
    board = _small({"at": 0, "target": "a", "action": "pulse", "ease": ease})
    assert "E-SCHEMA" in [f.code for f in validate(board)]


# particles: `dur` is how long they are let go, each on its own way; no motion to ease
TIMED = [
    n
    for n, e in ELEMENTS.items()
    if {"dur", "step"} & set(e.schema.get("properties", {})) and n != "particles"
]


def test_every_timed_element_has_ease() -> None:
    without = [n for n in TIMED if "ease" not in ELEMENTS[n].schema["properties"]]
    print(f"timed_elements_without_ease = {len(without)}")
    assert without == [] and len(TIMED) >= 12


@pytest.mark.parametrize("name", [n for n in TIMED if n not in ("chart", "flow", "diagram")])
def test_story_element_follows_its_ease(session: Session, tmp_path: Path, name: str) -> None:
    el = {"id": "x", **element_example(name), "start": 0.5, "dur": 1}
    for file in files_named(el):
        write_file(tmp_path / file)
    drawn = {}
    for ease in (None, "linear", "in", "steps(1)"):
        _load(session, _small(elements=[el | ({"ease": ease} if ease else {})]), tmp_path)
        drawn[ease] = [_page(session, t) for t in (0.62, 0.8, 1, 3.7)]
    for one, other in (("linear", "in"), ("in", "steps(1)")):
        assert not all(_same(a, b) for a, b in zip(drawn[one], drawn[other], strict=True))
    # every ease ends as the element always has
    assert all(_same(pages[-1], drawn[None][-1]) for pages in drawn.values())


def test_flow_entrances_take_ease(session: Session) -> None:
    flow = {"id": "p", "type": "flow", "nodes": [{"id": "in"}, {"id": "out"}], "edges": "auto",
            "reveal": "grow", "ease": {"bounce": 0.3}}  # fmt: skip
    resolved = resolve(_small(elements=[flow]), Path("."))
    line = resolved.board["scenes"][0]["canvas"]["timeline"]
    assert line and all(e["ease"] == {"bounce": 0.3} for e in line)


def test_timeline_dots_pop_when_the_line_reaches_them(session: Session) -> None:
    items = [{"title": t} for t in "abc"]
    el = {"id": "x", "type": "timeline", "items": items, "at": [40, 40, 1100, 300], "dur": 2,
          "ease": "in"}  # fmt: skip
    _load(session, _small(elements=[el]))
    dots = "[...document.querySelectorAll('[data-dot]')].map((d) => d.style.transform)"
    session.seek(1.5)  # cubic: the line is at 0.42, not yet at the middle dot
    assert session.page.evaluate(dots)[1] == "scale(0)"
    session.seek(1.7)
    assert session.page.evaluate(dots)[1] != "scale(0)"


def test_repeat_of_an_action_with_its_own_span_plays_whole_passes(session: Session) -> None:
    """A plugin action's `span(entry, dur)` is the length of one pass, not only of the entry."""
    session.page.evaluate("""() => reelspec.action('slow', { dur: 0.5, ease: 'linear',
      span: (e, d) => d * 2, apply(st, p) { st.opacity = p; } })""")
    entry = {"at": 0, "target": "a", "action": "slow", "repeat": 2}
    timeline.load(session, _small(entry))
    seen = []
    for t in (0.5, 0.75, 1.25, 1.5, 2.5):
        session.seek(t)
        seen.append(
            float(session.page.evaluate("document.querySelector('[data-el=a]').style.opacity"))
        )
    assert seen == pytest.approx([0.5, 0.75, 0.25, 0.5, 1])
