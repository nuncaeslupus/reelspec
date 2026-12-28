"""drawspec diagrams (v0.7 R50): the `diagram` element, drawn by `runtime/elements/diagram.js`.

- `spec:` (an inline drawspec document; `version: 1` when it gives none) or `src:` (a `.json`,
  `.yaml` or `.yml` file in the board's folder, confined like any asset: `E-ASSET`). Rendered
  to SVG at resolve by the `drawspec` package, the optional extra `reelspec[drawspec]`
  (`MIN_VERSION`, imported only here and only when a board has a diagram); without it, or
  too old, `E-DIAGRAM` with the install hint.
- A cyclic (YAML anchors) or too deeply nested `src` file is `E-DIAGRAM` at `src`; in an
  inline `spec` it is `E-SCHEMA` at the alias, as anywhere in a board (`model.parse`).
- drawspec's validation errors are `E-DIAGRAM` under the element's pointer (`.../spec/nodes/0
  /text`; for a `src:` file at `src`, the file's pointer in the message); its theme, fit and
  emit refusals are `E-DIAGRAM` at the element.
- A diagram still being drawn after `TIME_LIMIT` s (both tries of a bold one together) is
  `E-DIAGRAM` at the element, so no document can hold a build or the MCP server; needs
  drawspec 0.8 (`_within`), an older one draws with no limit.
- The SVG goes inline into the page, so it is untrusted until it passes drawspec's
  embedding-safety check (`check_embedding_safety`): a violation is `E-DIAGRAM`, nothing inlined.
- Theme: the scene's resolved flat theme (over the board's, over `default`) as a drawspec
  theme, `theme.py`'s name mapping in reverse: `ink`, `line` -> `rule`, `accent` (opaque
  colours only) under `[canvas]`, cropped to its ink (`width_mode: ink`) so it fills its box;
  the accent on the emphasis, terminal and strong roles and `dim` on note and group
  (drawspec's `accent` theme in the palette's colours); fonts `body` -> `sans`, `heading` ->
  `serif`, `code` -> `mono` for measuring. The page sets the text in the board's own font
  variables and the strokes in `--ink`.
- drawspec groups what a document names: `<g data-id="<node>">`, `<g data-id="<from>->
  <to>">` (a repeated pair `#2`, ...); one id may have several groups (an edge's label, a
  sketch's layers). `_name_parts` gives every other piece a group too, named by its item
  (`part:0`, `/branches/1`), and `*` (`REST`) to what belongs to none, shown with the first
  step. `_parts` lists the ids in drawing order; `<diagram id>#<part>` is a camera, connector
  and target-field target (`targets`, used by `canvas`), and the target of any action: `_cut`
  adds a `diagram-piece` element for each one a timeline names.
- `enter: fade | draw | grow` says how a step's pieces show; `grow` needs `_facts` (where a bar
  or a share starts) from drawspec 0.8.0. `hand` draws it by hand with a fixed seed; `colors`
  gives pieces a colour of their own.
- With neither `reveal` nor `enter`, only what drawspec itself names, and a venn's
  regions, fades in and the rest stands from the first frame, as in boards written
  before every piece had a name.
- `reveal: all | nodes | edges | steps` (`all` when only `enter` is given) makes
  `_steps`, lists of ids shown together, `dur / len(_steps)` s apart from `start`
  (default `dur`: `STEP` s a step):
  `nodes` a node a step, each edge with the later of its ends; `steps` the same with the
  edges into a node a step before it (the arrow grows, then the box appears) and the edges
  from it back to nodes already shown a step after it; `edges` every
  node first, then an edge a step. `order` lists the nodes (edges for `edges`) to go first,
  the rest follow in drawing order; an id it names that is no such part is `E-DIAGRAM`.
- A venn's regions get parts too (`_regions`): what one set holds alone is part of that set's
  own id, what several share is `<set>+<set>` (as its `in` lists them) and shows with the last
  of its sets.
- Maths in a label (`$x_1$`) is set in drawspec's own maths face: `maths_faces` gives the page
  that face, cut to the signs the board's diagrams use.
- `weight: bold` draws for a video seen small or over footage: every stroke `BOLD_LINE` and
  every type size `BOLD_TEXT` times drawspec's, bold text with a soft shadow and
  closed shapes on a translucent fill, both in the ground's colour, and each set of a venn in a
  palette colour of its own over a light tint of it (`_sets`).
"""

