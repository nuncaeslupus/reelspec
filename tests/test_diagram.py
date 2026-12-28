"""drawspec diagrams (v0.7 R50; `elements_diagram.py`, `runtime/elements/diagram.js`): a
`diagram` element renders a drawspec document (inline `spec:` or a `src:` file) to SVG with
the board's palette and type set, reveals its `data-id` groups over time (`reveal: all |
nodes | edges | steps`, in `order`), and makes `<diagram id>#<node id>` a camera and
connector target; the `diagram` canvas preset is the scene form.

Gate: `diagram_groups_missing == 0`, every node and edge of the documents below has its
`<g data-id>` group, in the SVG and on the page.
"""

import base64
import contextlib
import hashlib
import io
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.cli import main
from reelspec.elements_diagram import _steps, maths_faces
from reelspec.resolve import resolve
from reelspec.runtime import Session

drawspec = pytest.importorskip("drawspec", reason="drawspec (reelspec[drawspec]) is not installed")
faces = pytest.importorskip("drawspec.text.faces")

SIZE = (1280, 720)
Json = dict[str, Any]
FLOW: Json = {
    "version": 1,
    "kind": "flow",
    "nodes": [
        {"id": "api", "text": "API"},
        {"id": "queue", "text": "Queue", "role": "emphasis"},
        {"id": "worker", "text": "Worker"},
        {"id": "db", "text": "Database"},
    ],
    "edges": [
        {"from": "api", "to": "queue"},
        {"from": "queue", "to": "worker", "label": "jobs"},
        {"from": "worker", "to": "db"},
        {"from": "api", "to": "queue"},  # a repeated pair: its group is api->queue#2
    ],
}
GROUPS = "(sel) => [...document.querySelectorAll(sel + ' [data-id]')].map((g) => g.dataset.id)"
OPACITY = """(id) => [...document.querySelectorAll('[data-el="d"] [data-id]')]
  .filter((g) => g.dataset.id === id).map((g) => +getComputedStyle(g).opacity)"""


def _board(elements: list[Json], tl: list[Json] | None = None, **board: Any) -> Json:
    canvas = {"size": list(SIZE), "elements": elements, "timeline": tl or []}
    return {"version": 1, "title": "diagram", "scenes": [{"canvas": canvas, "dur": 4}], **board}


def _diagram(**fields: Any) -> Json:
    return {"type": "diagram", "id": "d", "at": [140, 60, 1000, 600], "spec": FLOW, **fields}


def _src(ref: str) -> Json:
    return {k: v for k, v in _diagram().items() if k != "spec"} | {"src": ref}


def _resolve(board: Json, base: Path = Path(".")) -> Any:
    return resolve(board, base, font_mode="offline")


def _el(out: Any) -> Json:
    el: Json = out.board["scenes"][0]["canvas"]["elements"][0]
    return el


def _expected(doc: Json) -> list[str]:
    """The group ids drawspec documents: each node's id, each edge's `from->to`, a repeated
    pair `#2`, `#3`, ..."""
    seen: dict[str, int] = {}
    out = [n["id"] for n in doc["nodes"]]
    for e in doc["edges"]:
        pair = f"{e['from']}->{e['to']}"
        seen[pair] = seen.get(pair, 0) + 1
        out.append(pair if seen[pair] == 1 else f"{pair}#{seen[pair]}")
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def test_diagram_every_node_and_edge_has_data_id_group(session: Session) -> None:
    out = _resolve(_board([_diagram(reveal="all")]))
    assert out.ok, out.findings
    el = _el(out)
    want = _expected(FLOW)
    in_svg = {g for g in re.findall(r'<g data-id="([^"]*)"', el["_svg"])}
    in_svg = {g.replace("&gt;", ">") for g in in_svg}
    timeline.load(session, out.board)
    session.seek(3)
    on_page = set(session.page.evaluate(GROUPS, '[data-el="d"]'))
    missing = [g for g in want if g not in in_svg] + [g for g in want if g not in on_page]
    print(f"diagram_groups_missing == {len(missing)}")
    assert missing == []
    assert el["_parts"] == list(dict.fromkeys(el["_parts"]))  # each once, in drawing order
    assert set(el["_parts"]) == set(want)
    # an edge label is a second group of its edge: every one of them is revealed
    assert len(session.page.evaluate(OPACITY, "queue->worker")) == 2


