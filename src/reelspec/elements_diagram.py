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
- drawspec 0.7 groups what a document names: `<g data-id="<node>">`, `<g data-id="<from>->
  <to>">` (a repeated pair `#2`, ...); one id may have several groups (an edge's label, a
  sketch's layers). `_parts` lists the ids in drawing order; `<diagram id>#<part>` is a camera,
  connector and target-field target (`targets`, used by `canvas`).
- `reveal: all | nodes | edges | steps` (default `all`) makes `_steps`, lists of ids shown
  together, `dur / len(_steps)` s apart from `start` (default `dur`: `STEP` s a step):
  `nodes` a node a step, each edge with the later of its ends; `steps` the same with the
  edges into a node a step before it (the arrow grows, then the box appears) and the edges
  from it back to nodes already shown a step after it; `edges` every
  node first, then an edge a step. `order` lists the nodes (edges for `edges`) to go first,
  the rest follow in drawing order; an id it names that is no such part is `E-DIAGRAM`.
- A venn's regions get parts too (`_regions`): what one set holds alone is part of that set's
  own id, what several share is `<set>+<set>` (as its `in` lists them) and shows with the last
  of its sets.
- `weight: bold` draws for a video seen small or over footage: every stroke `BOLD_LINE` and
  every type size `BOLD_TEXT` times drawspec's, bold text with a soft shadow and
  closed shapes on a translucent fill, both in the ground's colour, and each set of a venn in a
  palette colour of its own over a light tint of it (`_sets`).
"""

import html
import re
import warnings
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import Any

import yaml

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.palettes import parse_css
from reelspec.styles import BOX_KEYS
from reelspec.templates import DRAWSPEC_COLORS, DRAWSPEC_FONTS, EASE, STR, Json, obj

MIN_VERSION = (0, 7, 0)
HINT = "install it with: pip install 'reelspec[drawspec]' (drawspec >= 0.7.0, Python >= 3.12)"
REVEALS = ("all", "nodes", "edges", "steps")
SUFFIXES = (".json", ".yaml", ".yml")
WEIGHTS = ("normal", "bold")
BOLD_LINE, BOLD_TEXT = 2.4, 1.6
TIME_LIMIT = 30.0  # s to draw one diagram; far above any real one, also on a slow machine
STEP = 0.6  # s a reveal step when no `dur` is given
SIZE = (960.0, 560.0)  # the most a diagram takes when its box is not given
GROUP = re.compile(r'<[a-z]+ data-id="([^"]*)"')
REGION = re.compile(r' data-ds-item="region:(\d+)"')
TAG = re.compile(r"<[a-zA-Z][^>]*>")
DS_ITEM = re.compile(r' data-ds-[a-z-]+="[^"]*"')
EDGE = re.compile(r"^(.*?)->(.*?)(?:#\d+)?$")
FileOf = Callable[[Path, str], tuple[Path | None, str]]
SECONDS: Json = {"type": "number", "minimum": 0}


def _size(el: Json) -> tuple[float, float]:
    w, h = el.get("_size", SIZE)
    return float(w), float(h)


DIAGRAM = Element(
    "diagram",
    "A drawspec diagram: `spec` (a drawspec document) or `src` (its .json/.yaml file);"
    " `reveal: all|nodes|edges|steps` over `dur` s from `start`, in `order`; `<id>#<node>`"
    " is a camera and connector target; `weight: bold` thick lines and large text. In the"
    " board's palette and fonts. Needs reelspec[drawspec].",
    obj(
        [],
        spec={"type": "object", "description": "A drawspec document (kind, nodes, edges, ...)."},
        src=STR,
        reveal={"enum": list(REVEALS)},
        order={"type": "array", "items": STR},
        weight={"enum": list(WEIGHTS)},
        start=SECONDS,
        dur=SECONDS,
        ease=EASE,
    ),
    COMMON,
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
DIAGRAM_ELEMENTS = [DIAGRAM]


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


def _name_regions(svg: str, regions: list[list[str]]) -> str:
    """drawspec's item tags of a venn's regions as the `data-id` it does not give them."""

    def name(m: re.Match[str]) -> str:
        return f' data-id="{html.escape("+".join(regions[int(m[1])]))}"'

    return TAG.sub(lambda tag: DS_ITEM.sub("", REGION.sub(name, tag[0])), svg)


def _steps(
    parts: list[str], reveal: str, order: list[str], regions: Sequence[list[str]] = ()
) -> list[list[str]]:
    """The ids revealed together, step by step (see the module docstring)."""
    if reveal == "all":
        return [parts]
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
        err(at, "a diagram takes `spec` (a drawspec document) or `src` (its file), one of them")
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
            if el.get("type") != "diagram":
                continue
            at: list[Any] = ["scenes", i, *parts]

            def err(where: list[Any], msg: str, code: str = "E-DIAGRAM") -> None:
                out.append(Finding(_pointer(where), code, "error", msg, scene=i))  # noqa: B023

            if ds is None:
                ds, why = _drawspec()
                if ds is None:
                    err(at, why)
                    return out
            doc, inline = _document(el, base, file_of, at, err), "spec" in el
            el.pop("spec", None)
            el.pop("src", None)  # rendered here, never inlined as an asset
            tour = el.pop("_tour", [])
            bold = el.get("weight") == "bold"
            svg = doc and _render(ds, doc, _theme_of(board, scene), bold, at, inline, err)
            if doc and svg:
                regions = _regions(doc)
                sets = [s["id"] for s in doc["sets"]] if doc.get("kind") == "venn" else []
                if bold and sets:
                    el["_sets"] = sets
                _place(el, _name_regions(svg, regions) if sets else svg, regions, sets, at, err)
            _tour(el, tour, scene, at, err if svg else None)
    return out


def _render(
    ds: Any, doc: Json, flat: Json, bold: bool, at: list[Any], inline: bool, err: Any
) -> str | None:
    """drawspec's SVG, or None after an E-DIAGRAM."""
    theme = drawspec_theme(flat)
    try:
        with _within(TIME_LIMIT), warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a family not installed is measured as DejaVu
            theme = _bold(ds, theme) if bold else theme
            items = doc.get("kind") == "venn"  # a venn's regions are known only by these tags
            try:
                svg: str = ds.render(doc, theme, "inline", items=items)
            except ds.FitError:
                if not bold:
                    raise
                # the larger type is too wide for drawspec's page: a page as much wider
                wide = ds.load_theme(theme).canvas.width * BOLD_TEXT
                theme["canvas"]["width"] = wide
                svg = ds.render(doc, theme, "inline", items=items)
            loaded = ds.load_theme(theme)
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


def _place(
    el: Json, svg: str, regions: list[list[str]], sets: list[str], at: list[Any], err: Any
) -> None:
    drawn = [html.unescape(g) for g in GROUP.findall(svg)]
    parts = list(dict.fromkeys([*sets, *drawn]))  # an emphasised region is drawn before its sets
    reveal, order = el.get("reveal", "all"), el.get("order", [])
    shared = {"+".join(r) for r in regions if len(r) > 1}  # shown with their sets, not in order
    kind = [p for p in parts if bool(EDGE.match(p)) == (reveal == "edges") and p not in shared]
    for j, name in enumerate(order):
        if reveal != "all" and name not in kind:
            what = "edges (from->to)" if reveal == "edges" else "nodes"
            err([*at, "order", j], f"{name!r} is none of the diagram's {what}: {', '.join(kind)}")
    view = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg)
    w, h = (float(view[1]), float(view[2])) if view else SIZE
    k = min(SIZE[0] / w, SIZE[1] / h)
    el.update(_svg=svg, _parts=parts, _size=[round(w * k, 1), round(h * k, 1)])
    el["_steps"] = _steps(parts, reveal, order, regions)
    el.setdefault("start", 0)
    el.setdefault("dur", round(STEP * len(el["_steps"]), 3))


def _tour(el: Json, tour: list[str], scene: Json, at: list[Any], err: Any) -> None:
    """The `diagram` preset's `tour` (kept as `_tour`, mapped back to the template's `tour`):
    a node the diagram lacks is E-DIAGRAM there, and its camera move zooms to the whole
    diagram instead, so it is not reported again as E-TARGET. `err` is None when the diagram
    did not render (already an E-DIAGRAM): every stop then zooms to the whole diagram."""
    nodes = [p for p in el.get("_parts", []) if not EDGE.match(p)]
    for j, node in enumerate(tour):
        if node in nodes:
            continue
        if err:
            err([*at, "_tour", j], f"{node!r} is none of the diagram's nodes: {', '.join(nodes)}")
        for entry in scene["canvas"].get("timeline", []):
            if entry.get("to") == f"{el.get('id')}#{node}":
                entry["to"] = el["id"]


def targets(scene: Json) -> dict[str, str]:
    """`<diagram id>#<part>` -> `diagram` for each rendered diagram of the scene."""
    return {
        f"{el['id']}#{p}": "diagram"
        for _, el in elements_of(scene)
        if el.get("type") == "diagram" and "id" in el
        for p in el.get("_parts", [])
    }