import html
import re
import warnings
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, nullcontext
from importlib import import_module
from pathlib import Path
from typing import Any

import yaml

from reelspec import timing
from reelspec.elements import Element, elements_of, timelines_of
from reelspec.elements_basic import COMMON
from reelspec.palettes import parse_css
from reelspec.styles import BOX_KEYS
from reelspec.templates import DRAWSPEC_COLORS, DRAWSPEC_FONTS, EASE, STR, Json, obj

BECOME = "become"
MIN_VERSION = (0, 7, 0)
HINT = "install it with: pip install 'reelspec[drawspec]' (drawspec >= 0.8.0, Python >= 3.12)"
REVEALS = ("all", "nodes", "edges", "steps")
SUFFIXES = (".json", ".yaml", ".yml")
WEIGHTS = ("normal", "bold")
BOLD_LINE, BOLD_TEXT = 2.4, 1.6
TIME_LIMIT = 30.0  # s to draw one diagram; far above any real one, also on a slow machine
STEP = 0.6  # s a reveal step when no `dur` is given
SIZE = (960.0, 560.0)  # the most a diagram takes when its box is not given
GROUP = re.compile(r'<[a-z]+ [^>]*?data-id="([^"]*)"')
SVG = "http://www.w3.org/2000/svg"
REST = "*"  # the part of whatever is drawn for no piece of its own: axes, frames, a footnote
KEPT = ("defs", "style", "title", "desc", "metadata")  # not drawn
ENTERS = ("fade", "draw", "grow")
EDGE = re.compile(r"^(.*?)->(.*?)(?:#\d+)?$")
FileOf = Callable[[Path, str], tuple[Path | None, str]]
SECONDS: Json = {"type": "number", "minimum": 0}


def _size(el: Json) -> tuple[float, float]:
    w, h = el.get("_size", SIZE)
    return float(w), float(h)


DIAGRAM = Element(
    "diagram",
    "A drawspec diagram: `spec` (a drawspec document) or `src` (its .json/.yaml file);"
    " `reveal: all|nodes|edges|steps` over `dur` s from `start`, in `order`, each piece by"
    " `enter`; `<id>#<piece>` is a target of actions, the camera and connectors; `hand`,"
    " `colors`; `weight: bold` thick lines and large text. In the board's palette and fonts."
    " Needs reelspec[drawspec].",
    obj(
        [],
        spec={"type": "object", "description": "A drawspec document (kind, nodes, edges, ...)."},
        src=STR,
        reveal={"enum": list(REVEALS)},
        order={"type": "array", "items": STR},
        weight={"enum": list(WEIGHTS)},
        enter={
            "enum": list(ENTERS),
            "description": "How each piece shows: it fades in, its lines are traced, or it grows"
            " (a bar from its base, a share from the centre).",
        },
        hand={
            "type": ["boolean", "integer"],
            "description": "Drawn by hand; a number is another hand.",
        },
        colors={
            "type": "object",
            "additionalProperties": STR,
            "description": "`<piece>: <colour>` for its lines and shapes.",
        },
        start=SECONDS,
        dur=SECONDS,
        ease=EASE,
    ),
    (*COMMON, BECOME),
    example={
        "type": "diagram",
        "id": "d",
        "reveal": "nodes",
        "spec": {
            "kind": "flow",
            "nodes": [{"id": "api", "text": "API"}, {"id": "queue", "text": "Queue"}],
            "edges": [{"from": "api", "to": "queue"}],
        },
    },
    style_keys=BOX_KEYS,
    measure=_size,
)
PIECE = Element(
    "diagram-piece",
    "One piece of a `diagram`, made for each `<id>#<piece>` a timeline targets; never written.",
    obj(["of", "part"], of=STR, part=STR, width=SECONDS),
    (*COMMON, "draw"),
    example={"type": "diagram-piece", "of": "d", "part": "api"},
)
DIAGRAM_ELEMENTS = [DIAGRAM, PIECE]