def test_diagram_reveal_nodes_in_order(session: Session) -> None:
    """`reveal: nodes` with `order`: one node a step, `dur` / steps apart from `start`; an
    edge comes in with the later of its ends. Frames are a function of t (reverse seek)."""
    order = ["worker", "api", "db", "queue"]
    out = _resolve(_board([_diagram(reveal="nodes", order=order, start=0.5, dur=2)]))
    assert out.ok, out.findings
    assert [f for f in static_checks(out.board) if f.severity == "error"] == []
    el = _el(out)
    assert el["_steps"] == [
        ["worker"],
        ["api"],
        ["db", "worker->db"],
        ["queue", "api->queue", "queue->worker", "api->queue#2"],
    ]
    timeline.load(session, out.board)

    ids = _expected(FLOW)

    def shown(t: float) -> list[str]:
        session.seek(t)
        return [i for i in ids if all(o == 1 for o in session.page.evaluate(OPACITY, i))]

    assert shown(0) == []
    assert shown(0.99) == ["worker"]  # step 0 at 0.5 s; steps 0.5 s apart
    assert shown(1.49) == ["api", "worker"]
    assert shown(1.99) == ["api", "worker", "db", "worker->db"]
    assert set(shown(3)) == set(ids)
    hidden = session.page.evaluate(OPACITY, "queue")
    session.seek(1.2)
    assert session.page.evaluate(OPACITY, "queue") == [0] and hidden == [1]

    def frame(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.page.screenshot()).hexdigest()

    times = [0.3, 0.8, 1.1, 1.7, 2.2, 2.6]
    forward = [frame(t) for t in times]
    backward = [frame(t) for t in reversed(times)][::-1]
    diffs = sum(a != b for a, b in zip(forward, backward, strict=True))
    print(f"reverse_seek_diffs == {diffs}")
    assert diffs == 0


def test_diagram_steps_follow_its_ease(session: Session) -> None:
    seen = {}
    for ease in (None, "linear", "in"):
        fields = {"ease": ease} if ease else {}
        out = _resolve(_board([_diagram(reveal="nodes", start=0, dur=4, **fields)]))
        assert out.ok, out.findings
        timeline.load(session, out.board)
        session.seek(0.1)
        seen[ease] = session.page.evaluate(OPACITY, "api")[0]
    assert seen[None] == seen["linear"] > seen["in"] > 0


def test_diagram_reveal_steps_and_edges() -> None:
    steps = _el(_resolve(_board([_diagram(reveal="steps", order=["api", "queue"])])))["_steps"]
    assert steps[:3] == [["api"], ["api->queue", "api->queue#2"], ["queue"]]
    edges = _el(_resolve(_board([_diagram(reveal="edges", order=["worker->db"])])))
    assert sorted(edges["_steps"][0]) == ["api", "db", "queue", "worker"]
    assert edges["_steps"][1] == ["worker->db"]
    assert edges["dur"] == pytest.approx(0.6 * len(edges["_steps"]))
    whole = _el(_resolve(_board([_diagram()])))  # reveal: all (default), one step
    assert whole["_steps"] == [whole["_parts"]]


def test_reveal_steps_draws_no_arrow_before_the_box_it_leaves() -> None:
    parts = ["a", "b", "c", "a->b", "b->a", "b->c", "c->a", "c->c"]
    assert _steps(parts, "steps", []) == [
        ["a"], ["a->b"], ["b"], ["b->a"], ["b->c"], ["c"], ["c->a", "c->c"],
    ]  # fmt: skip
    assert _steps(parts, "nodes", []) == [["a"], ["b", "a->b", "b->a"], ["c", *parts[5:]]]


def test_diagram_without_drawspec_gives_e_diagram_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "drawspec", None)  # import drawspec raises ImportError
    out = _resolve(_board([_diagram()]))
    found = [(f.code, f.pointer) for f in out.findings if f.severity == "error"]
    assert found == [("E-DIAGRAM", "/scenes/0/canvas/elements/0")]
    assert "pip install 'reelspec[drawspec]'" in out.findings[0].message
    monkeypatch.setitem(sys.modules, "drawspec", drawspec)
    monkeypatch.setattr(drawspec, "__version__", "0.6.0")
    out = _resolve(_board([_diagram()]))
    assert [f.code for f in out.findings] == ["E-DIAGRAM"] and "0.8.0" in out.findings[0].message


