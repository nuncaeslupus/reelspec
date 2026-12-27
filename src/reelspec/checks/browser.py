"""Checks on the laid-out page, from `Session.measure()` after `timeline.load`.

The page measures every marked text node once its scene has settled (all text shown).
Nodes with an empty box (nothing shown) are skipped. A pointer and code is reported once:
the lines of a terminal read from a text file all share the pointer `/lines`.

Each check measures one locale (the board's `_locale`, else its first `locales` entry,
else `en`), and every finding carries it in `locale`.

- `E-OVERFLOW`: the text needs more room than its box (beyond `OVERFLOW_SLACK` of a line,
  which absorbs glyph overhang), or its box runs past the frame. An inline node's box is
  what its clipping ancestors leave visible, so a terminal line cut off by its panel counts.
  Past the frame counts only for what a clipping `group` or a scrolled card (`shown`: its
  window; a scrolled box's only vertically) leaves visible, so marquee items and rows
  scrolled out of view are not reported, but text past a scrolled box's sides still is.
  Text an exit hid is judged where it was last shown, not where the exit carried it.
  Text a `card` or `list` box cuts off (`clipped`: the hidden extent, beyond the slack)
  counts too, even a row hidden whole; a box a `scroll` moves cuts off nothing vertically
  (scrolling shows it), but sideways still counts.
  Any other box that hides more than `CROP_SLACK` of a line's height (`cropped`) counts too:
  a `tool-call` too short for its lines squeezes each of them.
- `E-FONT-MIN`: the font, scaled to the narrowest output (GIF width for GIF presets, else
  the frame width), is below `FONT_MIN_PX`. 12 px is the smallest size that stays
  readable in a downscaled GIF; WCAG and the platforms set no pixel floor for video.
  Canvas and overlay text is also scaled by its smallest on-screen scale (`scale`: the
  letterbox times the camera's smallest zoom); its other checks use camera scale 1.
- `E-SAFE-AREA`: the text's extent (the union of its line boxes, `text`; the box when absent)
  intersects the preset's safe-area margins (top, right, bottom, left).
- `I-SHRUNK` (info): `fit: shrink` made the text smaller so it fits (`shrunk`: its size
  before). Text that does not fit even at the minimum is `E-OVERFLOW` instead.
- `I-SCALE-CLAMPED` (info), at the knob: on a preset with a safe area, a template's `scale`
  (or `width`/`height`, or its own `w`/`h`) asked for a box larger than the safe area, so the
  box was zoomed down to fit it (`clamped`: the zoom asked for and the zoom drawn).
- `W-GLYPH-MISSING` (warning): no font draws some characters of the text (`missing`), in a
  board with `locales`.
- `W-CONTRAST` (warning): the text colour against its measured background (the page's
  background colours and filled shapes painted under the text, topmost first, composited
  down to the background) is below `CONTRAST_MIN` (WCAG 2 AA), or
  `CONTRAST_LARGE` for large text: from `LARGE_PX` up, or `LARGE_BOLD_PX` when bold (WCAG's
  18 pt and 14 pt bold, at 96 dpi). Skipped where the background is not measurable
  (a gradient or picture behind the text) or the text is transparent (gradient fill).

Element rows (`frozen`: an element's box in design px as the layout froze it, v0.7) feed
`layout_checks`, on laid-out elements only (flowed by a container or a canvas `layout:`, or
placed by a relation); boards placed by `at` alone are untouched:

- `E-OVERFLOW`: a laid-out element's box runs past its scene's safe area (the frame when
  the preset has none) by more than `FRAME_SLACK`. Only the part its scrolled ancestors
  (`scrolls`: a card a `scroll` moves) leave visible on the scroll axis counts, so a
  scrolling card's content below the fold is clipped, not overflowing; past the sides,
  or in a card nothing scrolls, it still is.
- `E-OVERFLOW` on a story element (`elements_story.STORY`), laid out or placed by `at`
  (v0.7 T13): its content reaches past its box by more than `SPILL_SLACK` (`spill`: the
  node's scroll size beyond its client size, and what it paints past its left and top edges,
  which that size leaves out; a node that clips its content spills nothing),
  e.g. a `team` whose cards cannot shrink to its width, a `kpi` suffix wider than its box.
  Story elements only: decorations (a tilted sticker, a sparkle burst) reach past their box
  by design. Not reported again when its own text already has an `E-OVERFLOW`.
- `E-OVERFLOW` on a UI kit element (`WHOLE`) `in` another, laid out or placed by `at`: the box
  it sits in cuts a side of it off by more than `SPILL_SLACK` (`cutoff`), e.g. a `composer`
  wider than its `modal`. A scrolled parent cuts nothing vertically.
- `W-EDGE` (warning, v0.7 T13): what a laid-out element paints (`ink`: its text, fills,
  borders, pictures and SVG shapes) comes closer to a frame edge than the edge margin: the
  preset's safe-area margin on that side, at least `EDGE_SHARE` of the frame's shorter side
  (`EDGE_MIN_PX` at least). The element sits flush against the edge; give its parent `pad`.
  Containers paint nothing of their own here, and an element with an `E-OVERFLOW` gets no
  `W-EDGE` too.
- `I-SMALL` (info): all that a canvas scene of two elements or more draws, together, takes less than
  `SMALL_SIDE` of the frame both ways. One small thing by itself is taken as meant.
- `W-OVERLAP` (warning): two laid-out siblings (same parent, not an `overlay`) overlap by
  more than `FRAME_SLACK` on both axes; reported on the one a relation placed, else the later.
  On a text: an opaque box of another element hides part of it, within `COVER_SHARE`, once the
  scene has settled (`covered`), however the two were placed. Layers meant to cover (a `modal`, a
  `popup`, a `callout`, a cursor) do not count.
- `W-CROWDED` (warning): a container's laid-out children reach past its content box (its box less
  `pad`): they need more room than it has, after `fit: shrink` made its text as small as
  allowed. Also a text placed by hand (`at`) in a `card` whose letters come closer to the card's
  side than `CARD_SHARE` of the frame's shorter side, unless the timeline moves either.
"""