def _drawspec() -> tuple[Any, str]:
    """The drawspec module, or None and why not."""
    try:
        import drawspec
    except ImportError:
        return None, f"drawspec is not installed; {HINT}"
    version = tuple(int(p) for p in re.findall(r"\d+", drawspec.__version__)[:3])
    if version < MIN_VERSION:
        return None, f"drawspec {drawspec.__version__} has no data-id groups; {HINT}"
    return drawspec, ""


def _within(seconds: float) -> AbstractContextManager[None]:
    """drawspec's time limit on the drawing in this block; none before drawspec 0.8."""
    try:
        from drawspec.deadline import within
    except ImportError:
        return nullcontext()
    return within(seconds)


def _family(spec: str) -> str | None:
    """A theme font's family name for measuring: `google:Inter:600` -> Inter; a file, None."""
    if spec.startswith(("google:", "system:")):
        return spec.split(":")[1].strip() or None
    return None if Path(spec).suffix.lower() in (".woff2", ".woff", ".ttf", ".otf") else spec


def drawspec_theme(flat: Json) -> Json:
    """The flat reelspec theme as a drawspec theme mapping (see the module docstring)."""
    colour = {k: c for k in ("ink", "line", "accent", "dim") if (c := parse_css(flat.get(k)))}
    colour = {k: c for k, c in colour.items() if c.startswith("#")}
    names = {v: k for k, v in DRAWSPEC_COLORS.items()}  # bg -> ground, line -> rule
    canvas = {names.get(k, k): c for k, c in colour.items() if k in ("ink", "line", "accent")}
    theme: Json = {"version": 1, "canvas": {"width_mode": "ink", **canvas}}
    if "accent" in colour:
        loud = {"stroke": colour["accent"]}
        theme["role"] = {"emphasis": loud, "terminal": loud}
        theme["edge_role"] = {"strong": loud}
    if "dim" in colour:
        theme.setdefault("role", {}).update(
            note={"stroke": colour["dim"]}, group={"stroke": colour["dim"]}
        )
    generic = {"sans": "sans-serif", "serif": "serif", "mono": "monospace"}
    fonts = {}
    for alias, role in DRAWSPEC_FONTS.items():
        family = _family(str(flat.get("fonts", {}).get(role, "")))
        if family:
            fonts[alias] = [
                family,
                "DejaVu " + alias.title().replace("Mono", "Sans Mono"),
                generic[alias],
            ]
    if fonts:
        theme["font"] = fonts
    return theme


def _bold(ds: Any, theme: Json) -> Json:
    """`theme` with every stroke and type size scaled for `weight: bold`."""
    loaded = ds.load_theme(theme)
    out = dict(theme)
    for key, roles in (("role", loaded.roles), ("edge_role", loaded.edge_roles)):
        out[key] = {
            name: {**theme.get(key, {}).get(name, {}), "stroke_width": r.stroke_width * BOLD_LINE}
            for name, r in roles.items()
        }
    out["edge"] = {"head_length": loaded.edge.head_length * BOLD_TEXT}
    sizes = ("title", "heading", "body", "label")
    out["scale"] = {k: getattr(loaded.scale, k) * BOLD_TEXT for k in sizes}
    return out


def _regions(doc: Json) -> list[list[str]]:
    """The sets each region of a venn is in; none for the other kinds."""
    return [r["in"] for r in doc.get("regions", [])] if doc.get("kind") == "venn" else []