def test_diagram_errors_point_under_the_element(tmp_path: Path) -> None:
    bad = {**FLOW, "nodes": [{"id": "api", "label": "API"}]}
    out = _resolve(_board([_diagram(spec=bad)]))
    pointers = {f.pointer for f in out.findings if f.code == "E-DIAGRAM"}
    assert "/scenes/0/canvas/elements/0/spec/nodes/0/label" in pointers
    order = _resolve(_board([_diagram(reveal="nodes", order=["api", "nope", "api->queue"])]))
    assert [(f.code, f.pointer) for f in order.findings] == [
        ("E-DIAGRAM", "/scenes/0/canvas/elements/0/order/1"),
        ("E-DIAGRAM", "/scenes/0/canvas/elements/0/order/2"),
    ]
    both = _resolve(_board([{**_diagram(), "src": "flow.json"}]))
    assert [f.code for f in both.findings] == ["E-DIAGRAM"]
    # src: a file in the board's folder only, JSON or YAML
    (tmp_path / "flow.json").write_text(json.dumps(FLOW))
    (tmp_path / "bad.yaml").write_text("nodes: [\n")
    ok = _resolve(_board([_src("flow.json")]), tmp_path)
    assert ok.ok, ok.findings
    assert "src" not in _el(ok) and "spec" not in _el(ok)
    for ref, code in (("../flow.json", "E-ASSET"), ("bad.yaml", "E-DIAGRAM")):
        out = _resolve(_board([_src(ref)]), tmp_path)
        assert [(f.code, f.pointer) for f in out.findings] == [
            (code, "/scenes/0/canvas/elements/0/src")
        ]


def test_diagram_unsafe_svg_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """The SVG goes inline into the page: it passes drawspec's embedding-safety check or the
    element is E-DIAGRAM."""
    monkeypatch.setattr(drawspec, "check_embedding_safety", lambda *a, **k: ("a <script>",))
    out = _resolve(_board([_diagram()]))
    assert [f.code for f in out.findings] == ["E-DIAGRAM"] and "<script>" in out.findings[0].message


@pytest.mark.parametrize("weight", ["normal", "bold"])
def test_diagram_that_takes_too_long_is_refused(
    monkeypatch: pytest.MonkeyPatch, weight: str
) -> None:
    """A document that never finds its fit is E-DIAGRAM, not a build that hangs."""
    monkeypatch.setattr("reelspec.elements_diagram.TIME_LIMIT", 0.0)
    out = _resolve(_board([_diagram(weight=weight)]))
    assert [(f.code, f.pointer) for f in out.findings] == [
        ("E-DIAGRAM", "/scenes/0/canvas/elements/0")
    ]
    assert "more than the 0 seconds allowed" in out.findings[0].message


def test_diagram_draws_with_a_drawspec_that_has_no_time_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "drawspec.deadline", None)  # as in drawspec 0.7
    monkeypatch.setattr("reelspec.elements_diagram.TIME_LIMIT", 0.0)
    assert _resolve(_board([_diagram()])).ok


def test_diagram_takes_the_board_palette_and_type_set() -> None:
    theme = {"accent": "#ff8a00", "fonts": {"body": "Noto Sans", "code": "Fira Code"}}
    el = _el(_resolve(_board([_diagram()], theme=theme)))
    assert 'stroke="#ff8a00"' in el["_svg"]  # queue's emphasis role in the accent
    assert "Noto Sans" in el["_svg"]


def test_diagram_node_is_a_camera_and_connector_target(session: Session) -> None:
    els = [_diagram(reveal="all"), {"type": "shape", "id": "note", "at": [40, 40, 60, 40]},
           {"type": "connector", "id": "ln", "from": "note", "to": "d#db"}]  # fmt: skip
    tl = [{"at": 0.1, "target": "camera", "action": "zoom-to", "to": "d#db", "scale": 2,
           "dur": 0.4}]  # fmt: skip
    out = _resolve(_board(els, tl))
    assert out.ok, out.findings
    assert [f for f in static_checks(out.board) if f.severity == "error"] == []
    timeline.load(session, out.board)
    session.seek(0)
    db = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-el=\"d\"] [data-id]')]"
        ".find((g) => g.dataset.id === 'db').getBoundingClientRect().toJSON()"
    )
    line = {r["target"]: r for r in session.boxes(0.0)}["ln"]["box"]
    assert line["x"] + line["w"] >= db["x"] - 1 and line["y"] + line["h"] >= db["y"] - 1
    session.seek(1)
    db = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-el=\"d\"] [data-id]')]"
        ".find((g) => g.dataset.id === 'db').getBoundingClientRect().toJSON()"
    )
    assert abs(db["x"] + db["width"] / 2 - 640) <= 2 and abs(db["y"] + db["height"] / 2 - 360) <= 2
    bad = _resolve(_board([_diagram(), els[1], {**els[2], "to": "d#nope"}]))
    assert [(f.code, f.pointer) for f in static_checks(bad.board) if f.severity == "error"] == [
        ("E-TARGET", "/scenes/0/canvas/elements/2/to")
    ]


