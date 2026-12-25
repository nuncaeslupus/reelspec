"""How a `text` looks: `spacing`, `leading`, `outline`, `shadow`, and `words` with their own
colour or weight, as drawn, as `check` measures them and under the actions that redraw text."""

import io
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.checks.browser import browser_checks
from reelspec.model import validate
from reelspec.presets import of_board
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
TEXT = {"id": "x", "type": "text", "text": "Every word counts", "size": 60, "color": "#ffffff"}
NODE = "document.querySelector(`[data-el='x']`)"
WORDS = f"() => [...{NODE}.querySelectorAll('[data-word]')].map((n) => n.textContent)"


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(*tl: dict[str, Any], **look: Any) -> dict[str, Any]:
    text = {"at": [100, 200], **TEXT, **look}
    entries = [{"target": "x", **e} for e in tl]
    canvas = {"size": list(SIZE), "bg": "#203060", "elements": [text], "timeline": entries}
    board = {"version": 1, "title": "text", "defaults": {"pace": "hold"}}
    return {**board, "scenes": [{"canvas": canvas, "dur": 6}]}


def _load(session: Session, *tl: dict[str, Any], **look: Any) -> Any:
    board = _board(*tl, **look)
    found = validate(board) or canvas_checks(board)
    assert found == [], found
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)
    return resolved.board


def _found(session: Session, **look: Any) -> list[tuple[str, str]]:
    board = _load(session, **look)
    preset = of_board(board)
    assert preset
    measures = session.page.evaluate("() => window.reelspec.measure()")
    found = browser_checks(measures, preset)
    return [(f.code, f.pointer.removeprefix("/scenes/0/canvas/elements/0")) for f in found]


def _size(session: Session, **look: Any) -> tuple[float, float]:
    _load(session, **look)
    session.seek(1)
    w, h = session.page.evaluate(f"() => [{NODE}.offsetWidth, {NODE}.offsetHeight]")
    return w, h


def _colours(session: Session, t: float = 1) -> set[tuple[int, ...]]:
    session.seek(t)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    return {c for n, c in img.getcolors(SIZE[0] * SIZE[1]) or [] if n > 40}  # type: ignore[misc]


def test_spacing_adds_its_px_to_each_letter(session: Session) -> None:
    plain, wide = _size(session), _size(session, spacing=10)
    assert wide[0] - plain[0] == pytest.approx(10 * len(TEXT["text"]), abs=1)  # type: ignore[arg-type]
    assert wide[1] == plain[1]


def test_leading_sets_the_height_of_a_line(session: Session) -> None:
    lines = {"text": "one\ntwo\nthree"}
    assert _size(session, **lines)[1] == 3 * 60 * 1.25
    assert _size(session, **lines, leading=2)[1] == 3 * 60 * 2


BOX = {"at": [100, 200, 560, 80]}  # the plain text fits it


def test_wide_spacing_overflow_is_reported(session: Session) -> None:
    assert _found(session, **BOX) == []
    assert ("E-OVERFLOW", "/text") in _found(session, **BOX, spacing=20)


def test_leading_overflow_is_reported(session: Session) -> None:
    assert ("E-OVERFLOW", "/text") in _found(session, **BOX, leading=2.5)


def test_heavy_words_overflow_is_reported(session: Session) -> None:
    box = {"at": [100, 200, 525, 80], "weight": 100, "text": "Everywordcounts"}
    heavy = {"words": {"Everywordcounts": {"weight": 900}}}
    width = _size(session, weight=100, text="Everywordcounts")[0]
    box["at"] = [100, 200, width + 4, 80]
    assert _found(session, **box) == []
    assert ("E-OVERFLOW", "/text") in _found(session, **box, **heavy)


def test_each_word_has_its_own_contrast(session: Session) -> None:
    dark = {"words": {"word": {"color": "#26366a"}, "counts": {"color": "#ffd23f"}}}
    assert _found(session, **dark) == [("W-CONTRAST", "/words/word")]


def test_outline_counts_as_what_the_text_stands_on(session: Session) -> None:
    dark = {"color": "#26366a"}
    assert _found(session, **dark) == [("W-CONTRAST", "/text")]
    assert _found(session, **dark, outline={"width": 6, "color": "#ffffff"}) == []
    assert _found(session, outline={"width": 6, "color": "#ffffff"}) == [("W-CONTRAST", "/text")]