def _name_parts(svg: str, regions: list[list[str]]) -> str:
    """drawspec's SVG with every piece under a `data-id`: the one drawspec gave it, else the
    name of its item (`node:` left out; an edge's two ends; a venn's region by its sets), and
    `REST` for what belongs to no item. drawspec's own item tags are dropped."""
    ET.register_namespace("", SVG)
    root = ET.fromstring(svg)

    def name(e: ET.Element) -> str:
        key = e.get("data-ds-item", "")
        what, _, which = key.partition(":")
        if what == "region" and regions:
            return "+".join(regions[int(which)])
        if what == "edge":
            return f"{e.get('data-ds-from')}->{e.get('data-ds-to')}"
        return which if what == "node" else key or REST

    def walk(parent: ET.Element, inside: bool) -> None:
        last: ET.Element | None = None  # the group made for the element before, while it goes on
        for e in list(parent):
            tag, own = e.tag.removeprefix(f"{{{SVG}}}"), "data-id" in e.attrib
            region = e.get("data-ds-item", "").startswith("region:") and bool(regions)
            plain = tag in ("g", "a") and "data-ds-item" not in e.attrib
            if tag in KEPT or own or not (region or not (inside or plain)):
                last = None
            else:
                if last is None or last.get("data-id") != name(e):
                    last = ET.Element(f"{{{SVG}}}g", {"data-id": name(e)})
                    parent.insert(list(parent).index(e), last)
                parent.remove(e)
                last.append(e)
            walk(e, inside or own or last is not None or tag in KEPT)
            for a in [a for a in e.attrib if a.startswith("data-ds-")]:
                del e.attrib[a]

    walk(root, False)
    return ET.tostring(root, encoding="unicode")


def _facts(ds: Any, el: Json, doc: Json, theme: Json) -> str | None:
    """What `enter: grow` and a hand-drawn piece need of the shapes themselves, by piece:
    `_bases`, where one that stands for an amount starts (two points: a bar's side; one: a
    share's centre), and `_outlines`, each closed shape's clean border, for a colour inside
    the pen's strokes. The answer says what is missing: drawspec tells them from 0.8.0."""
    hand = el.get("hand", False) is not False  # 0 is a hand too
    if not (el.get("enter") == "grow" or hand):
        return None
    if not hasattr(ds, "scene_document"):
        what = "`hand`" if hand else "`enter: grow`"
        return f"{what} needs drawspec >= 0.8.0, this is {ds.__version__}; {HINT}"
    scene, fitted = (
        (f := ds.scene_document(ds.parse_document(doc), ds.load_theme(theme))).value,
        f.theme,
    )
    bases: dict[str, list[list[float]]] = {}
    outlines: dict[str, list[list[list[float]]]] = {}
    for p in scene.primitives:
        if p.item is None or isinstance(p, (ds.TextRun, ds.TextLine)):
            continue
        name = p.item.id or p.item.key.removeprefix("node:")
        if base := getattr(p, "grows_from", ()):
            bases[name] = [list(q) for q in base]
        points, closed = ds.outline(p, fitted)
        if closed and not EDGE.match(name):
            outlines.setdefault(name, []).append([list(q) for q in points])
    if el.get("enter") == "grow":
        el["_bases"] = bases
    if hand:
        el["_outlines"] = outlines
    return None


def _steps(
    parts: list[str], reveal: str, order: list[str], regions: Sequence[list[str]] = ()
) -> list[list[str]]:
    """The ids revealed together, step by step (see the module docstring)."""
    if reveal == "all":
        return [parts]
    if REST in parts:  # what belongs to no piece shows with the first of them
        first_step, *later = _steps([p for p in parts if p != REST], reveal, order, regions) or [[]]
        return [[REST, *first_step], *later]
    shared = {"+".join(r): set(r) for r in regions if len(r) > 1}
    edges = [p for p in parts if EDGE.match(p)]
    nodes = [p for p in parts if p not in edges and p not in shared]
    first = [p for p in order if p in (edges if reveal == "edges" else nodes)]
    if reveal == "edges":
        return [[*nodes, *shared], *([e] for e in dict.fromkeys(first + edges))]
    out: list[list[str]] = []
    shown: set[str] = set()
    left = list(edges)
    for node in dict.fromkeys(first + nodes):
        shown.add(node)
        now = [node, *(r for r, sets in shared.items() if node in sets and sets <= shown)]
        ready = [e for e in left if set(EDGE.match(e).groups()[:2]) <= shown]  # type: ignore[union-attr]
        left = [e for e in left if e not in ready]
        if reveal == "steps":
            back = [e for e in ready if EDGE.match(e)[1] == node]  # type: ignore[index]
            into = [e for e in ready if e not in back]
            out += [step for step in (into, now, back) if step]
        else:
            out.append([*now, *ready])
    if left:  # edges to something that is not a node of the document
        out.append(left)
    return out