def test_diagram_preset_tours_the_nodes() -> None:
    scene = {"diagram": {"title": "How a job runs", "spec": FLOW, "tour": ["queue", "db"]}}
    board = {"version": 1, "title": "d", "scenes": [scene]}
    out = _resolve(board)
    assert out.ok, out.findings
    assert [f for f in static_checks(out.board) if f.severity == "error"] == []
    canvas = out.board["scenes"][0]["canvas"]
    did = next(e["id"] for e in canvas["elements"] if e["type"] == "diagram")
    tos = [e["to"] for e in canvas["timeline"] if e["target"] == "camera"]
    assert tos[:2] == [f"{did}#queue", f"{did}#db"]
    bad = {**board, "scenes": [{"diagram": {"spec": {**FLOW, "nodes": [{"id": "a"}]}}}]}
    pointers = {f.pointer for f in _resolve(bad).findings}
    assert "/scenes/0/diagram/spec/nodes/0/text" in pointers


def test_diagram_src_guards(tmp_path: Path) -> None:
    """`src` is a .json/.yaml/.yml file; a cyclic or too deeply nested one is E-DIAGRAM at
    `src`, not a crash."""
    (tmp_path / "flow.txt").write_text(json.dumps(FLOW))
    (tmp_path / "cycle.yaml").write_text("kind: flow\nnodes: &n [{id: a, text: A, x: *n}]\n")
    (tmp_path / "deep.yml").write_text("kind: flow\nnodes: " + "[" * 5000 + "]" * 5000 + "\n")
    for ref in ("flow.txt", "cycle.yaml", "deep.yml"):
        out = _resolve(_board([_src(ref)]), tmp_path)
        assert [(f.code, f.pointer) for f in out.findings] == [
            ("E-DIAGRAM", "/scenes/0/canvas/elements/0/src")
        ], ref


def test_diagram_preset_unknown_tour_node_points_at_the_tour() -> None:
    scene = {"diagram": {"spec": FLOW, "tour": ["queue", "nope"]}}
    out = _resolve({"version": 1, "title": "d", "scenes": [scene]})
    found = [(f.code, f.pointer) for f in out.findings]
    found += [(f.code, f.pointer) for f in static_checks(out.board) if f.severity == "error"]
    assert found == [("E-DIAGRAM", "/scenes/0/diagram/tour/1")]


CYCLE = "{kind: flow, nodes: &n [{id: a, text: A, x: *n}]}"


@pytest.mark.parametrize(
    ("scene", "pointer"),
    [
        (
            "canvas: {size: [1280, 720], elements: [{type: diagram, id: d, at: [0, 0, 600, 400],"
            f" spec: {CYCLE}}}]}}",
            "/scenes/0/canvas/elements/0/spec/nodes/0/x",
        ),
        (f"diagram: {{spec: {CYCLE}}}", "/scenes/0/diagram/spec/nodes/0/x"),
    ],
)
def test_diagram_cyclic_inline_spec_is_an_error_not_a_crash(
    tmp_path: Path, scene: str, pointer: str
) -> None:
    """A YAML anchor cycle in an inline `spec` (element or preset) is an error finding at the
    alias that closes it, not a RecursionError."""
    board = tmp_path / "b.yaml"
    board.write_text(f"version: 1\ntitle: d\nscenes:\n  - {scene}\n")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(["check", str(board), "--json"])
    assert code == 1
    found = [(f["code"], f["pointer"]) for f in json.loads(buf.getvalue())["findings"]]
    assert found == [("E-SCHEMA", pointer)]


def test_board_nested_too_deeply_is_an_error(tmp_path: Path) -> None:
    board = tmp_path / "b.yaml"
    board.write_text("version: 1\ntitle: d\nscenes: " + "[" * 5000 + "]" * 5000 + "\n")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert main(["check", str(board), "--json"]) == 1
    found = json.loads(buf.getvalue())["findings"]
    assert [(f["code"], f["pointer"]) for f in found] == [("E-SCHEMA", "")]
    board.write_text("version: 1\ntitle: d\nscenes: " + "[" * 150 + "]" * 150 + "\n")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert main(["check", str(board), "--json"]) == 1
    found = json.loads(buf.getvalue())["findings"]
    assert [f["code"] for f in found] == ["E-SCHEMA"]
    assert found[0]["pointer"].startswith("/scenes/0/0/")


