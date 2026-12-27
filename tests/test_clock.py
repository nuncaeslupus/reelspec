"""The `clock` element, and a balloon's `voice`."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

HANDS = """() => [...document.querySelectorAll('[data-el=a] path')].slice(60)
    .map((n) => parseFloat(n.getAttribute('transform').slice(7)))"""


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((640, 360)) as s:
        yield s


def _load(session: Session, *els: Any) -> None:
    raw = {
        "version": 1,
        "title": "t",
        "scenes": [{"canvas": {"size": [640, 360], "elements": list(els)}}],
    }
    out = resolve(raw, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)


@pytest.mark.parametrize(
    ("more", "turned"),
    [({}, 0), ({"to": "9:15"}, 75), ({"to": "7:00"}, 1380), ({"to": "8:00", "turns": 1}, 1440)],
)
def test_the_hands_go_forward_to_the_time(session: Session, more: Any, turned: int) -> None:
    _load(session, {"id": "a", "type": "clock", "at": [0, 0, 300, 300], "time": "8:00", **more})
    for t, u in ((0, 0), (1, 0.5), (2, 1)):
        session.seek(t)
        now = 480 + turned * u
        hour, minute = session.page.evaluate(HANDS)
        assert hour == pytest.approx(now / 2 % 360, abs=0.01)
        assert minute == pytest.approx(now * 6 % 360, abs=0.1)


@pytest.mark.parametrize("time", ["24:00", "8", "8:60", "8:00\\n", 800])
def test_a_time_that_is_none_is_a_finding(time: Any) -> None:
    clock = {"type": "clock", "time": time, "at": [0, 0, 9, 9]}
    board = {"version": 1, "title": "t", "scenes": [{"canvas": {"elements": [clock]}}]}
    assert [f.code for f in validate(board)] == ["E-SCHEMA"]


@pytest.mark.parametrize("voice", ["thought", "shout", "whisper", "radio", "weak"])
@pytest.mark.parametrize("side", ["top", "left"])
def test_each_voice_has_its_line_and_a_way_to_the_target(
    session: Session, voice: str, side: str
) -> None:
    dot = {"id": "d", "type": "shape", "at": [400, 250, 20, 20]}
    said = {"id": "a", "type": "balloon", "text": "Hello there", "target": "d", "side": side}
    _load(session, dot, said | {"voice": voice})
    session.seek(1)
    d = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-el=a] path')].map((n) => n.getAttribute('d'))"
    )
    assert len(d) == 3 and d[0] and d[1]
    assert not re.search("NaN|undefined|Infinity", " ".join(d))
    box = session.page.evaluate(
        "() => { const b = document.querySelector('[data-el=a] path').getBoundingClientRect();"
        " return [b.right, b.bottom]; }"
    )
    reach, to = (box[1], 250) if side == "top" else (box[0], 400)
    assert to - 14 < reach <= to