def _document(el: Json, base: Path, file_of: FileOf, at: list[Any], err: Any) -> Json | None:
    if ("spec" in el) == ("src" in el):
        what = "`become`" if el.get("action") == BECOME else "a diagram"
        err(at, f"{what} takes `spec` (a drawspec document) or `src` (its file), one of them")
        return None
    if "spec" in el:
        return {"version": 1, **el["spec"]}
    if Path(el["src"]).suffix.lower() not in SUFFIXES:
        err([*at, "src"], f"{el['src']} is not a drawspec file ({', '.join(SUFFIXES)})")
        return None
    path, why = file_of(base, el["src"])
    if path is None:
        err([*at, "src"], why, "E-ASSET")
        return None
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError, RecursionError) as exc:
        why = "nested too deeply" if isinstance(exc, RecursionError) else str(exc)
        err([*at, "src"], f"{el['src']} is not JSON or YAML: {why}")
        return None
    if not isinstance(doc, dict):
        err([*at, "src"], f"{el['src']} is not a drawspec document (an object)")
        return None
    return {"version": 1, **doc}


def _theme_of(board: Json, scene: Json) -> Json:
    from reelspec.canvas import data_entry

    default = {k: v for k, v in data_entry("theme", "default").items() if k != "doc"}
    own, scene_own = board.get("theme", {}), scene.get("theme", {})
    flat: Json = default | own | scene_own
    flat["fonts"] = own.get("fonts", {}) | scene_own.get("fonts", {})
    return flat


def resolve_diagrams(board: Json, base: Path, file_of: FileOf) -> list[Any]:
    """Render each `diagram` to `_svg` with its `_parts`, `_steps`, `_size` and a `dur`;
    `spec` and `src` are consumed. Changes `board` in place (resolve's own copy)."""
    from reelspec.model import Finding, _pointer  # model imports the element registry

    out: list[Finding] = []
    ds: Any = None
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            if el.get("type") not in ("diagram", PIECE.name):
                continue
            at: list[Any] = ["scenes", i, *parts]

            def err(where: list[Any], msg: str, code: str = "E-DIAGRAM") -> None:
                found = Finding(_pointer(where), code, "error", msg, scene=i)  # noqa: B023
                if found not in out:  # one `become` may turn several diagrams
                    out.append(found)

            if el["type"] == PIECE.name:
                err(at, "a `diagram-piece` is not written: target `<diagram id>#<piece>` instead")
                continue

            if ds is None:
                ds, why = _drawspec()
                if ds is None:
                    err(at, why)
                    return out
            theme, tour = _theme_of(board, scene), el.pop("_tour", [])
            drawn = _drawn(ds, el, el, base, file_of, theme, at, err)
            if drawn:
                svg, regions = drawn.pop("_of")
                el |= drawn
                _place(el, regions, at, err)
                if "reveal" not in el and "enter" not in el:  # as before pieces had names
                    given = {*map(html.unescape, GROUP.findall(svg)), *map("+".join, regions)}
                    el["_steps"] = [[p for p in s if p in given] for s in el["_steps"]]
            for where, entry, start in _becomes(scene, el):
                there = ["scenes", i, *where]
                turned = _drawn(ds, el, dict(entry), base, file_of, theme, there, err)
                if not (turned and drawn):
                    continue
                turned.pop("_of")
                el.setdefault("_become", []).append(turned)
                el["_key"] = el["id"]
                entry.setdefault("_k", {})[el["_key"]] = len(el["_become"])
                el["_parts"] = list(dict.fromkeys([*el["_parts"], *turned["_parts"]]))
                el.setdefault("_own", el["_size"])
                el["_size"] = [max(a, b) for a, b in zip(el["_size"], turned["_size"], strict=True)]
                if start < (shown := el["start"] + el["dur"]) - 1e-6:
                    err([*there, "at"], f"the diagram is all there at {shown:g} s; turn it then")
            for name in el.get("colors", {}) if drawn else ():
                if name not in el["_parts"]:
                    names = ", ".join(el["_parts"])
                    err([*at, "colors", name], f"{name!r} is no piece of the diagram: {names}")
            _tour(el, tour, scene, at, err if drawn else None)
        for path, tl in timelines_of(scene):
            for j, entry in enumerate(tl):
                if entry.get("action") == BECOME:
                    if wrong := _untargeted(timing.targets_of(entry)):
                        aim: list[Any] = ["scenes", i, *path, j, "target"]
                        out.append(Finding(_pointer(aim), "E-DIAGRAM", "error", wrong, scene=i))
                    entry.pop("spec", None)
                    entry.pop("src", None)
        _cut(scene)
    return out


