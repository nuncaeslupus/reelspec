"""What the video styles trial found (evals/video-styles/verdict.md)."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import canvas, timeline
from reelspec.checks.browser import browser_checks
from reelspec.cli import main, print_findings
from reelspec.elements_run import self_span
from reelspec.model import Finding
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
NOTE = {"id": "n", "type": "text", "text": "A note", "size": 40}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(elements: list[Any]) -> Any:
    scene = {"canvas": {"size": list(SIZE), "elements": elements}, "dur": 6}
    data = {"version": 1, "title": "t", "preset": "youtube", "scenes": [scene]}
    got = resolve(data, Path("."))
    assert got.ok, got.findings
    return got.board


def _found(session: Session, elements: list[Any], code: str) -> list[str]:
    timeline.load(session, _board(elements))
    return [
        f.message for f in browser_checks(session.measure(), preset("youtube")) if f.code == code
    ]


def test_each_finding_is_printed_once(capsys: pytest.CaptureFixture[str]) -> None:
    same = [Finding("/scenes/0", "E-X", "error", "bad", scene=0, locale=x) for x in ("en", "es")]
    print_findings([*same, Finding("/scenes/1", "E-X", "error", "bad")], False, seconds=19.04)
    assert capsys.readouterr().err.splitlines() == [
        "length: 19.0 s", "error E-X /scenes/0: bad", "error E-X /scenes/1: bad",
    ]  # fmt: skip


def test_check_tells_the_length(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    title = {"title": {"text": "Hi"}, "dur": 4}
    path = tmp_path / "b.yaml"
    path.write_text(yaml.safe_dump({"version": 1, "title": "t", "scenes": [title, title]}))
    main(["check", str(path)])
    length = capsys.readouterr().err.split("length: ")[1]
    assert 7 < float(length.split()[0]) < 8  # they overlap


def test_an_entry_that_ends_late_is_named() -> None:
    fade = {"at": 1, "target": "n", "action": "fade-in", "dur": 2}
    scene = {"canvas": {"elements": [NOTE], "timeline": [fade]}, "dur": 2}
    found = canvas.canvas_checks({"scenes": [scene]})
    assert [f.message for f in found if f.code == "E-TIMELINE"] == [
        "entry ends at 3 s (fade-in of 'n'), after the scene's dur 2 s"
    ]


def test_a_list_too_narrow_is_not_told_to_grow_taller(session: Session) -> None:
    rows = {
        "type": "list",
        "items": ["A row of text that is far too long"],
        "at": [80, 80, 200, 96],
    }
    (msg,) = _found(session, [rows], "E-OVERFLOW")
    assert "of the width" in msg and "make the box wider" in msg and "48" not in msg


CHART = {"id": "c", "type": "chart", "kind": "line", "data": [82, 40, 4, 60], "highlight": "min",
         "at": [80, 160, 1000, 480]}  # fmt: skip
BORDER = {"id": "b", "type": "shape", "kind": "rect", "at": [100, 100, 400, 100], "fill": "none",
          "stroke": "accent"}  # fmt: skip
PHONE = {"id": "p", "type": "frame-device", "at": [800, 60, 280, 560]}
CALL = {"type": "callout", "text": "The least of them", "target": "c#highlight", "side": "top"}
WIN = {"id": "w", "type": "frame-window", "title": "App", "at": [80, 200, 800, 400]}
CUT = {**BORDER, "in": "w", "at": [20, -100, 300, 300]}
WRAP = {**NOTE, "text": "A long line of words that has to wrap here", "at": [60, 80, 500, 160]}
PILL = {"type": "shape", "kind": "rect", "at": [110, 165, 320, 70], "fill": "#223355"}


@pytest.mark.parametrize(
    ("elements", "says"),
    [
        ([BORDER, {**NOTE, "at": [120, 170, 300, 60]}], "the border of 'b' runs through"),
        ([BORDER, {**NOTE, "at": [120, 120, 300, 60]}], None),  # inside it
        (
            [{**BORDER, "at": [100, 195, 400, 4]}, {**NOTE, "at": [120, 170, 300, 60]}],
            None,
        ),  # a rule
        ([CHART, {**NOTE, "at": [300, 330, 300, 60]}], "the line of 'c' runs through"),
        ([CHART, {**NOTE, "at": [500, 180, 200, 60]}], None),  # over the plot, off its line
        ([CHART, CALL], None),  # its own label hides the line
        ([BORDER, PILL, {**NOTE, "at": [120, 170, 300, 60]}], None),
        ([{**BORDER, "stroke": "transparent"}, {**NOTE, "at": [120, 170, 300, 60]}], None),
        ([WIN, CUT, {**NOTE, "at": [120, 120, 300, 60]}], None),  # its window cuts it off
        ([WRAP, {**BORDER, "at": [470, 142, 300, 300]}], None),  # beside the short last line
        ([WRAP, {**BORDER, "at": [150, 142, 600, 300]}], "the border of 'b' runs through"),
        ([PHONE, {**NOTE, "in": "p", "at": [80, 6, 180, 50]}], "the camera of 'p' runs through"),
        ([PHONE, {**NOTE, "in": "p", "at": [40, 60, 180, 50]}], None),
    ],
)
def test_text_that_something_drawn_runs_through(
    session: Session, elements: list[Any], says: str | None
) -> None:
    found = _found(session, elements, "W-OVERLAP")
    assert (len(found) == 1 and says in found[0]) if says else found == []


def test_text_beside_a_turned_border_is_clear(session: Session) -> None:
    box = {**BORDER, "at": [400, 200, 300, 300]}
    board = _board([box, {**NOTE, "text": "Hi there", "size": 30, "at": [340, 183, 160, 40]}])
    turn = {"at": 0.2, "target": "b", "action": "animate", "to": {"rotate": 45}, "dur": 0.4}
    for timed, count in (([], 1), ([turn], 0)):
        board["scenes"][0]["canvas"]["timeline"] = timed
        timeline.load(session, board)
        found = browser_checks(session.measure(), preset("youtube"))
        assert len([f for f in found if f.code == "W-OVERLAP"]) == count


BOX = """(s) => {
  const r = document.querySelector(s).getBoundingClientRect();
  return [r.width, r.height];
}"""


def test_a_list_and_a_callout_take_a_text_size(session: Session) -> None:
    def rows(**more: Any) -> list[Any]:
        return [{"type": "list", "items": ["Eggs"], "at": [80, 80, 600, 200], **more}]

    timeline.load(session, _board(rows()))
    small = session.page.evaluate(BOX, "[data-row]")[1]
    timeline.load(session, _board(rows(size=34)))
    assert session.page.evaluate(BOX, "[data-row]")[1] == pytest.approx(2 * small)
    call = {"id": "k", "type": "callout", "text": "Look", "target": [600, 400], "size": 44}
    timeline.load(session, _board([call]))
    big = "[...document.querySelectorAll('div')].filter((e) => e.textContent === 'Look').pop()"
    assert session.page.evaluate(f"getComputedStyle({big}).fontSize") == "44px"


@pytest.mark.parametrize("kind", ["line", "column", "bar"])
def test_an_arrow_points_at_one_value_of_a_chart(session: Session, kind: str) -> None:
    chart = {**CHART, "kind": kind, "reveal": "rise"}
    for target, i in (("c#highlight", 2), ("c#0", 0)):
        ring = {"id": "h", "type": "highlight", "target": target, "pad": 0}
        timeline.load(session, _board([chart, ring]))
        session.seek(5)
        plot = session.page.evaluate(
            "() => { const r = document.querySelector('[data-plot]').getBoundingClientRect();"
            " return [r.x, r.y, r.width, r.height]; }"
        )
        x, y, w, h = next(m["frozen"] for m in session.measure() if m.get("element") == "h")
        along, value = (i + 0.5) / 4 if kind != "line" else i / 3, [82, 40, 4, 60][i] / 100
        want = (
            (plot[0] + plot[2] * value, plot[1] + plot[3] * along)
            if kind == "bar"
            else (plot[0] + plot[2] * along, plot[1] + plot[3] * (1 - value))
        )
        assert (x + w / 2, y + h / 2) == pytest.approx(want, abs=1.5)


def test_a_chart_value_that_is_not_there_is_no_target() -> None:
    arrow = {"type": "arrow", "from": [0, 0], "to": "c#9"}
    found = canvas.canvas_checks(
        {"scenes": [{"canvas": {"size": list(SIZE), "elements": [CHART, arrow]}}]}
    )
    assert [f.code for f in found] == ["E-TARGET"]


def test_a_terminal_types_its_commands(session: Session) -> None:
    lines = ["$ tidyup", "Moved 214 files", "$ tidyup --undo", "", "$ 👋👋"]
    el = {"type": "frame-terminal", "lines": lines, "cps": 10, "start": 0.5}
    board = _board([el])
    assert session.anims(board) == [pytest.approx(self_span(el))]
    timeline.load(session, board)
    shown = (
        "() => [...document.querySelectorAll('span')].filter((e) => e.nextSibling"
        " && getComputedStyle(e).visibility === 'visible')"
        ".map((e) => e.textContent).filter(Boolean)"
    )
    seen = []
    for t in (0.2, 0.85, 1.6, 4.1, 0.85):
        session.seek(t)
        seen.append(session.page.evaluate(shown))
    part = ["tid"]
    assert seen == [[], part, ["tidyup", "Moved 214 files"],
                    ["tidyup", "Moved 214 files", "tidyup --undo", "\u200b"], part]  # fmt: skip


def test_an_empty_line_of_a_still_terminal_takes_no_room(session: Session) -> None:
    """As it always did: old boards keep their frames."""
    tops = []
    for lines in (["one", "two"], ["one", "", "two"]):
        timeline.load(session, _board([{"type": "frame-terminal", "lines": lines}]))
        last = "[...document.querySelectorAll('span')].filter((e) => e.textContent === 'two').pop()"
        tops.append(session.page.evaluate(f"{last}.getBoundingClientRect().top"))
    assert tops[0] == tops[1]


def test_a_wiped_border_runs_through_nothing(session: Session) -> None:
    board = _board([BORDER, {**NOTE, "at": [120, 170, 300, 60]}])
    out = {"at": 0.5, "target": "b", "action": "wipe-out", "dur": 0.4}
    board["scenes"][0]["canvas"]["timeline"] = [out]
    timeline.load(session, board)
    found = browser_checks(session.measure(), preset("youtube"))
    assert not [f for f in found if f.code == "W-OVERLAP"]