from typing import Any

from reelspec.elements_story import STORY
from reelspec.model import Finding, Severity
from reelspec.presets import Preset, design_size, output_width

DEFAULT_LOCALE = "en"
FONT_MIN_PX = 12.0
OVERFLOW_SLACK = 0.5  # of the font size
CROP_SLACK = 0.3  # of the font size: a tight line box hides no more than that of its glyph box
# Of a text's width hidden by another element: less is a graze, more is one element put over
# another on purpose to replace it.
COVER_SHARE = (0.25, 0.8)
FRAME_SLACK = 1.0  # px, for subpixel layout
SPILL_SLACK = 2.0  # px of content past an element's box, for glyph overhang and rounding
EDGE_SHARE = 0.03  # the least margin to a frame edge, of the frame's shorter side
EDGE_MIN_PX = 12.0
SMALL_SIDE = 0.4  # of the frame each way: a scene whose drawings fit in less is lost in it
CARD_SHARE = 0.014  # the least gap between a card's side and a text placed in it by hand

# Elements that read as broken when the element they are `in` cuts a side off (a picture or a
# shape may bleed on purpose).
WHOLE = frozenset(
    {
        "agent-message",
        "bubble",
        "button",
        "card",
        "chart",
        "checklist",
        "composer",
        "connector-row",
        "consent",
        "counter",
        "diff",
        "file-tree",
        "list",
        "prompt-box",
        "search",
        "stepper",
        "table",
        "toast",
        "tool-call",
    }
)

CONTRAST_MIN = 4.5
CONTRAST_LARGE = 3.0
LARGE_PX = 24.0
LARGE_BOLD_PX = 18.66