def _drawings(x: Any) -> list[str]:
    """The SVG of every diagram in `x`, those a `become` turns one into too."""
    if isinstance(x, dict):
        own = [x["_svg"]] if x.get("_svg") else []
        return own + [svg for v in x.values() for svg in _drawings(v)]
    return [svg for v in x for svg in _drawings(v)] if isinstance(x, list) else []


def maths_faces(board: Json) -> list[Json]:
    """The @font-face entry of the face drawspec sets maths in (`$x_1$` in a label), cut to
    what the board's diagrams use; none without maths, or before drawspec had the face."""
    found = [el for scene in board["scenes"] for _, el in elements_of(scene)]
    drawings = _drawings([el for el in found if el.get("type") == "diagram"])
    if not drawings:
        return []
    faces = import_module("drawspec.text.faces")
    if (family := getattr(faces, "MATH_FAMILY", None)) is None:
        return []
    signs = [
        span.text or ""
        for svg in drawings
        for span in ET.fromstring(svg).iter(f"{{{SVG}}}tspan")
        if family in span.get("font-family", "")
    ]
    rule = re.search(r"src:url\((data:[^)]+)\)", faces.font_faces({(family, "normal"): signs}))
    return [{"family": family, "src": rule[1]}] if rule else []


def _drawn(
    ds: Any, el: Json, of: Json, base: Path, file_of: FileOf, theme: Json, at: list[Any], err: Any
) -> Json | None:
    """What the page needs of the drawing of `of`, the diagram `el` itself or a `become` entry
    (its `spec` or `src` is consumed), in the diagram's look: `_svg`, `_parts`, `_size` and
    `_facts`; with drawspec's own SVG and the regions of a venn in `_of`."""
    doc, inline = _document(of, base, file_of, at, err), "spec" in of
    of.pop("spec", None)
    of.pop("src", None)  # rendered here, never inlined as an asset
    if not doc:
        return None
    if "hand" in el:
        hand = el["hand"]
        own = doc["sketch"] if isinstance(doc.get("sketch"), dict) else {}
        doc["sketch"] = {"seed": 0, **own, "on": hand is not False}
        if not isinstance(hand, bool):
            doc["sketch"]["seed"] = hand
    elif isinstance(doc.get("sketch"), dict):
        doc["sketch"] = {"seed": 0, **doc["sketch"]}  # the same hand in every render
    bold = el.get("weight") == "bold"
    asked: Json = {k: el[k] for k in ("enter", "hand") if k in el}
    svg = _render(ds, doc, theme, bold, at, inline, err, asked)
    if not svg:
        return None
    out = {k: v for k, v in asked.items() if k.startswith("_")}
    regions = _regions(doc)
    sets = [s["id"] for s in doc["sets"]] if doc.get("kind") == "venn" else []
    if bold and sets:
        out["_sets"] = sets
    named = _name_parts(svg, regions)
    names = map(html.unescape, GROUP.findall(named))
    view = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', named)
    w, h = (float(view[1]), float(view[2])) if view else SIZE
    k = min(SIZE[0] / w, SIZE[1] / h)
    out |= {"_svg": named, "_size": [round(w * k, 1), round(h * k, 1)]}
    # (a venn's emphasised region is drawn before its sets)
    return out | {"_parts": list(dict.fromkeys([*sets, *names])), "_of": (svg, regions)}