def test_diagram_preset_tour_on_a_failed_diagram_adds_no_e_target() -> None:
    """When the diagram does not render, its tour zooms to the whole diagram: the one
    E-DIAGRAM is the only error, no stray E-TARGET per tour stop."""
    scene = {"diagram": {"spec": {**FLOW, "nodes": [{"id": "a"}]}, "tour": ["a", "nope"]}}
    out = _resolve({"version": 1, "title": "d", "scenes": [scene]})
    found = [f.code for f in out.findings]
    found += [f.code for f in static_checks(out.board) if f.severity == "error"]
    assert found and set(found) == {"E-DIAGRAM"}


VENN: Json = {
    "kind": "venn",
    "sets": [
        {"id": "e", "text": "Even"},
        {"id": "t", "text": "Threes"},
        {"id": "p", "text": "Prime"},
    ],
    "regions": [
        {"in": ["e"], "text": "4 8"},
        {"in": ["t"], "text": "9"},
        {"in": ["e", "t"], "text": "6 12", "role": "emphasis"},
        {"in": ["p", "e"], "text": "2"},
    ],
}


def _venn(**fields: Any) -> Json:
    return _diagram(spec=VENN, start=0, dur=3, **fields)


@pytest.mark.parametrize("reveal", ["nodes", "steps"])
def test_a_venns_words_appear_with_the_last_of_their_sets(reveal: str) -> None:
    el = _resolve(_board([_venn(reveal=reveal, order=["t"])])).board["scenes"][0]["canvas"][
        "elements"
    ][0]
    assert el["_steps"] == [["t"], ["e", "e+t"], ["p", "p+e"]]
    assert "data-ds-" not in el["_svg"]


def test_a_venns_shared_words_are_hidden_until_then_on_the_page(session: Session) -> None:
    board = _resolve(_board([_venn(reveal="nodes")])).board
    timeline.load(session, board)
    session.seek(0.9)
    seen = {i: session.page.evaluate(OPACITY, i) for i in ("e", "e+t", "p+e")}
    session.seek(3)
    end = session.page.evaluate(OPACITY, "p+e")
    assert set(seen["e"]) == {1} and len(seen["e"]) == 3  # circle, name, its own words
    assert set(seen["e+t"]) == {0} and set(seen["p+e"]) == {0}
    assert end == [1]


def test_bold_thickens_lines_and_colours_a_venns_sets(session: Session) -> None:
    def widths(**fields: Any) -> tuple[float, float]:
        svg = _resolve(_board([_venn(**fields)])).board["scenes"][0]["canvas"]["elements"][0][
            "_svg"
        ]
        width, size = (re.search(rf'{k}="([\d.]+)"', svg) for k in ("stroke-width", "font-size"))
        assert width and size
        return float(width[1]), float(size[1])

    (thin, small), (thick, large) = widths(), widths(weight="bold")
    assert thick == pytest.approx(2.4 * thin) and large > 1.3 * small
    timeline.load(session, _resolve(_board([_venn(weight="bold")])).board)
    strokes = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-el=d] ellipse')]"
        ".map((c) => getComputedStyle(c).stroke).filter((s) => s !== 'none')"
    )
    assert len(set(strokes)) == 3


def test_bold_draws_every_kind_that_normal_draws() -> None:
    from drawspec.examples import EXAMPLES

    for kind, doc in EXAMPLES.items():
        found = _resolve(_board([_diagram(spec=doc, weight="bold")])).findings
        assert not [f for f in found if f.code == "E-DIAGRAM"], kind


FOUR: Json = {
    "kind": "venn",
    "sets": [{"id": i, "text": i.upper()} for i in "abcd"],
    "regions": [{"in": ["a"], "text": "1"}, {"in": ["a", "b"], "text": "2"}],
}


@pytest.mark.parametrize("doc", [FOUR, VENN | {"sketch": True}, FOUR | {"regions": []}])
def test_bold_draws_every_form_of_a_venn_on_the_page(session: Session, doc: Json) -> None:
    timeline.load(session, _resolve(_board([_diagram(spec=doc, weight="bold")])).board)
    session.seek(3)
    strokes = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-el=d] [data-id] :is(ellipse, path, polygon)')]"
        ".map((c) => getComputedStyle(c).stroke).filter((s) => s !== 'none')"
    )
    assert len(set(strokes)) == len(doc["sets"])


