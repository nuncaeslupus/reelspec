"""Reading pace (v0.3): text revealed as it is read, capped holds, `W-STATIC-HOLD`.

`max_static_hold_s` is the longest run of identical frames (at the preset's fps) over every
`examples/clean/` board and the walkthrough, rendered with the default `pace: reveal`.
"""

import hashlib
import json
import os
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import pacing, timeline
from reelspec.render import page_board, pick_preset, run_checks
from reelspec.resolve import load_board
from reelspec.runtime import Session

ROOT = Path(__file__).resolve().parents[1]
CLEAN = sorted((ROOT / "examples" / "clean").glob("*.yaml"))
WALKTHROUGH = ROOT / "examples" / "walkthrough.yaml"
MAX_STATIC_S = 2.0


def _paced(board: dict[str, Any], pace: str | None) -> dict[str, Any]:
    if pace is None:
        return board
    return {**board, "defaults": {**board.get("defaults", {}), "pace": pace}}


def _loaded(path: Path, pace: str | None = None) -> tuple[Session, timeline.Timeline, int]:
    res = load_board(path)
    assert res.ok, res.findings
    board = _paced(res.board, pace)
    preset = pick_preset(board, None)
    session = Session(preset.size).__enter__()
    return session, timeline.load(session, page_board(board, preset)), preset.fps


def longest_static_s(path: Path, pace: str | None = None) -> float:
    """Seconds of the longest run of identical frames (frames x 1/fps) in `path`'s render."""
    session, tl, fps = _loaded(path, pace)
    try:
        last, run, best = "", 0, 0
        for i in range(int(tl.total * fps + 1e-9) + 1):
            session.seek(min(i / fps, tl.total))
            h = hashlib.sha256(session.screenshot("jpeg", 90)).hexdigest()
            run = run + 1 if h == last else 1
            best, last = max(best, run), h
        return best / fps
    finally:
        session.close()


def max_static_hold_s() -> float:
    return max(longest_static_s(p) for p in [*CLEAN, WALKTHROUGH])


@pytest.mark.parametrize("path", [*CLEAN, WALKTHROUGH], ids=lambda p: p.stem)
def test_reveal_clean_examples_have_no_long_static_hold(path: Path) -> None:
    static = longest_static_s(path)
    print(f"{path.stem}: static_hold_s={static:.3f}")
    assert static <= MAX_STATIC_S


def _total(path: Path, pace: str | None) -> float:
    session, tl, _ = _loaded(path, pace)
    session.close()
    return tl.total


@pytest.mark.parametrize("path", CLEAN, ids=lambda p: p.stem)
def test_reveal_total_length_within_10_percent(path: Path) -> None:
    reveal, hold = _total(path, None), _total(path, "hold")
    print(f"{path.stem}: reveal={reveal:.2f}s hold={hold:.2f}s")
    assert reveal <= hold * 1.10


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_pace_hold_matches_v02_frames() -> None:
    from test_v01_compat import FRAME_HASHES, held_frame_hashes

    key = "examples/clean/terminal-intro.yaml"
    baseline = json.loads(Path(os.environ.get("REELSPEC_V01_BASELINE", FRAME_HASHES)).read_text())
    assert held_frame_hashes(ROOT / key) == baseline[key]


def _board(*scenes: dict[str, Any], **header: Any) -> dict[str, Any]:
    return {"version": 1, "title": "t", "scenes": list(scenes), **header}


def _codes(tl: timeline.Timeline) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in tl.findings]


def test_static_hold_warning_on_fixed_dur() -> None:
    reveal = [pacing.Reveal(end=0.4, words=1, lines=1)]
    tl = timeline.compute(_board({"title": {"text": "hi"}, "dur": 8}), [0.9], reveal)
    assert _codes(tl) == [("W-STATIC-HOLD", "/scenes/0")]
    assert tl.findings[0].severity == "warning" and tl.findings[0].scene == 0
    held = _board({"title": {"text": "hi"}, "dur": 8}, defaults={"pace": "hold"})
    assert timeline.compute(held, [0.9], reveal).findings == []  # v0.2 timing, v0.2 findings
    assert timeline.compute(held, [0.9]).findings == []
    tl = timeline.compute(_board({"title": {"text": "hi"}}), [0.9], reveal)
    assert tl.findings == []