def _untargeted(targets: list[Any]) -> str | None:
    """Why a `become` cannot aim at `targets`; what names nothing is left to `check`."""
    if any(isinstance(t, str) and t.startswith("/") for t in targets):
        return "give the diagram an `id` and target that; a `become` takes no field pointer"
    named = [t for t in targets if isinstance(t, str)]
    return "the same diagram is named twice" if len(set(named)) < len(named) else None


def _becomes(scene: Json, el: Json) -> list[tuple[list[Any], Json, float]]:
    """The `become` entries aimed at the diagram `el` of `scene`, in time: (path, entry, start)."""
    from reelspec.canvas import resolve_at

    found = [
        ([*path, j], e, start + e.get("stagger", 0) * n)
        for path, tl in timelines_of(scene)
        for j, (e, (start, _)) in enumerate(zip(tl, resolve_at(tl), strict=True))
        for n, target in enumerate(timing.targets_of(e))
        if e.get("action") == BECOME and isinstance(target, str) and target == el.get("id")
    ]
    return sorted(found, key=lambda x: x[2])


def _cut(scene: Json) -> None:
    """A `diagram-piece` element beside its diagram for each `<id>#<piece>` a timeline targets,
    so that any action moves it. One that enters by itself leaves the diagram's own steps."""
    targets = [t for _, tl in timelines_of(scene) for e in tl for t in timing.targets_of(e)]
    # (`follow` keeps to a piece as it moves, so it needs one too)
    targets += [e.get("to") for _, tl in timelines_of(scene) for e in tl if e["action"] == "follow"]
    named = {t for t in targets if isinstance(t, str) and "#" in t}
    found = [(parts, el) for parts, el in elements_of(scene) if el.get("_parts") and "id" in el]
    found = [(parts, el) for parts, el in found if "_cut" not in el]  # (a map after a diagram)
    for parts, el in found:
        mine = [p for p in el["_parts"] if f"{el['id']}#{p}" in named]
        holder: Any = scene
        for key in parts[:-1]:
            holder = holder[key]
        holder += [
            {"id": f"{el['id']}#{p}", "type": "diagram-piece", "in": el["id"], "of": el["id"]}
            | {"part": p}
            for p in mine
        ]
        el["_cut"] = mine
        alone = {p for p in mine if _enters(f"{el['id']}#{p}", scene)}
        el["_steps"] = [[p for p in step if p not in alone] for step in el["_steps"]]
        if "_become" in el:
            el["_alone"] = sorted(alone)


def _enters(target: str, scene: Json) -> bool:
    """The first action on `target`, in time, is one that brings it in."""
    from reelspec.actions import ACTIONS
    from reelspec.canvas import resolve_at

    of = [
        (start, ACTIONS[e["action"]].enter)
        for _, tl in timelines_of(scene)
        for e, (start, _) in zip(tl, resolve_at(tl), strict=True)
        if target in timing.targets_of(e) and e["action"] in ACTIONS
        if e["action"] not in ("set", "animate", "boil")
    ]
    return bool(of) and min(of, key=lambda x: x[0])[1]


def _render(
    ds: Any, doc: Json, flat: Json, bold: bool, at: list[Any], inline: bool, err: Any, el: Json
) -> str | None:
    """drawspec's SVG, or None after an E-DIAGRAM. Leaves `_facts` on `el`."""
    theme = drawspec_theme(flat)
    try:
        with _within(TIME_LIMIT), warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a family not installed is measured as DejaVu
            theme = _bold(ds, theme) if bold else theme
            try:
                svg: str = ds.render(doc, theme, "inline", items=True)
            except ds.FitError:
                if not bold:
                    raise
                # the larger type is too wide for drawspec's page: a page as much wider
                wide = ds.load_theme(theme).canvas.width * BOLD_TEXT
                theme["canvas"]["width"] = wide
                svg = ds.render(doc, theme, "inline", items=True)
            loaded = ds.load_theme(theme)
            if why := _facts(ds, el, doc, theme):
                err(at, why)
                return None
    except ds.DocumentError as exc:
        for v in exc.violations:
            if inline:
                err([*at, "spec", *(p for p in v.pointer.split("/")[1:])], v.message)
            else:
                err([*at, "src"], f"{v.pointer or '/'}: {v.message}")
        return None
    except ds.DrawspecError as exc:
        err(at, f"drawspec refused the diagram: {exc}")
        return None
    except RecursionError:  # a cyclic document (YAML anchors) or one nested too deeply
        err([*at, "spec" if inline else "src"], "the document is cyclic or nested too deeply")
        return None
    unsafe = ds.check_embedding_safety(svg, loaded, "inline")
    if unsafe:
        err(at, f"the diagram's SVG is not safe to inline: {'; '.join(map(str, unsafe))}")
        return None
    return svg


