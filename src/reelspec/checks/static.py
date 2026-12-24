"""Checks that need no browser: assets, variables, targets, length and size budget.

`E-ASSET` and `E-VAR` come from `resolve`. The rest run on the resolved board:

- `E-TARGET`: something names an element that does not exist. In v0.1 the targets are
  scene `id`s (unique, since later versions reference scenes by them), board card `id`s
  (unique) and the columns a card's `stages` name, and a zoom `focus` point, which must lie
  inside the picture (both coordinates in 0..1).
- `E-LENGTH`: total seconds over the preset's `max_seconds`.
- `E-SIZE-BUDGET`: estimated GIF bytes over the preset's `budget_bytes` (GIF presets only),
  video clips included (`media.media_cost`).
- `W-MEDIA-SIZE`: one video clip estimated at `media.WARN_SHARE` of that budget or more.
- `E-LAYOUT`: two nodes of a `flow` overlap, or one of its edges crosses a node, after layout
  and `at` overrides; at the node (`.../nodes/<k>`): of a pair, the one with `at` (else the
  later); of a crossing, the edge's end with `at` (else the node crossed).
- `W-CROWDED` (`check_file` only, no browser; the page's check is in `checks.browser`): a
  fixed-size `stack`, `center` or `row` whose children, sized by plugins' `measure` hooks,
  need more than it holds (see `crowded`).

Canvas scenes add `E-DUP-ID`, `E-TARGET`, `E-ACTION` and `E-TIMELINE` (see `canvas`);
`W-MOTION-CUTS` comes from `checks.motion`.

Timing uses the page's animation seconds when given, else the registry defaults.
"""

from pathlib import Path
from typing import Any

from reelspec import canvas, i18n, media, timeline
from reelspec.backgrounds import motion_cost
from reelspec.checks.motion import cut_checks
from reelspec.elements import ELEMENTS, elements_of
from reelspec.estimate import estimate_gif_bytes
from reelspec.flow_layout import Layout, edges_crossing_nodes, overlapping_nodes
from reelspec.layout import RELATIONS
from reelspec.model import Finding, parse
from reelspec.presets import DEFAULT_PRESET, load_presets, of_board
from reelspec.resolve import load_board
from reelspec.templates import CANVAS, TEMPLATES

STATIC_CODES = {"E-ASSET", "E-VAR", "E-TARGET", "E-LENGTH", "E-SIZE-BUDGET"}

Json = dict[str, Any]


def _err(pointer: str, code: str, message: str, scene: int | None = None) -> Finding:
    return Finding(pointer, code, "error", message, scene=scene)


def _board_targets(i: int, data: Json) -> list[Finding]:
    at = f"/scenes/{i}/board/data"
    out: list[Finding] = []
    seen: set[str] = set()
    columns = set(data["columns"])
    for j, card in enumerate(data["cards"]):
        if card["id"] in seen:
            msg = f"duplicate card id {card['id']!r}"
            out.append(_err(f"{at}/cards/{j}/id", "E-TARGET", msg, i))
        seen.add(card["id"])
        for k, stage in enumerate(card["stages"]):
            if stage not in columns:
                msg = f"stage {stage!r} is not a column; columns: {', '.join(data['columns'])}"
                out.append(_err(f"{at}/cards/{j}/stages/{k}", "E-TARGET", msg, i))
    return out


def target_checks(board: Json) -> list[Finding]:
    """E-TARGET: duplicate scene or card ids, unknown board columns, zoom focus off the picture."""
    out: list[Finding] = []
    ids: set[str] = set()
    for i, scene in enumerate(board["scenes"]):
        sid = scene.get("id")
        if sid is not None:
            if sid in ids:
                out.append(_err(f"/scenes/{i}/id", "E-TARGET", f"duplicate scene id {sid!r}", i))
            ids.add(sid)
        name = timeline.template_of(scene)
        fields = scene[name]
        focus = fields.get("focus") if name == "zoom" else None
        if focus is not None and not all(0 <= v <= 1 for v in focus):
            msg = f"focus {focus} is outside the picture; x and y run from 0 to 1"
            out.append(_err(f"/scenes/{i}/zoom/focus", "E-TARGET", msg, i))
        if name == "board" and isinstance(fields.get("data"), dict):
            out += _board_targets(i, fields["data"])
    return out


def layout_checks(board: Json) -> list[Finding]:
    """E-LAYOUT for each expanded `flow` (a group with `_flow`, at the flow's own index)."""
    out: list[Finding] = []
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            flow = el.get("_flow")
            if flow is None:
                continue
            lay = Layout(flow["nodes"], flow["edges"])
            moved = set(flow["moved"])
            index = {n: k for k, n in enumerate(flow["nodes"])}
            at = el.get("_ptr", parts)  # a placed flow's group is not where the board wrote it
            base = "/scenes/" + "/".join(str(p) for p in [i, *at]) + "/nodes/"

            found = [
                (a if a in moved and b not in moved else b, f"nodes {a!r} and {b!r} overlap")
                for a, b in overlapping_nodes(lay)
            ]
            for k, node in edges_crossing_nodes(lay):
                u, v = flow["ends"][k]
                end = v if v in moved else u if u in moved else node
                found.append((end, f"edge {k + 1} ({u} -> {v}) crosses node {node!r}"))
            out += [
                _err(base + str(index[n]), "E-LAYOUT", f"{msg}; move a node with `at`", i)
                for n, msg in found
            ]
    return out


AXIS = {"stack": 1, "center": 1, "row": 0}  # the axis a container's children flow along