def test_outline_counts_in_what_the_text_paints(session: Session) -> None:
    edge = {"at": [30, 200]}
    ink = "() => window.reelspec.measure().find((m) => m.ink).ink"
    _load(session, **edge)
    x, y, w, h = session.page.evaluate(ink)
    _load(session, **edge, outline={"width": 10})
    assert session.page.evaluate(ink) == pytest.approx([x - 10, y - 10, w + 20, h + 20], abs=0.6)


def test_words_take_colour_and_weight(session: Session) -> None:
    words = {"word": {"color": "#ffd23f", "weight": 900}, "Every": {"color": "accent"}}
    _load(session, words=words)
    assert session.page.evaluate(WORDS) == ["Every", "word"]
    assert {(255, 210, 63), (255, 255, 255)} <= _colours(session)


@pytest.mark.parametrize(
    ("text", "words", "drawn"),
    [
        ("art of the start", ["art"], ["art"]),  # not inside `start`
        ("a big idea, a big deal", ["big", "big idea"], ["big idea", "big"]),  # the longest wins
        ("100% (free) C++", ["100%", "(free)", "C++"], ["100%", "(free)", "C++"]),
        ("¡Mañana, año!", ["año", "Mañana"], ["Mañana", "año"]),
        ("東京で動画を作る", ["動画"], ["動画"]),  # no spaces between words
        ("用AI做视频", ["AI"], ["AI"]),
        ("価格は100円です", ["100"], ["100"]),
        ("ﾃﾞｰﾀAI", ["AI"], ["AI"]),
        ("データー、data-driven", ["データ", "data"], ["データ", "data"]),
    ],
)
def test_words_are_found_whole(
    session: Session, text: str, words: list[str], drawn: list[str]
) -> None:
    _load(session, text=text, words={w: {"color": "accent"} for w in words})
    assert session.page.evaluate(WORDS) == drawn


@pytest.mark.parametrize("word", ["Word", "count", "missing"])
def test_word_that_is_not_in_the_text_is_an_error(word: str) -> None:
    found = canvas_checks(_board(words={word: {"weight": 900}}))
    assert [(f.code, f.pointer[-len(word) :]) for f in found] == [("E-TARGET", word)]


@pytest.mark.parametrize(
    ("text", "word"),
    [("répété", "été"), ("мировой", "мир"), ("e\u0301te\u0301", "e"), ("Count_me", "me")],
)
def test_part_of_a_word_is_neither_drawn_nor_accepted(
    session: Session, text: str, word: str
) -> None:
    board = _board(text=text, words={word: {"color": "accent"}})
    assert [f.code for f in canvas_checks(board)] == ["E-TARGET"]
    timeline.load(session, resolve(_board(text=text), Path(".")).board)
    board["scenes"][0]["canvas"]["elements"][0]["words"][word] = {"color": "#ffd23f"}
    session.page.evaluate("(b) => window.reelspec.load(b)", board)
    assert session.page.evaluate(WORDS) == []


@pytest.mark.parametrize("change", [{"text": "A new one"}, {"props": {"text": "A new one"}}])
def test_words_given_by_a_set_are_checked(change: dict[str, Any]) -> None:
    look = {"weight": 900}
    assert canvas_checks(_board({"at": 1, "action": "set", **change}, words={"new": look})) == []
    given = {"at": 2, "action": "set", "words": {"new": look, "word": look, "lost": look}}
    found = canvas_checks(_board({"at": 1, "action": "set", **change}, given))
    assert [(f.code, "'lost'" in f.message) for f in found] == [("E-TARGET", True)]


def test_words_take_variables_and_language_strings(tmp_path: Path) -> None:
    board = _board(
        text="{{t.head}} {{n}}", words={"{{t.key}}": {"weight": 900}, "{{n}}": {"weight": 900}}
    )
    board["vars"] = {"n": "Seven"}
    board["locales"] = ["en", "es"]
    (tmp_path / "i18n").mkdir()
    (tmp_path / "i18n/en.yaml").write_text("head: It is free\nkey: free\n")
    (tmp_path / "i18n/es.yaml").write_text("head: Es gratis\nkey: gratis\n")
    for locale, word in (("en", "free"), ("es", "gratis")):
        found = resolve(board, tmp_path, locale=locale)
        assert found.ok, found.findings
        text = found.board["scenes"][0]["canvas"]["elements"][0]
        assert list(text["words"]) == [word, "Seven"] and canvas_checks(found.board) == []