def _place(el: Json, regions: list[list[str]], at: list[Any], err: Any) -> None:
    parts, reveal, order = el["_parts"], el.get("reveal", "all"), el.get("order", [])
    shared = {"+".join(r) for r in regions if len(r) > 1}  # shown with their sets, not in order
    kind = [
        p
        for p in parts
        if bool(EDGE.match(p)) == (reveal == "edges") and p not in shared and p != REST
    ]
    for j, name in enumerate(order):
        if reveal != "all" and name not in kind:
            what = "edges (from->to)" if reveal == "edges" else "nodes"
            err([*at, "order", j], f"{name!r} is none of the diagram's {what}: {', '.join(kind)}")
    el["_steps"] = _steps(parts, reveal, order, regions)
    el.setdefault("start", 0)
    el.setdefault("dur", round(STEP * len(el["_steps"]), 3))


def _tour(el: Json, tour: list[str], scene: Json, at: list[Any], err: Any) -> None:
    """The `diagram` preset's `tour` (kept as `_tour`, mapped back to the template's `tour`):
    a node the diagram lacks is E-DIAGRAM there, and its camera move zooms to the whole
    diagram instead, so it is not reported again as E-TARGET. `err` is None when the diagram
    did not render (already an E-DIAGRAM): every stop then zooms to the whole diagram."""
    nodes = [p for p in el.get("_parts", []) if not EDGE.match(p) and p != REST]
    for j, node in enumerate(tour):
        if node in nodes:
            continue
        if err:
            err([*at, "_tour", j], f"{node!r} is none of the diagram's nodes: {', '.join(nodes)}")
        for entry in scene["canvas"].get("timeline", []):
            if entry.get("to") == f"{el.get('id')}#{node}":
                entry["to"] = el["id"]


def targets(scene: Json) -> dict[str, str]:
    """`<id>#<part>` -> `diagram` for each drawn diagram and map of the scene."""
    return {
        f"{el['id']}#{p}": "diagram"
        for _, el in elements_of(scene)
        if el.get("type") in ("diagram", "map") and "id" in el
        for p in el.get("_parts", [])
    }


def arrow_lines(scene: Json, path: str) -> list[str]:
    """The arrows drawn as a line (not as a band) in the diagram that `<id>#<from>-><to>` names:
    what an element can travel `along`."""
    eid = path.partition("#")[0]
    svg = next((el.get("_svg", "") for _, el in elements_of(scene) if el.get("id") == eid), "")
    groups = re.findall(r'<g data-id="([^"]*-&gt;[^"]*)">(.*?)</g>', svg, re.DOTALL)
    line = re.compile(
        r'<path(?=[^>]* fill="none")(?![^>]* d="[^"]*[zZ]\s*")'
    )  # open, as on the page
    return [html.unescape(name) for name, drawn in groups if line.search(drawn)]


def piece_names(scene: Json, target: Any) -> list[str]:
    """The pieces of the diagram that `<id>#<piece>` speaks of; none when it is no diagram."""
    eid = target.partition("#")[0] if isinstance(target, str) and "#" in target else None
    mine = (el for _, el in elements_of(scene) if eid and el.get("id") == eid)
    return next((el["_parts"] for el in mine if el.get("_parts")), [])