SIDES = ("top", "right", "bottom", "left")
SEVERITY: dict[str, Severity] = {"W": "warning", "I": "info"}


def _scene(pointer: str) -> int | None:
    parts = pointer.split("/")
    return int(parts[2]) if len(parts) > 2 and parts[1] == "scenes" else None


def _overflow(m: dict[str, Any], frame: tuple[int, int]) -> str | None:
    box, need, font = m["box"], m["needed"], m["fontPx"]
    slack = OVERFLOW_SLACK * font
    if (cut := m.get("clipped")) and (cut["w"] > slack or cut["h"] > slack):
        wide, tall = cut["w"] > slack, cut["h"] > slack
        fix = ["make the box wider or the text shorter"] if wide else []
        if tall:
            fix.append(
                "a list or checklist row is 48 px tall (h >= 48 x rows; more with a bigger"
                " `size`), a card must hold its children: make the box taller or show less"
            )
        lost = " and ".join(
            [f"{cut['w']:.0f} px of the width"] * wide + [f"{cut['h']:.0f} px of the height"] * tall
        )
        return f"its card or list box cuts off {lost} of the text at {font:g}px; {'; '.join(fix)}"
    if (cut_h := m.get("cropped") or 0) > CROP_SLACK * font:
        return (
            f"{cut_h:.0f} px of the height of its text (at {font:g}px) is cut off:"
            " make the element taller, or give it less text"
        )
    if need["h"] > box["h"] + slack or need["w"] > box["w"] + slack:
        return (
            f"text needs {need['w']:.0f}x{need['h']:.0f} px at {font:g}px;"
            f" box holds {box['w']:.0f}x{box['h']:.0f}"
        )
    w, h = frame
    view = (
        m.get("shown") or m.get("page") or box
    )  # a clipping group's or scrolled card's window hides the rest
    x0, y0, x1, y1 = view["x"], view["y"], view["x"] + view["w"], view["y"] + view["h"]
    if m.get("gone") and (x1 <= 0 or y1 <= 0 or x0 >= w or y0 >= h):
        return None  # carried off the frame and faded out: it left on purpose
    if (
        view["w"] > 0
        and view["h"] > 0
        and (x0 < -FRAME_SLACK or y0 < -FRAME_SLACK or x1 > w + FRAME_SLACK or y1 > h + FRAME_SLACK)
    ):
        return (
            f"text box {box['w']:.0f}x{box['h']:.0f} px ({m['lines']} lines at {font:g}px)"
            f" runs past the {w}x{h} frame (design px, whatever size the output has)"
        )
    return None


def _safe_area(box: dict[str, float], preset: Preset) -> list[str]:
    w, h = preset.size
    top, right, bottom, left = preset.safe_area
    hits = (
        top > 0 and box["y"] < top,
        right > 0 and box["x"] + box["w"] > w - right,
        bottom > 0 and box["y"] + box["h"] > h - bottom,
        left > 0 and box["x"] < left,
    )
    return [side for side, hit in zip(SIDES, hits, strict=True) if hit]


def _luminance(rgb: list[float]) -> float:
    """WCAG 2 relative luminance of an sRGB colour (0..255 channels)."""
    lin = [c / 12.92 if c <= 10.31475 else ((c / 255 + 0.055) / 1.055) ** 2.4 * 255 for c in rgb]
    return (0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]) / 255


def _contrast(m: dict[str, Any]) -> str | None:
    color, bg = m.get("color"), m.get("bg")
    if (line := m.get("outline")) and line[3] >= 1:  # it stands on its outline, whatever is behind
        bg = line[:3]
    if not color or not bg or color[3] <= 0:
        return None
    a = color[3]
    ink = [c * a + b * (1 - a) for c, b in zip(color[:3], bg, strict=True)]
    hi, lo = sorted((_luminance(ink), _luminance(bg)), reverse=True)
    ratio = (hi + 0.05) / (lo + 0.05)
    large = m["fontPx"] >= (LARGE_BOLD_PX if m.get("bold") else LARGE_PX)
    need = CONTRAST_LARGE if large else CONTRAST_MIN
    if ratio >= need:
        return None
    return (
        f"text contrast {ratio:.2f}:1 against its background at {m['fontPx']:g}px; needs {need:g}:1"
    )