def test_reveal_dur_is_motion_plus_capped_hold() -> None:
    board = _board({"title": {"text": "a b"}}, {"title": {"text": "c"}, "pace": "hold"})
    reveals = [pacing.Reveal(end=3.0, words=10, lines=3), pacing.Reveal(end=0.5, words=1, lines=1)]
    tl = timeline.compute(board, [1.0, 1.0], reveals)
    assert tl.scenes[0].dur == pytest.approx(3.0 + 1.0 + 0.15 * 3)
    assert tl.scenes[1].dur == pytest.approx(1.0 + 60 / 180)  # scene pace: hold
    long = [pacing.Reveal(end=0.0, words=0, lines=40), reveals[1]]
    assert timeline.compute(board, [5.0, 1.0], long).scenes[0].dur == pytest.approx(5.0 + 2.0)
    held = _board({"title": {"text": "a b"}}, defaults={"hold": 0.5, "pace_wpm": 100})
    assert timeline.compute(held, [1.0], reveals[:1]).scenes[0].dur == pytest.approx(3.0 + 0.95)


def test_fixed_dur_keeps_reveal_and_warns_when_short() -> None:
    reveal = [pacing.Reveal(end=4.0, words=12, lines=2)]
    tl = timeline.compute(_board({"title": {"text": "x"}, "dur": 3}), [1.0], reveal)
    assert tl.scenes[0].dur == 3
    assert _codes(tl) == [("W-READING-TIME", "/scenes/0/dur")]


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _shot(session: Session, t: float) -> str:
    session.seek(t)
    return hashlib.sha256(session.screenshot("png")).hexdigest()


def test_page_reveals_words_in_turn(session: Session, tmp_path: Path) -> None:
    words = "one two three four five six seven eight"
    path = tmp_path / "b.json"
    path.write_text(json.dumps(_board({"title": {"text": "Head", "sub": words}})))
    board = load_board(path).board
    tl = timeline.load(session, board)
    reveals = session.reads()
    assert reveals[0]["words"] == 9 and reveals[0]["lines"] == 1
    sc = tl.scenes[0]
    assert sc.anim < reveals[0]["end"] < sc.dur
    frames = [_shot(session, t) for t in (1.3, 1.6, 1.9, reveals[0]["end"] + 0.05, sc.dur)]
    assert len(set(frames[:4])) == 4  # a word more each time
    assert frames[3] == frames[4]  # all shown, then held
    held = timeline.load(session, _paced(board, "hold"))
    assert held.scenes[0].dur == pytest.approx(sc.anim + 9 / 180 * 60)
    assert _shot(session, 1.3) == frames[3]  # hold: every word from the start


@pytest.mark.parametrize("mode", ["lines", "type"])
def test_reveal_modes_end_fully_shown(session: Session, tmp_path: Path, mode: str) -> None:
    path = tmp_path / "b.json"
    scene = {"title": {"text": "Head", "sub": "one two three four"}}
    path.write_text(json.dumps(_board(scene, defaults={"reveal": mode})))
    tl = timeline.load(session, load_board(path).board)
    end = max(session.reads()[0]["end"], tl.scenes[0].anim) + 0.01
    assert _shot(session, 0.9) != _shot(session, end)
    assert _shot(session, end) == _shot(session, tl.scenes[0].dur)


def test_profile_reveal_is_the_default_mode(session: Session, tmp_path: Path) -> None:
    """With no `defaults.reveal`, a theme's motion profile picks the mode (typewriter: type)."""
    scene = {"title": {"text": "Head", "sub": "one two three four five six"}}

    def mid(defaults: dict[str, Any]) -> tuple[str, float]:
        path = tmp_path / "b.json"
        theme = {"motion": {"profile": "typewriter"}}
        path.write_text(json.dumps(_board(scene, theme=theme, defaults=defaults)))
        timeline.load(session, load_board(path).board)
        end = session.reads()[0]["end"]
        return _shot(session, end - 0.3), end

    implied, typed, words = mid({}), mid({"reveal": "type"}), mid({"reveal": "words"})
    assert implied == typed
    assert implied[0] != words[0]