HIDDEN = f"""() => {{
  const hidden = window.reelspec.reveal.hidden(), out = [];
  const walk = document.createTreeWalker({NODE}, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode())
    for (let c = 0; c < n.length; c++) if (!hidden(n, c)) out.push(n.data[c]);
  return out.join('').trim();
}}"""


@pytest.mark.parametrize(
    "change",
    [{"spacing": 4}, {"words": {"open": {"weight": 900}, "fast": {"weight": 900}}}, {"words": {}}],
)
def test_words_are_read_one_by_one_through_a_set(session: Session, change: dict[str, Any]) -> None:
    look = {"text": "Free, fast, open.", "words": {"Free": {"color": "#ffd23f"}}}
    board = _board({"at": 1.5, "action": "set", **change}, **look)
    board["defaults"] = {"pace": "reveal", "pace_wpm": 60}  # a word a second
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)
    assert session.page.evaluate("() => window.reelspec.reads()[0].words") == 3
    for t, read in (
        (3, "Free, fast, open."),
        (1.7, "Free, fast,"),
        (0.5, "Free,"),
        (1.7, "Free, fast,"),
    ):
        session.seek(t)
        assert session.page.evaluate(HIDDEN).split() == read.split()


@pytest.mark.parametrize("wrap", [lambda f: f, lambda f: {"props": f}])
def test_text_highlighted_for_a_moment_is_still_read_one_word_at_a_time(
    session: Session, wrap: Callable[[dict[str, Any]], dict[str, Any]]
) -> None:
    on = {"at": 1, "action": "set", **wrap({"words": {"two": {"color": "#ffd23f"}}})}
    off = {"at": 2, "action": "set", **wrap({"words": {}})}
    board = _board(on, off, text="one two three four five six")
    board["defaults"] = {"pace": "reveal", "pace_wpm": 60}
    timeline.load(session, resolve(board, Path(".")).board)
    for t, read, spans in ((0.5, 1, []), (1.5, 2, ["two"]), (2.5, 3, []), (1.5, 2, ["two"])):
        session.seek(t)
        assert len(session.page.evaluate(HIDDEN).split()) == read
        assert session.page.evaluate(WORDS) == spans


@pytest.mark.parametrize("back", [2.02, 2.5, 4])  # reveal.js probes at 1.67 and 3.33
def test_coloured_words_leave_how_another_text_is_read(session: Session, back: float) -> None:
    other = {"at": [100, 400], "type": "text", "id": "y", "text": "alpha beta gamma delta"}
    seen = []
    for look in ({}, {"words": {"Every": {"weight": 900}}}):
        board = _board(
            {"at": 2, "action": "set", "target": "y", "text": "Something else entirely here"},
            {"at": back, "action": "set", "target": "y", "text": other["text"]},
            **look,
        )
        board["scenes"][0]["canvas"]["elements"].append(other)
        board["defaults"] = {"pace": "reveal", "pace_wpm": 60}
        timeline.load(session, resolve(board, Path(".")).board)
        reads = [session.page.evaluate("() => window.reelspec.reads()[0].words")]
        for t in (0.5, 1.5, 2.01, 2.3, 3, 5):
            session.seek(t)
            reads.append(session.page.evaluate(HIDDEN.replace("'x'", "'y'")))
        seen.append(reads)
    assert seen[0] == seen[1] and seen[0][1] == other["text"]


@pytest.mark.parametrize("back", [2.02, 2.5, 4])
def test_text_with_words_that_reads_otherwise_for_a_moment(session: Session, back: float) -> None:
    text = "Every word counts here too"
    board = _board(
        {"at": 2, "action": "set", "text": "Something else entirely"},
        {"at": back, "action": "set", "text": text},
        text=text,
        words={"Every": {"weight": 900}},
    )
    board["defaults"] = {"pace": "reveal", "pace_wpm": 60}
    timeline.load(session, resolve(board, Path(".")).board)
    between = (2 + back) / 2
    other = "Something else entirely"
    for t, read in (
        (0.5, "Every"),
        (between, other),  # shown whole: it is not the text that is read
        (1.5, "Every word"),
        (4.5, text),
        (between, other),
        (1.5, "Every word"),
        (4.1, text),
    ):
        session.seek(t)
        assert session.page.evaluate(HIDDEN).split() == read.split()