def _past(b: list[float], safe: dict[str, float]) -> list[str]:
    x0, y0, x1, y1 = safe["x"], safe["y"], safe["x"] + safe["w"], safe["y"] + safe["h"]
    hits = (
        b[1] < y0 - FRAME_SLACK,
        b[0] + b[2] > x1 + FRAME_SLACK,
        b[1] + b[3] > y1 + FRAME_SLACK,
        b[0] < x0 - FRAME_SLACK,
    )
    return [side for side, hit in zip(SIDES, hits, strict=True) if hit]


def _visible(row: dict[str, Any], by_ptr: dict[str, dict[str, Any]]) -> list[float] | None:
    """The part of a row's frozen box its scrolled ancestors (`scrolls`) leave visible on the
    scroll axis (vertical), as [x, y, w, h]; None when they hide it whole (content below a
    scrolling card's fold). Sideways nothing is forgiven: scrolling never shows that."""
    x0, y0, w, h = row["frozen"]
    x1, y1 = x0 + w, y0 + h
    up = by_ptr.get(row["parent"] or "")
    while up is not None:
        if up.get("scrolls"):
            _, by, _, bh = up["frozen"]
            y0, y1 = max(y0, by), min(y1, by + bh)
        up = by_ptr.get(up["parent"] or "")
    return [x0, y0, x1 - x0, y1 - y0] if x1 > x0 and y1 > y0 else None


def _small(rows: list[dict[str, Any]]) -> list[tuple[dict[str, Any], str]]:
    """I-SMALL: the scenes whose elements, all together, leave most of the frame empty."""
    scenes: dict[int | None, list[dict[str, Any]]] = {}
    for r in rows:
        if "/canvas/" in r["pointer"] and r.get("ink") and r.get("size"):
            scenes.setdefault(_scene(r["pointer"]), []).append(r)
    out = []
    for held in scenes.values():
        if len(held) < 2:
            continue
        inks, (fw, fh) = [r["ink"] for r in held], held[0]["size"]
        x, y = max(0, min(i[0] for i in inks)), max(0, min(i[1] for i in inks))
        w = min(fw, max(i[0] + i[2] for i in inks)) - x
        h = min(fh, max(i[1] + i[3] for i in inks)) - y
        if w < SMALL_SIDE * fw and h < SMALL_SIDE * fh:
            msg = f"all that this scene draws fits in {w / fw:.0%} x {h / fh:.0%} of the frame;"
            out.append((held[0], msg + " make the main thing bigger, or zoom in on it"))
    return out


def _name(row: dict[str, Any]) -> str:
    eid = row["element"]
    return repr(eid) if eid and not eid.startswith("_") else f"the {row['type']}"


def _edges(row: dict[str, Any]) -> list[str]:
    """The frame edges a row's ink comes closer to than the edge margin (module doc)."""
    if not row.get("ink") or not row.get("size"):
        return []
    (x, y, w, h), (fw, fh), safe = row["ink"], row["size"], row["safe"]
    least = max(EDGE_MIN_PX, EDGE_SHARE * min(fw, fh))
    margins = (
        max(safe["y"], least),
        max(fw - safe["x"] - safe["w"], least),
        max(fh - safe["y"] - safe["h"], least),
        max(safe["x"], least),
    )
    gaps = (y, fw - x - w, fh - y - h, x)
    hits = [g < m - FRAME_SLACK for g, m in zip(gaps, margins, strict=True)]
    return [side for side, hit in zip(SIDES, hits, strict=True) if hit]