def test_an_emphasised_region_does_not_change_the_order_of_the_sets() -> None:
    loud = VENN | {"regions": [{"in": ["p"], "text": "5", "role": "emphasis"}]}
    board = _resolve(_board([_diagram(spec=loud, reveal="nodes")])).board
    assert board["scenes"][0]["canvas"]["elements"][0]["_steps"] == [["e"], ["t"], ["p"]]


def test_label_text_that_looks_like_an_item_tag_is_kept() -> None:
    text = 'a data-ds-item="region:7" b'
    for doc in (
        FLOW | {"nodes": [{"id": "api", "text": text}], "edges": []},
        VENN | {"sets": [{"id": "e", "text": text}, *VENN["sets"][1:]]},
    ):
        out = _resolve(_board([_diagram(spec=doc)]))
        svg = out.board["scenes"][0]["canvas"]["elements"][0]["_svg"]
        assert "region:7" in re.sub(r"<[^>]+>", " ", svg)


MATHS: Json = {
    "kind": "flow",
    "nodes": [{"id": "a", "text": "Step $x_1$"}, {"id": "b", "text": "$\\sigma^2$"}],
    "edges": [{"from": "a", "to": "b"}],
}


def _signs_of(face: Json) -> set[str]:
    """The characters the embedded font `face` can draw."""
    TTFont = pytest.importorskip("fontTools.ttLib").TTFont

    data = base64.b64decode(face["src"].partition(",")[2])
    return {chr(c) for c in TTFont(io.BytesIO(data)).getBestCmap()}


@pytest.mark.skipif(not hasattr(faces, "MATH_FAMILY"), reason="drawspec draws no maths yet")
def test_maths_in_a_label_brings_its_face_to_the_page(session: Session) -> None:
    turned = {**MATHS, "nodes": [{"id": "a", "text": "$\\theta$"}], "edges": []}
    become = {"action": "become", "target": "d", "at": 2, "spec": turned}
    out = _resolve(_board([_diagram(spec=MATHS)], [become]))
    assert out.ok, out.findings
    (face,) = out.board["_fonts"]
    assert face["family"] == faces.MATH_FAMILY
    assert {"\U0001d465", "\U0001d70e", "\U0001d703"} <= _signs_of(face)  # x, sigma, theta
    timeline.load(session, out.board)
    session.seek(1)
    loaded = "(f) => [...document.fonts].filter((x) => x.family.includes(f)).map((x) => x.status)"
    assert session.page.evaluate(loaded, faces.MATH_FAMILY) == ["loaded"]


def test_a_diagram_without_maths_brings_no_face() -> None:
    assert _resolve(_board([_diagram()])).board["_fonts"] == []


def test_a_drawspec_without_a_maths_face_still_draws(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(faces, "MATH_FAMILY", raising=False)
    out = _resolve(_board([_diagram(spec=MATHS)]))
    assert out.ok, out.findings
    assert out.board["_fonts"] == []


def test_a_piece_named_like_a_drawing_is_still_only_a_finding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(faces, "MATH_FAMILY", "M", raising=False)
    out = _resolve(_board([_diagram(colors={"_svg": "red"})]))
    assert [f.code for f in out.findings] == ["E-DIAGRAM"]


def test_the_maths_face_is_cut_to_the_signs_drawn(monkeypatch: pytest.MonkeyPatch) -> None:
    """With any drawspec: what is asked of its `font_faces`, for the maths spans alone."""
    asked: list[Any] = []

    def font_faces(used: Any) -> str:
        asked.append(used)
        return "<style>@font-face{font-family:'M';src:url(data:font/ttf;base64,AA==)}</style>"

    monkeypatch.setattr(faces, "MATH_FAMILY", "M", raising=False)
    monkeypatch.setattr(faces, "font_faces", font_faces)
    svg = "<svg xmlns='http://www.w3.org/2000/svg'><text>no<tspan font-family='M, serif'>x</tspan>"
    svg += "<tspan font-weight='bold'>no</tspan></text></svg>"
    board = _board([{"type": "diagram", "_svg": svg}])
    assert maths_faces(board) == [{"family": "M", "src": "data:font/ttf;base64,AA=="}]
    assert asked == [{("M", "normal"): ["x"]}]