def _size(el: Json) -> Any:
    """An element's [w, h] with no browser: a plugin's `measure` hook, else a container's own
    `size`; None when unknown (the page measures the rest)."""
    d = ELEMENTS.get(el.get("type", ""))
    if d is not None and d.measure is not None:
        return d.measure(el)
    size = el.get("size")
    if el.get("type") in AXIS and isinstance(size, list):
        return size
    return None


def crowded(board: Json) -> list[Finding]:
    """W-CROWDED without a browser (`check_file`): a `stack`, `center` or `row` with a fixed
    `size` whose flowing children, every one with a known size, need more than it holds
    along its axis, gaps and `pad` included."""
    out: list[Finding] = []
    for i, scene in enumerate(board["scenes"]):
        els = elements_of(scene)
        for parts, box in els:
            axis, size = AXIS.get(box.get("type", "")), box.get("size")
            if axis is None or not isinstance(size, list) or box.get("wrap") is True:
                continue
            kids = [el for _, el in els if el.get("in") == box.get("id")
                    and "at" not in el and "_on" not in el]  # fmt: skip
            kids = [el for el in kids if not any(k in el for k in RELATIONS)]
            sizes = [_size(el) for el in kids]
            if not kids or None in sizes:
                continue
            gap, pad = float(box.get("gap") or 0), float(box.get("pad") or 0)
            need = sum(s[axis] for s in sizes) + gap * (len(kids) - 1) + 2 * pad
            if need > size[axis] + 1:
                msg = f"its children need {need:.0f} px along it; it holds {size[axis]:g}"
                msg += ": grow it, wrap it, or give it fewer or smaller children"
                ptr = "/scenes/" + "/".join(str(p) for p in [i, *parts])
                out.append(Finding(ptr, "W-CROWDED", "warning", msg, scene=i))
    return out


def default_anim(scene: Json) -> float:
    """Animation seconds without a page: the latest timeline entry end (canvas and overlays),
    and for a template at least the registry's."""
    name = timeline.template_of(scene)
    return canvas.anim(scene) if name == CANVAS else max(TEMPLATES[name].anim, canvas.anim(scene))


def budget_checks(
    board: Json, anims: list[float] | None = None, total: float | None = None
) -> list[Finding]:
    """E-LENGTH and E-SIZE-BUDGET over `total`, the loaded page's (revealed) seconds, else the
    board timed as `pace: hold` from `anims` (the page's, else the registry defaults)."""
    name = board.get("preset", DEFAULT_PRESET)
    pointer = "/preset" if "preset" in board else ""
    p = of_board(board)
    if p is None:
        known = ", ".join(load_presets())
        return [_err(pointer, "E-SCHEMA", f"unknown preset {name!r}; presets: {known}")]
    if "_unlimited" in board:  # a style's blocks in a row (`kit show`), not a video
        return []
    if anims is None:
        anims = [default_anim(s) for s in board["scenes"]]
    times = timeline.compute(board, anims)
    if total is None:
        total = times.total
    out: list[Finding] = []
    if p.max_seconds is not None and total > p.max_seconds:
        msg = f"{total:.1f} s is longer than {p.max_seconds} s, the {name} limit"
        out.append(_err("/scenes", "E-LENGTH", msg))
    if "gif" in p.outputs:
        durs = [s.dur for s in times.scenes]
        clips = media.media_cost(board, p, durs)
        for ptr, scene, clip_bytes in clips:
            share = clip_bytes / p.budget_bytes
            if share >= media.WARN_SHARE:
                msg = f"this clip alone is about {clip_bytes / 1e6:.1f} MB of GIF ({share:.0%}"
                msg += f" of the {name} budget); trim it, shrink its box, or render MP4"
                out.append(Finding(ptr, "W-MEDIA-SIZE", "warning", msg, scene=scene))
        size = estimate_gif_bytes(p, total, motion_cost(board, durs))
        size += sum(b for _, _, b in clips)
        if size > p.budget_bytes:
            msg = f"estimated GIF {size / 1e6:.1f} MB is over the {name} budget of"
            out.append(_err(pointer, "E-SIZE-BUDGET", f"{msg} {p.budget_bytes / 1e6:g} MB"))
    return out


def static_checks(
    board: Json, anims: list[float] | None = None, total: float | None = None
) -> list[Finding]:
    """Target, length and size findings for a resolved, schema-valid board.

    Pass the page's `anims(board)` and its timeline's `total` when a page is loaded; without
    them the registry's default animation seconds stand in, timed as `pace: hold`.
    """
    if anims is None:
        anims = [default_anim(s) for s in board["scenes"]]
    found = target_checks(board) + canvas.canvas_checks(board) + budget_checks(board, anims, total)
    found += layout_checks(board)
    found += cut_checks(timeline.compute(board, anims))
    return [canvas.to_source(board, f) for f in found]


def check_file(
    path: Path, variables: dict[str, Any] | None = None, locale: str | None = None
) -> list[Finding]:
    """Resolve a board file for each locale (`locale`, else all), then run the static checks
    on each that is valid enough to time; a problem every locale shares is listed once."""
    return i18n.merge(
        _check_locale(path, variables, loc) for loc in i18n.chosen(parse(path), locale or "all")
    )


def _check_locale(path: Path, variables: dict[str, Any] | None, locale: str) -> list[Finding]:
    resolved = load_board(path, variables, locale=locale)
    if any(
        f.code in ("E-SCHEMA", "E-VERSION", "E-ELEMENT", "E-KIT", "E-BLOCK")
        for f in resolved.findings
    ):
        return resolved.findings
    board = resolved.board
    return (
        resolved.findings
        + static_checks(board)
        + [canvas.to_source(board, f) for f in crowded(board)]
    )