def layout_checks(
    rows: list[dict[str, Any]],
    locale: str = DEFAULT_LOCALE,
    texts: tuple[str, ...] = (),
    moves: frozenset[tuple[int, str]] = frozenset(),
) -> list[Finding]:
    """E-OVERFLOW, W-EDGE, W-OVERLAP and W-CROWDED from the element rows of `measure()`
    (module doc); `texts`: pointers of text already `E-OVERFLOW`, whose element's spill is
    not reported again."""
    out: list[Finding] = []
    laid = [r for r in rows if r["laid"] and r["frozen"][2] > 0 and r["frozen"][3] > 0]
    by_ptr = {r["pointer"]: r for r in rows}

    def add(row: dict[str, Any], code: str, msg: str) -> None:
        sev: Severity = SEVERITY.get(code[0], "error")
        ptr = row["pointer"]
        out.append(Finding(ptr, code, sev, msg, locale=locale, scene=_scene(ptr)))

    for r in laid:
        if (seen := _visible(r, by_ptr)) and (sides := _past(seen, r["safe"])):
            x, y, w, h = (round(v) for v in r["frozen"])
            msg = f"laid out at [{x}, {y}, {w}, {h}], past the safe area ({', '.join(sides)});"
            add(r, "E-OVERFLOW", msg + " give it less content, a smaller size, or more room")
    over = {f.pointer for f in out}
    for r in rows:
        spill = r.get("spill") or (0, 0, 0, 0)
        if (
            r["type"] not in STORY
            or r["pointer"] in over
            or any(t.startswith(r["pointer"] + "/") for t in texts)
        ):
            continue  # story elements only; once per element
        reach = [
            f"{px:.0f} px {way}"
            for px, way in zip(spill, ("right", "down", "left", "up"), strict=True)
            if px > SPILL_SLACK
        ]
        if reach:
            x, y, w, h = (round(v) for v in r["frozen"])
            msg = f"its content reaches {' and '.join(reach)} past its box"
            msg += f" [{x}, {y}, {w}, {h}]; give it a bigger box, or less in it"
            add(r, "E-OVERFLOW", msg)
            over.add(r["pointer"])
    for r in rows:
        cut = r.get("cutoff") or (0, 0, 0, 0)
        if r["type"] not in WHOLE or r["pointer"] in over:
            continue
        lost = [
            f"{px:.0f} px on the {side}"
            for px, side in zip(cut, ("right", "bottom", "left", "top"), strict=True)
            if px > SPILL_SLACK
        ]
        if lost:
            msg = f"{_name(by_ptr[r['parent']])} cuts off {' and '.join(lost)} of it;"
            add(r, "E-OVERFLOW", msg + " make it smaller, move it, or give its parent more room")
            over.add(r["pointer"])
    for r in laid:
        if r["pointer"] not in over and r.get("inner") is None and (sides := _edges(r)):
            msg = f"what it draws touches the frame's {', '.join(sides)} edge;"
            add(r, "W-EDGE", msg + " give its container `pad`, or the canvas a padded `stack`")
    for r in rows:
        card = by_ptr.get(r["parent"] or "")
        if r["type"] != "text" or r["laid"] or r["pointer"] in over or not r.get("ink"):
            continue
        if card is None or card["type"] != "card":
            continue
        if any(t.startswith(r["pointer"] + "/") for t in texts):
            continue  # cut off by the card: said once, as `E-OVERFLOW`
        if any((_scene(e["pointer"]), e["element"]) in moves for e in (r, card)):
            continue  # it does not stay where it was measured
        (x, y, w, h), (cx, cy, cw, ch) = r["ink"], card["frozen"]
        gaps = (y - cy, cx + cw - x - w, cy + ch - y - h, x - cx)
        least = CARD_SHARE * min(r["size"])
        near = [(g, s) for g, s in zip(gaps, SIDES, strict=True) if g < least]
        if near:
            msg = " and ".join(f"{g:.0f} px from the {s}" for g, s in near)
            msg = f"its letters are {msg} of {_name(card)}; make the card bigger, or put"
            add(r, "W-CROWDED", msg + " its texts in a `stack`")
    for i, a in enumerate(laid):
        for b in laid[i + 1 :]:
            parent = by_ptr.get(a["parent"] or "")
            if a["parent"] != b["parent"] or _scene(a["pointer"]) != _scene(b["pointer"]):
                continue  # root elements have no parent: siblings only within one scene
            if parent and parent["type"] == "overlay":
                continue
            (ax, ay, aw, ah), (bx, by, bw, bh) = a["frozen"], b["frozen"]
            ow, oh = min(ax + aw, bx + bw) - max(ax, bx), min(ay + ah, by + bh) - max(ay, by)
            if ow > FRAME_SLACK and oh > FRAME_SLACK:
                moved, other = (a, b) if a["laid"] == "rel" and b["laid"] != "rel" else (b, a)
                msg = f"overlaps {_name(other)} by {ow:.0f}x{oh:.0f} px; move it, or put both"
                add(moved, "W-OVERLAP", msg + " in an `overlay` if they are meant to stack")
    for c in rows:
        if c.get("inner") is None:
            continue
        kids = [r["frozen"] for r in laid if r["parent"] == c["pointer"]]
        if not kids:
            continue
        x, y, w, h = c["inner"]
        need_w = max(k[0] + k[2] for k in kids) - min(x, *(k[0] for k in kids))
        need_h = max(k[1] + k[3] for k in kids) - min(y, *(k[1] for k in kids))
        if need_w > w + FRAME_SLACK or need_h > h + FRAME_SLACK:
            msg = f"its content needs {need_w:.0f}x{need_h:.0f} px; the box holds {w:.0f}x{h:.0f}"
            add(c, "W-CROWDED", msg + ": grow it, wrap it, or give it fewer or smaller children")
    for row, msg in _small(rows):
        add(row, "I-SMALL", msg)
    return out