@pytest.mark.parametrize("words", [None, 5, True, ["count"], "count"])
def test_words_of_another_type_are_a_finding_and_not_a_crash(words: Any) -> None:
    found = resolve(_board(words=words), Path("."))
    assert [f.code for f in found.findings] == ["E-SCHEMA"]


def test_variable_named_words_is_no_words_field() -> None:
    board = _board(text="{{words}} a minute")
    board["vars"] = {"words": 220}
    assert resolve(board, Path(".")).ok


def test_word_of_a_later_text_is_known() -> None:
    later = {"at": 1, "action": "set", "text": "Now something new"}
    assert canvas_checks(_board(later, words={"new": {"weight": 900}})) == []


def test_typed_word_has_its_colour_from_the_first_letter(session: Session) -> None:
    typed = {"at": 0, "action": "typewriter", "dur": 1.7}  # a letter each 0.1 s
    _load(session, typed, words={"word": {"color": "#ffd23f"}})
    session.seek(0.85)
    assert session.page.evaluate(WORDS) == ["wo"]
    session.seek(3)
    assert session.page.evaluate(WORDS) == ["word"]


def test_colour_tween_leaves_the_words_their_own(session: Session) -> None:
    tween = {"at": 0, "action": "animate", "to": {"color": "#ff0000"}, "dur": 0.5}
    _load(session, tween, words={"word": {"color": "#ffd23f"}})
    seen = _colours(session)
    assert {(255, 0, 0), (255, 210, 63)} <= seen and (255, 255, 255) not in seen


def test_set_changes_the_look_and_seeking_back_restores_it(session: Session) -> None:
    outline = {"width": 5, "color": "#d02050"}
    change = {"at": 2, "action": "set", "spacing": 12, "outline": outline}
    _load(session, change)
    before = _size(session)
    _load(session, change)
    session.seek(3)
    wide = session.page.evaluate(f"() => {NODE}.firstElementChild.scrollWidth")
    assert wide > before[0] and (208, 32, 80) in _colours(session, 3)
    assert (208, 32, 80) not in _colours(session, 1)


def test_text_not_read_yet_shows_no_outline_or_shadow(session: Session) -> None:
    look = {"outline": {"width": 5, "color": "#d02050"}, "shadow": {"color": "#00ff00", "blur": 0}}
    board = _board(**look)
    board["defaults"] = {"pace": "reveal", "pace_wpm": 60}
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)
    ends = []  # how far to the right anything is drawn: one word, then all three
    for t in (0, 5):
        session.seek(t)
        img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
        bg = Image.new("RGB", SIZE, (32, 48, 96))
        box = ImageChops.difference(img, bg).getbbox()
        assert box
        ends.append(box[2])
    assert ends[0] < 300 and ends[1] > 600
    assert {(208, 32, 80), (0, 255, 0)} <= _colours(session, 5)


@pytest.mark.parametrize("action", ["scatter-out", "dust-out", "glitch"])
def test_letter_effects_keep_the_look(session: Session, action: str) -> None:
    look: dict[str, Any] = {"outline": {"width": 5, "color": "#d02050"}, "spacing": 8}
    look |= {"words": {"word": {"color": "#ffd23f"}}, "shadow": {"color": "#00ff00", "blur": 0}}
    _load(session, {"at": 1, "action": action, "dur": 2}, **look)
    still, first = _colours(session, 0.9), _colours(session, 1.05)
    wanted = {(208, 32, 80), (255, 210, 63), (0, 255, 0), (255, 255, 255)}
    assert wanted <= still and wanted <= first


def test_spaced_letters_do_not_jump_when_an_effect_starts(session: Session) -> None:
    _load(session, {"at": 1, "action": "scatter-out", "dur": 5}, spacing=30, text="IIIIIIII")
    frames = []
    for t in (0.99, 1.001):
        session.seek(t)
        img = Image.open(io.BytesIO(session.screenshot("png"))).convert("L")
        frames.append(img.point(lambda v: 255 if v > 150 else 0).getbbox())
    assert frames[0] and frames[1]
    assert frames[1][0] == pytest.approx(frames[0][0], abs=1)
