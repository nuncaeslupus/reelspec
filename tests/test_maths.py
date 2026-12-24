r"""The `math` element: `maths.py` reads a small part of LaTeX, `runtime/elements/math.js` sets
it out in the text's own font."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.maths import MathsError, maths
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)


def _flat(n: dict[str, Any]) -> str:
    """The nodes as a short line: frac(a,b), up(a,b), down(a,b), root(a), big(s,down,up)."""
    k = n["k"]
    if k == "row":
        return "".join(map(_flat, n["c"]))
    if k in ("text", "op"):
        return f" {n['s']} " if k == "op" else str(n["s"])
    if k == "fence":
        return f"{n['l']}{_flat(n['a'])}{n['r']}"
    kids = [_flat(n[x]) for x in ("n", "a", "b", "down", "up") if x in n]
    name = "".join(x for x in ("down", "up") if x in n) if k == "script" else k
    return f"{name}({','.join([n['s'], *kids] if k == 'big' else kids)})"


@pytest.mark.parametrize(
    ("text", "want"),
    [
        (r"\frac{43+1}{22}", "frac(43 + 1,22)"),
        ("x^2", "up(x,2)"),
        ("12^2", "up(12,2)"),
        ("ab^2", "aup(b,2)"),
        ("x^{n-1}", "up(x,n − 1)"),
        ("a_1^2", "downup(a,1,2)"),
        (r"\sqrt{x+1}", "root(x + 1)"),
        (r"\sqrt[3]{x}", "root(3,x)"),
        (r"\sum_{n=1}^{\infty} n", "big(∑,n = 1,∞)n"),
        ("-b - c", "−b − c"),
        ("x = -1", "x = −1"),
        ("3 >= 2", "3 ≥ 2"),
        (r"(1+\frac{1}{n})^n", "up((1 + frac(1,n)),n)"),
        (r"\left( x \right)", "(x)"),
        (r"\left. x \right)", "x)"),
        (r"\pi\left.x\right|", "πx|"),
        ("[0, 1)", "[0,1)"),
        (r"\text{if } x", "if x"),
        ("7!", "7!"),
        (r"\text{50\% {of} it}", "50% {of} it"),
        ("(" * 300 + "x", "(" * 300 + "x"),
        ("(a, b]) + (c)", "(a,b]) + (c)"),
        ("n ∈ ℕ", "n ∈ ℕ"),
    ],
)
def test_read(text: str, want: str) -> None:
    assert _flat(maths(text)) == want


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("", "nothing"),
        ("{}", "nothing"),
        (r"\quad", "nothing"),
        (r"\sqrt" * 20 + "x", "levels"),
        (r"\text{a", "} is missing"),
        (r"\frac{1}", "missing"),
        (r"\frac{1}{2", "} is missing"),
        ("x}", "no {"),
        ("^2", "nothing before"),
        ("x^2^3", "two exponents"),
        ("x^", "missing"),
        (r"\foo", "not known"),
        ("{" * 12 + "x" + "}" * 12, "levels"),
        ("(" * 12 + "x" + ")" * 12, "levels"),
        ("x" * 500, "longer"),
        ("\\", "not known"),
    ],
)
def test_unreadable(text: str, says: str) -> None:
    with pytest.raises(MathsError, match=says):
        maths(text)


def _board(elements: list[Any], tl: list[Any] | None = None) -> Any:
    canvas = {"size": list(SIZE), "elements": elements, "timeline": tl or []}
    scene = {"canvas": canvas, "dur": 3.0, "transition": "cut", "pace": "hold"}
    return resolve({"version": 1, "title": "m", "scenes": [scene]}, Path("."))


@pytest.mark.parametrize("beside", [True, False])
def test_errors_point_at_the_text(beside: bool) -> None:
    el = {"id": "m", "type": "math", "text": "x"}
    bad = {"text": "x^"} if beside else {"props": {"text": "x^"}}
    got = _board([el], [{"at": 1, "target": "m", "action": "set", **bad}])
    where = "text" if beside else "props/text"
    want = [("E-SCHEMA", f"/scenes/0/canvas/timeline/0/{where}")]
    assert [(f.code, f.pointer) for f in got.findings if f.severity == "error"] == want


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _load(session: Session, elements: list[Any], tl: list[Any] | None = None) -> None:
    got = _board(elements, tl)
    assert got.ok, got.findings
    timeline.load(session, got.board)


RECTS = """() => {
  const r = (e) => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; };
  const root = document.querySelector('[data-whole]'), g = document.createRange(), out = {};
  for (const e of root.querySelectorAll('span')) {
    if (e.childNodes.length !== 1 || e.firstChild.nodeType !== 3) continue;
    g.selectNodeContents(e); out[e.textContent] = r(g);
  }
  out.bars = [...root.querySelectorAll('[data-part]')].map(r);
  return out;
}"""


def test_a_fraction_stands_on_its_bar(session: Session) -> None:
    math = {"type": "math", "text": r"\frac{a}{b^c}", "at": [100, 100], "size": 80}
    _load(session, [math])
    session.seek(1)
    r = session.page.evaluate(RECTS)
    ((x, y, w, _),) = r["bars"]
    assert r["a"][1] + r["a"][3] * 0.6 < y < r["b"][1] + r["b"][3] * 0.4  # over and under it
    assert abs(r["a"][0] + r["a"][2] / 2 - (x + w / 2)) < 2  # and in the middle
    assert r["c"][3] < 0.75 * r["b"][3]  # the exponent is smaller,
    assert r["c"][1] + r["c"][3] / 2 < r["b"][1] + r["b"][3] * 0.45  # and raised


def test_brackets_grow_around_a_fraction(session: Session) -> None:
    math = {"type": "math", "text": r"(\frac{1}{2})", "at": [100, 100], "size": 80}
    _load(session, [math])
    session.seek(1)
    left, _bar, right = session.page.evaluate(RECTS)["bars"]
    assert left[3] == right[3] > 1.8 * 80


MEASURED = """() => {
  const p = CanvasRenderingContext2D.prototype, real = p.measureText;
  window.measured = [];
  p.measureText = function (s) {
    if (this.font.includes('reelspec-')) window.measured.push(document.fonts.check(this.font, s));
    return real.call(this, s);
  };
}"""


def test_signs_are_measured_once_their_font_is_loaded(session: Session, tmp_path: Path) -> None:
    """Else some pages of one render draw a sign thicker than others, and it flickers."""
    font = Path(__file__).parent / "fixtures" / "fonts" / "source-serif-4-roman.woff2"
    (tmp_path / "serif.woff2").write_bytes(font.read_bytes())
    math = {"type": "math", "text": r"9.9\ldots - x", "at": [100, 100]}
    data = {
        "version": 1,
        "title": "t",
        "theme": {"fonts": {"body": "serif.woff2"}},
        "scenes": [{"canvas": {"elements": [math]}}],
    }
    got = resolve(data, tmp_path)
    assert got.ok, got.findings
    session.page.evaluate(MEASURED)
    timeline.load(session, got.board)
    measured = session.page.evaluate("window.measured")
    assert measured and all(measured)


def test_flip_and_set_change_the_maths(session: Session) -> None:
    tl = [
        {"at": 0.5, "target": "m", "action": "flip", "text": "y^2"},
        {"at": 2, "target": "m", "action": "set", "text": r"\pi"},
        {"at": 2.8, "target": "m", "action": "set", "props": {"text": "z"}},
    ]
    x = {"id": "m", "type": "math", "text": "x", "at": [100, 100]}
    assert canvas_checks(_board([x], tl).board) == []
    _load(session, [x], tl)
    seen = []
    for t in (0.2, 1.5, 2.5, 2.9, 0.2):
        session.seek(t)
        seen.append(session.page.evaluate("document.querySelector('[data-whole]').textContent"))
    assert seen == ["x", "y2", "π", "z", "x"]


def test_too_wide_is_reported_once_as_one_text(session: Session) -> None:
    math = {"type": "math", "text": r"\frac{1}{2} + " * 12 + "1", "at": [100, 100, 300, 200]}
    _load(session, [math])
    rows = [m for m in session.measure() if "frozen" not in m]
    assert [m["pointer"] for m in rows] == ["/scenes/0/canvas/elements/0/text"]
    assert rows[0]["needed"]["w"] > rows[0]["box"]["w"], json.dumps(rows[0])


def test_maths_takes_time_to_read(session: Session) -> None:
    """Under `pace: reveal` maths shows whole, and its scene lasts until it is read."""
    canvas = {"elements": [{"type": "math", "text": "a+b+c+d+e+f+g+h = i+j+k", "at": [50, 50]}]}
    board = resolve({"version": 1, "title": "m", "scenes": [{"canvas": canvas}]}, Path(".")).board
    timeline.load(session, board)
    (read,) = session.reads()
    assert read["words"] == 21 and read["end"] > 5
    session.seek(0)
    assert session.page.evaluate("CSS.highlights.get('reelspec-hide').size") == 0


def test_a_stacked_formula_is_one_line_to_read(session: Session) -> None:
    text = r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}"
    canvas = {"elements": [{"type": "math", "text": text, "at": [50, 50]}]}
    board = resolve({"version": 1, "title": "m", "scenes": [{"canvas": canvas}]}, Path(".")).board
    timeline.load(session, board)
    assert session.reads()[0]["lines"] == 1