def box_lines(rows: list[dict[str, Any]], board: dict[str, Any]) -> list[str]:
    """`scene/id x y w h` per element row (`check --boxes`): the scene's id, else its index;
    the element's id, else its pointer below the scene as the board wrote it."""
    from reelspec.layout import source

    out = []
    # a flow a container placed (elements_flow.py): its `<id>._box` is where it sits, its group
    # spans the canvas
    placed = {(_scene(r["pointer"]), str(r["element"])[:-5]) for r in rows
              if "frozen" in r and str(r["element"]).endswith("._box")}  # fmt: skip
    for r in rows:
        if "frozen" not in r or (_scene(r["pointer"]), r["element"]) in placed:
            continue
        i = _scene(r["pointer"]) or 0
        scene = board["scenes"][i]
        sid = scene.get("id") or str(i)
        eid = r["element"] and r["element"].removesuffix("._box")
        if not eid or eid.startswith("_"):
            eid = source(board, r["pointer"]).split("/", 3)[3]
        out.append(f"{sid}/{eid} " + " ".join(f"{round(v, 1):g}" for v in r["frozen"]))
    return out


def moved(board: dict[str, Any]) -> frozenset[tuple[int, str]]:
    """The elements, as (scene, id), that the timeline takes to another place or size: where
    they are measured is not where they stay."""
    out = set()
    for i, scene in enumerate(board["scenes"]):
        for entry in (scene.get("canvas") or {}).get("timeline") or []:
            act, new = entry.get("action"), {}
            if act == "animate" and isinstance(entry.get("to"), dict):
                new = entry["to"]
            elif act == "set":  # beside `action`, `at` is the entry's time, not a place
                new = {k: v for k, v in entry.items() if k != "at"} | (entry.get("props") or {})
            if act == "along" or new.keys() & {"at", "size", "scale"}:
                target = entry.get("target")
                out |= {(i, str(t)) for t in (target if isinstance(target, list) else [target])}
    return frozenset(out)