def test_canvas_text_reveals_unless_typed(session: Session, tmp_path: Path) -> None:
    elements = [
        {"id": "a", "type": "text", "text": "read me in turn", "at": [100, 100]},
        {"id": "b", "type": "text", "text": "typed", "at": [100, 300]},
    ]
    entries = [{"at": 0, "target": "b", "action": "typewriter"}]
    path = tmp_path / "b.json"
    path.write_text(json.dumps(_board({"canvas": {"elements": elements, "timeline": entries}})))
    timeline.load(session, load_board(path).board)
    assert session.reads()[0]["words"] == 4


LONG = "a caption long enough that its reveal ends after the scene's own animation does"
DUR_BOUND: dict[str, dict[str, Any]] = {
    "board": {
        "board": {
            "data": {
                "columns": ["todo", "done"],
                "steps": ["one", "two", "three"],
                "cards": [{"id": "a", "title": "Card", "stages": ["todo", "todo", "done"]}],
            },
            "caption": LONG,
        }
    },
    "window": {
        "window": {
            "items": [{"result": {"html": "<p>x</p>"}, "caption": f"{k} {LONG}"} for k in "abc"]
        }
    },
}


@pytest.mark.parametrize("name", DUR_BOUND)
def test_reveal_timed_under_the_shipped_dur(session: Session, tmp_path: Path, name: str) -> None:
    """Templates that time their text from `dur` (board, window) are read under the final dur."""
    path = tmp_path / "b.json"
    path.write_text(json.dumps(_board(DUR_BOUND[name])))
    board = load_board(path).board
    tl = timeline.load(session, board)
    final = [pacing.Reveal(r["end"], r["words"], r["lines"]) for r in session.reads()]
    assert final[0].end > tl.scenes[0].anim  # the reveal, not the animation, sets dur
    again = timeline.compute(board, [sc.anim for sc in tl.scenes], final)
    assert again.scenes[0].dur == pytest.approx(tl.scenes[0].dur)


REPLACED_TEXT = """() => {
  const el = document.body.appendChild(document.createElement('div'));
  const [kept, swapped] = ['kept words', 'swapped words'].map((text) => {
    const p = el.appendChild(document.createElement('p'));
    p.dataset.read = ''; p.textContent = text; return p;
  });
  // from 1 s the update writes the same text again: a new text node, the planned one detached
  const upd = (t) => { if (t >= 1) swapped.innerHTML = 'swapped words'; };
  const p = reelspec.reveal.plan({ scene: {}, el, dur: 2, anim: 0, upd }, { defaults: {} });
  el.remove();
  return p.blocks.map((b) => b.units.length);
}"""


def test_reveal_drops_blocks_whose_text_an_update_replaces(session: Session) -> None:
    timeline.load(session, _board({"title": {"text": "x"}}))
    assert session.page.evaluate(REPLACED_TEXT) == [2]  # the kept block only


def test_length_and_size_checks_use_the_revealed_total(session: Session, tmp_path: Path) -> None:
    path = tmp_path / "b.json"
    path.write_text(json.dumps(_board({"title": {"text": "x"}})))
    resolved = load_board(path)
    preset = pick_preset(resolved.board, None)
    tl = timeline.load(session, page_board(resolved.board, preset))
    assert not [f for f in run_checks(session, resolved, tl, preset) if f.code == "E-LENGTH"]
    tl.total = 10_000.0  # what the page shows, not the hold-timed board
    codes = {f.code for f in run_checks(session, resolved, tl, preset)}
    assert {"E-LENGTH", "E-SIZE-BUDGET"} <= codes


def test_hold_is_the_least_a_hold_scene_stays() -> None:
    scene = {"canvas": {"elements": [{"type": "text", "text": "Hi"}]}}
    board: dict[str, Any] = {"scenes": [scene], "defaults": {"pace": "hold"}}
    assert timeline.compute(board, [1.0]).scenes[0].dur < 1.5
    board["defaults"]["hold"] = 1.6
    assert timeline.compute(board, [1.0]).scenes[0].dur == pytest.approx(2.6)