def browser_checks(
    measures: list[dict[str, Any]], preset: Preset, moves: frozenset[tuple[int, str]] = frozenset()
) -> list[Finding]:
    """E-OVERFLOW, E-FONT-MIN, E-SAFE-AREA and W-CONTRAST per measured text node, in page
    order, then `layout_checks` on the element rows; `moves`: see `moved`."""
    out: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    scale = output_width(preset) / preset.size[0]
    rows = [m for m in measures if "frozen" in m]
    for m in measures:
        if "frozen" in m:
            continue
        box, ptr = m["box"], m["pointer"]
        overflow = _overflow(m, preset.size)
        if box["w"] <= 0 or box["h"] <= 0:  # nothing shown: only a clipped row counts
            if not (m.get("clipped") or m.get("cropped")) or overflow is None:
                continue
            m = {**m, "text": box, "color": None}
        found: list[tuple[str, str]] = []
        if overflow is not None:
            found.append(("E-OVERFLOW", overflow))
        zoom = m.get("scale") or 1.0
        shown = m["fontPx"] * zoom * scale
        if shown < FONT_MIN_PX:
            at = f" (on-screen scale {zoom:.2f})" if zoom != 1 else ""
            msg = f"{m['fontPx']:g}px text shows at {shown:.1f}px{at}"
            msg += f" in the {output_width(preset)} px"
            msg += f" wide output; the minimum is {FONT_MIN_PX:g}px"
            if "/canvas/" in ptr or "/overlays" in ptr:
                w, h = design_size(preset)
                msg += f" (a canvas without `size` is {w}x{h} design px, shown 1:1)"
            found.append(("E-FONT-MIN", msg))
        text = m.get("text", box)
        if text["w"] > 0 and text["h"] > 0 and (sides := _safe_area(text, preset)):
            margins = ",".join(map(str, preset.safe_area))
            msg = f"text enters the {preset.name} safe-area margin ({', '.join(sides)})"
            found.append(("E-SAFE-AREA", f"{msg}; margins top,right,bottom,left = {margins} px"))
        if m.get("shrunk") and all(c != "E-OVERFLOW" for c, _ in found):
            msg = f"text shrunk from {m['shrunk']:g}px to {m['fontPx']:g}px to fit (fit: shrink)"
            found.append(("I-SHRUNK", msg))
        if missing := m.get("missing"):
            cps = ", ".join(f"U+{ord(c):04X}" for c in missing)
            found.append(("W-GLYPH-MISSING", f"no font draws {cps}; add a font that has it"))
        if (cover := m.get("covered")) and COVER_SHARE[0] <= cover["share"] <= COVER_SHARE[1]:
            msg = f"{cover['by']} covers {cover['share']:.0%} of this text at the end of the scene;"
            found.append(("W-OVERLAP", msg + " move one of them, or fade one out"))
        elif crossed := m.get("crossed"):
            msg = f"{crossed} runs through this text at the end of the scene;"
            found.append(("W-OVERLAP", msg + " move the text, or give it more room"))
        if not m.get("gone") and (contrast := _contrast(m)) is not None:
            found.append(("W-CONTRAST", contrast))
        found_at = [(ptr, code, msg) for code, msg in found]
        if k := m.get("clamped"):
            msg = f"the knob's zoom {k['asked']:g} would leave the {preset.name} safe area;"
            msg += f" drawn at {k['zoom']:.2f}"
            found_at.append((k["pointer"], "I-SCALE-CLAMPED", msg))
        locale = m.get("locale") or DEFAULT_LOCALE
        for at, code, msg in found_at:
            if (at, code) not in seen:
                seen.add((at, code))
                sev: Severity = SEVERITY.get(code[0], "error")
                out.append(Finding(at, code, sev, msg, locale=locale, scene=_scene(at)))
    locale = next((m["locale"] for m in measures if "locale" in m), DEFAULT_LOCALE)
    texts = tuple(f.pointer for f in out if f.code == "E-OVERFLOW")
    return out + layout_checks(rows, locale, texts, moves)
