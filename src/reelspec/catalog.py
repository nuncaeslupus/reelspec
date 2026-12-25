"""Discovery (v0.6 R44): the catalogue of looks and parts as data, and the verbs that print it.

- `reelspec options [PART] [--json]`: every part a look is made of, one line per entry
  (`name — doc [tags]`); with `PART`, that part's knobs as `key: range (default) — doc`.
  `--json` is the whole catalogue (or the part) with every entry's source: `built-in`,
  `project <file>` (see `parts`) or the plugin that registered it (see `plugins`).
- `reelspec tune BOARD`: the board's current choice per part and where it comes from, the 3
  nearest alternatives (most shared tags with the current entry and the theme, then the
  nearest in catalogue order), the 3 dial moves that change the most knobs, and the command
  that scaffolds your own.
- `reelspec new KIND NAME [--root DIR]`: a commented skeleton in the project folder of DIR
  (the nearest `reelspec.toml`, made in DIR when there is none): a data part (`theme`,
  `palette`, `background`, `skin`, `typeset`) as `<parts dir>/<kind>s/NAME.yaml`, or a code
  plugin (`element`, `action`) as `plugins/NAME/` listed under `[plugins] paths`. Values in
  a skeleton are copied from a built-in, so it passes `check` as written.
- `reelspec looks BOARD -o sheet.png [--themes a,b] [--dial energy=0,1]`: one tile per theme
  and dial setting (default: the board's theme and its 3 nearest alternatives).

Knob ranges and defaults come from the registries the resolver checks against (`look`,
`typesets`, `backgrounds`, `elements_frames.SKIN_KNOBS`, the storyboard schema); the docs
lines the schema lacks are kept here in `DOCS`.
"""

import argparse
import itertools
import json
import re
import sys
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from reelspec import kits, palettes, plugins, trust, typesets
from reelspec.actions import ACTIONS
from reelspec.backgrounds import BACKGROUNDS, FIELDS, MEDIA_KNOBS
from reelspec.backgrounds import knobs as bg_knobs
from reelspec.canvas import data_entry, registry_names
from reelspec.elements import ELEMENTS
from reelspec.elements_frames import SKIN_KNOBS
from reelspec.elements_story import STORY_ELEMENTS
from reelspec.layout import CONTAINERS, RELATIONS, ROOTS, SLOTS
from reelspec.look import DIAL_MAP, KNOB_BOUNDS, KNOB_ENUMS, PART_KNOBS, dial_value, selector
from reelspec.parts import CONFIG, Project, _inside, find_config, load_project
from reelspec.presets import load_presets
from reelspec.resolvers import RESOLVERS
from reelspec.styles import MOTION_PROFILES, STYLE_KEYS, SURFACES
from reelspec.templates import DIALS, TRANSITIONS, Json, build_schema

VERBS = ("options", "tune", "new", "looks")
LOOK_PARTS = ("theme", "palette", "type", "background", "surface", "shape", "motion", "density")
BLOCKS = ("skin", "style", "preset", "transition", "element", "action", "resolver", "check")
PARTS = (*LOOK_PARTS, *BLOCKS)
NAMED = ("skin", "style", "transition", "check")  # named in the whole listing
TUNED = ("theme", "palette", "type", "background", "surface", "motion")  # parts with names
DATA_KINDS = ("theme", "palette", "background", "skin", "typeset")
CODE_KINDS = ("element", "action")
NEW_KINDS = (*DATA_KINDS, *CODE_KINDS)
NAME = re.compile(r"[a-z][a-z0-9-]{0,39}")
DEFAULT_THEME = "default"
SHORT_TAGS = 3  # tags per entry in the whole listing (all of them with PART and in JSON)

# How a part is set on a board; the line under its heading.
HOW = {
    "theme": "theme: NAME or {name: NAME, DIAL: VALUE, PART: ...}",
    "palette": "theme: {palette: NAME}",
    "type": "theme: {type: {set: NAME}}",
    "background": "theme: {background: {type: NAME}}",
    "surface": "theme: {surface: NAME}",
    "shape": "theme: {shape: {...}}",
    "motion": "theme: {motion: {profile: NAME}}",
    "density": "theme: {density: NAME}",
    "skin": "a frame's skin: NAME or {extends: NAME, ...knobs}",
    "style": "styles: {TYPE|.class|#id: {key: value}} or styles: NAME",
    "preset": "preset: NAME",
    "transition": "transition: NAME",
    "element": "canvas elements: {type: NAME}; `describe NAME` for fields",
    "action": "timeline: {action: NAME}; `describe NAME` for params",
    "resolver": "{{NAME ARG}} in any text",
    "check": "runs in `check`",
}
# Placing and filling a board (v0.7): the names an agent reaches for before `at`, one line
# each in the whole listing; their fields are in `describe NAME`.
CONTAINER_KEYS = ("gap", "pad", "align", "justify", "wrap", "size")
VIDEO_KNOBS = ("trim", "speed", "loop")
BOARD = {
    "layout": (f"canvas: {{layout: NAME}}; page slots: {', '.join(SLOTS)}", list(ROOTS)),
    "containers": (
        f"children in `items:` or `in: ID`; keys: {', '.join(CONTAINER_KEYS)}",
        list(CONTAINERS),
    ),
    "relations": ("ID on any element (align: {to, edge}), with `gap`", [*RELATIONS, "align"]),
    "media": (
        f"image, video, their backgrounds; video: {', '.join(VIDEO_KNOBS)}",
        list(MEDIA_KNOBS),
    ),
    "story": (
        "elements; `describe element:NAME`",
        [e.name for e in STORY_ELEMENTS] + ["diagram"],
    ),
}
SURFACE_DOCS = {
    "soft": "Soft drop shadows, no borders (the base look).",
    "flat": "No shadows, hairline borders.",
    "hard": "Thick ink outlines, offset block shadows, uppercase headings.",
    "glass": "Frosted translucent panels over the background.",
    "glow": "Neon outlines and glowing headings.",
    "outline": "Drafting lines, no shadows.",
    "pop": "Rounded, chunky, coloured drop shadows.",
}
TRANSITION_DOCS = {
    "cut": "The next scene at once.",
    "fade": "One scene shows through the other; texts in the same place mix.",
    "slide": "The next scene slides in over the last.",
    "zoom": "The next scene grows in from the middle.",
    "wipe": "An edge crosses the frame and uncovers the next scene.",
    "push": "The next scene pushes the last one out.",
    "iris": "A circle opens on the next scene.",
    "blinds": "Strips open like blinds.",
    "flip": "The frame turns over in 3D.",
    "zoom-blur": "A fast zoom with blur, energetic.",
    "pixelate": "Both scenes break into blocks.",
    "fade-through": "One scene leaves before the next comes; for scenes full of text.",
    "wave": "The next scene rises like water.",
}
DIAL_DOCS = {
    "tone": "The palette's light or dark roles.",
    "contrast": "Panel stroke and pattern strength.",
    "density": "Spacing and text size: compact, normal, airy.",
}
DOCS = {
    ("palette", "primary"): "Main colour (hex): accent and the primary.50-900 ramp.",
    ("palette", "secondary"): "accent2 and secondary.N (default: primary's hue + 150°).",
    ("palette", "neutral"): "Greys for bg, panel, ink, dim and neutral.N.",
    ("palette", "accents"): "More accent colours.",
    ("palette", "bg"): "Brand-coloured ground: primary, secondary, a ramp step or a CSS colour.",
    ("palette", "roles"): "Set roles directly: bg, panel, ink, dim, accent, ...",
    ("type", "set"): "A type set listed above.",
    ("type", "scale"): "Heading size multiplier.",
    ("type", "weight"): "Heading and body weight.",
    ("shape", "radius"): "Corner radius in px.",
    ("shape", "stroke"): "Panel border width in px.",
    ("shape", "corner"): "Corner style.",
    ("surface", "style"): "A surface listed above.",
    ("surface", "blur"): "Backdrop blur in px.",
    ("surface", "opacity"): "Panel opacity.",
    ("surface", "border"): "Border colour: a role, primary.300 or CSS.",
    ("surface", "elevation"): "Shadow depth.",
    ("density", "gap"): "Px between items.",
    ("density", "padding"): "Px inside panels.",
    ("density", "text_scale"): "Text size multiplier.",
}


@dataclass(frozen=True)
class Entry:
    name: str
    doc: str = ""
    tags: tuple[str, ...] = ()
    source: str = plugins.BUILTIN
    group: str = ""  # a skin's frame kind


@dataclass
class Part:
    name: str
    how: str
    knobs: dict[str, dict[str, Json]] = field(default_factory=dict)  # group -> key -> knob
    entries: list[Entry] = field(default_factory=list)

    def get(self, name: Any) -> Entry | None:
        return next((e for e in self.entries if e.name == name), None)


# --- knobs ------------------------------------------------------------------------------------


def _knob(frag: Json, doc: str = "", default: Any = None) -> Json:
    """A knob from a schema fragment: type, range or enum, default and doc."""
    out: Json = {"type": _type(frag)}
    if "minimum" in frag or "maximum" in frag:
        out["range"] = [frag.get("minimum"), frag.get("maximum")]
    if "enum" in frag:
        out["enum"] = list(frag["enum"])
    default = frag.get("default") if default is None else default
    if default is not None:
        out["default"] = default
    out["doc"] = doc or frag.get("description", "")
    return out


def _type(frag: Json) -> str:
    if "enum" in frag:
        return "enum"
    if "anyOf" in frag:
        return " | ".join(_type(f) for f in frag["anyOf"])
    if frag.get("type") == "array":
        return f"list of {_type(frag.get('items', {}))}"
    return str(frag.get("type", "any"))


def _part_knobs(part: str) -> dict[str, Json]:
    """Knobs of the look parts the resolver checks (`look.PART_KNOBS`, bounds and enums)."""
    out = {}
    for key in PART_KNOBS[part]:
        frag: Json = {"type": "string"}
        if (part, key) in KNOB_BOUNDS:
            low, high = KNOB_BOUNDS[(part, key)]
            frag = {"type": "number", "minimum": low, **({"maximum": high} if high else {})}
        elif (part, key) in KNOB_ENUMS:
            frag = {"enum": KNOB_ENUMS[(part, key)]}
        elif part == "type" and key == "scale":
            frag = {"type": "number", "minimum": typesets.SCALE[0], "maximum": typesets.SCALE[1]}
        elif part == "type" and key == "weight":
            frag = {"enum": list(typesets.WEIGHTS)}
        doc = DOCS.get((part, key)) or f"The {key} font: a family or google:Family:weights."
        out[key] = _knob(frag, doc)
    return out


def _dial_knobs() -> dict[str, Json]:
    out = {}
    for dial, values in DIALS.items():
        frag: Json = {"enum": values} if values else {"type": "number", "minimum": 0, "maximum": 1}
        doc = DIAL_DOCS.get(dial) or f"Moves {', '.join(DIAL_MAP[dial])}."
        if not values:
            doc += " Also low, medium, high."
        out[dial] = _knob(frag, doc)
    return out


def _theme_props() -> Json:
    props: Json = build_schema()["$defs"]["theme"]["properties"]
    return props


def _skin_knob(spec: Json) -> Json:
    knob = {k: v for k, v in spec.items() if k != "keys"}
    if "keys" in spec:
        knob["type"] = f"{spec['type']} of {', '.join(spec['keys'])}"
    return knob


# --- the catalogue ----------------------------------------------------------------------------


def _source(kind: str, name: str) -> str:
    return plugins.OWNERS.get((kind, name), plugins.BUILTIN)


def _tags(entry: Any) -> tuple[str, ...]:
    tags = entry.get("tags", []) if isinstance(entry, dict) else []
    return tuple(str(t) for t in tags) if isinstance(tags, list) else ()


def _doc(entry: Any) -> str:
    return str(entry.get("doc", "")) if isinstance(entry, dict) else ""


def _with_project(entries: list[Entry], project: Project, kind: str) -> list[Entry]:
    """Built-in entries with the project's parts of `kind`: a project name replaces the
    built-in it shadows, in its place; new names follow."""
    own = {
        name: Entry(name, _doc(p.entry), _tags(p.entry), p.source, str(p.entry.get("kind", "")))
        for name, p in project.parts.get(kind, {}).items()
    }
    out = [own.pop(e.name, e) for e in entries]
    return out + list(own.values())


def catalogue(base: Path) -> dict[str, Part]:
    """Every part with its knobs and entries, for a board (or the working directory) in
    `base`: built-ins, the project folder's parts and loaded plugins."""
    project = load_project(base)
    props = _theme_props()
    motion = props["motion"]["anyOf"][1]["properties"]
    palette = props["palette"]["anyOf"][1]["properties"]
    themes = [
        Entry(n, _doc(data_entry("theme", n)), _tags(data_entry("theme", n)))
        for n in registry_names()["theme"]
    ]
    skins = [
        Entry(n, _doc(e), group=str(e.get("kind", "")))
        for n in registry_names()["skin"]
        for e in [data_entry("skin", n)]
    ]
    density = {
        v: ", ".join(f"{k.split('.')[1]} {vals[i]}" for k, vals in DIAL_MAP["density"].items())
        for i, v in enumerate(DIALS["density"] or [])
    }
    parts = [
        Part(
            "theme", HOW["theme"], {"dials": _dial_knobs()}, _with_project(themes, project, "theme")
        ),
        Part(
            "palette",
            HOW["palette"],
            {"": {k: _knob(palette[k], DOCS[("palette", k)]) for k in palettes.SOURCES}}
            | {"more": {k: _knob(palette[k], DOCS[("palette", k)]) for k in ("accents", "roles")}},
            _with_project(
                [
                    Entry(n, _doc(palettes.builtin(n)), _tags(palettes.builtin(n)))
                    for n in palettes.builtin_names()
                ],
                project,
                "palette",
            ),
        ),
        Part(
            "type",
            HOW["type"],
            {"": _part_knobs("type")},
            _with_project(
                [
                    Entry(n, _doc(typesets.builtin(n)), _tags(typesets.builtin(n)))
                    for n in typesets.builtin_names()
                ],
                project,
                "typeset",
            ),
        ),
        Part(
            "background",
            HOW["background"],
            {
                "every type": {k: _knob(FIELDS[k]) for k in bg_knobs("solid")},
                "some types": {
                    k: _knob(
                        FIELDS[k], f"{FIELDS[k].get('description', '')} Types: {', '.join(t)}."
                    )
                    for k in FIELDS
                    if k not in ("type", *bg_knobs("solid"))
                    for t in [[n for n in BACKGROUNDS if k in bg_knobs(n)]]
                },
            },
            _with_project(
                [
                    Entry(b.name, b.doc, source=_source("background", b.name))
                    for b in BACKGROUNDS.values()
                ],
                project,
                "background",
            ),
        ),
        Part(
            "surface",
            HOW["surface"],
            {"": _part_knobs("surface")},
            [Entry(s, SURFACE_DOCS.get(s, "")) for s in SURFACES],
        ),
        Part("shape", HOW["shape"], {"": _part_knobs("shape")}),
        Part(
            "motion",
            HOW["motion"],
            {"": {k: _knob(v) for k, v in motion.items() if k != "profile"}},
            [Entry(n, p.doc) for n, p in MOTION_PROFILES.items()],
        ),
        Part(
            "density",
            HOW["density"],
            {"": _part_knobs("density")},
            [
                Entry(n, doc if n != "normal" else "The theme's own spacing.")
                for n, doc in density.items()
            ],
        ),
        Part(
            "skin",
            HOW["skin"],
            {k: {n: _skin_knob(s) for n, s in knobs.items()} for k, knobs in SKIN_KNOBS.items()},
            _with_project(skins, project, "skin"),
        ),
        Part(
            "style",
            HOW["style"],
            {"": {k: _knob(v) for k, v in STYLE_KEYS.items()}},
            _with_project([], project, "style"),
        ),
        Part(
            "preset",
            HOW["preset"],
            entries=_with_project(
                [
                    Entry(
                        p.name,
                        f"{p.size[0]}x{p.size[1]}, {p.fps} fps, {'+'.join(p.outputs)}",
                        source=_source("preset", p.name),
                    )
                    for p in load_presets().values()
                ],
                project,
                "preset",
            ),
        ),
        Part(
            "transition",
            HOW["transition"],
            entries=[
                Entry(t, TRANSITION_DOCS.get(t, ""), source=_source("transition", t))
                for t in TRANSITIONS
            ],
        ),
        Part(
            "element",
            HOW["element"],
            entries=[
                Entry(e.name, e.doc, source=_source("element", e.name)) for e in ELEMENTS.values()
            ],
        ),
        Part(
            "action",
            HOW["action"],
            entries=[
                Entry(a.name, a.doc, source=_source("action", a.name)) for a in ACTIONS.values()
            ],
        ),
        Part(
            "resolver",
            HOW["resolver"],
            entries=[
                Entry(r.name, r.doc, source=_source("resolver", r.name)) for r in RESOLVERS.values()
            ],
        ),
        Part(
            "check",
            HOW["check"],
            entries=[
                Entry(c.name, c.doc, source=_source("check", c.name))
                for c in plugins.CHECKS.values()
            ],
        ),
    ]
    return {p.name: p for p in parts}


# --- options ----------------------------------------------------------------------------------


def _span(knob: Json) -> str:
    if "enum" in knob:
        return "|".join(map(str, knob["enum"]))
    if "range" in knob:
        low, high = knob["range"]
        return f"{low}-{high}" if high is not None else f">={low}"
    return str(knob["type"])


def _entry_line(e: Entry, most_tags: int = 9) -> str:
    tags = f" [{', '.join(e.tags[:most_tags])}]" if e.tags else ""
    where = "" if e.source == plugins.BUILTIN else f" ({e.source})"
    group = f" ({e.group})" if e.group else ""
    return f"  {e.name}{group}{' — ' + e.doc if e.doc else ''}{tags}{where}"


def options_text(cat: dict[str, Part], part: str | None = None) -> str:
    """The whole catalogue, one line per entry (`part`: that part, with its knobs)."""
    if part is not None:
        p = cat[part]
        lines = [f"{p.name} ({len(p.entries)}): {p.how}", *map(_entry_line, p.entries)]
        for group, knobs in p.knobs.items():
            lines.append(f"knobs{' (' + group + ')' if group else ''}:")
            for key, k in knobs.items():
                default = f" ({k['default']})" if k.get("default") is not None else ""
                lines.append(f"  {key}: {_span(k)}{default} — {k['doc']}")
        lines.append(_add_own(part))
        return "\n".join(lines) + "\n"
    lines = ["Parts of a look. `options PART`: its knobs; `tune BOARD`: what to change."]
    for p in cat.values():
        if p.name in LOOK_PARTS:
            spans = p.name == "theme"  # the dials: the first thing to move
            listed = ", ".join(
                f"{k} {_span(v)}" if spans else k for g in p.knobs.values() for k, v in g.items()
            )
            lines.append(f"{p.name}: {p.how}; knobs: {listed}")
            lines += (_entry_line(e, SHORT_TAGS) for e in p.entries)
        elif p.name in NAMED:
            names = ", ".join(e.name for e in p.entries) or "none yet"
            lines.append(f"{p.name} ({len(p.entries)}): {names}")
        else:  # long lists: the added ones by name, the built-ins behind `options PART`
            added = [e.name for e in p.entries if e.source != plugins.BUILTIN]
            lines.append(
                f"{p.name} ({len(p.entries)}): {', '.join([*added, f'`options {p.name}`'])}"
            )
    lines += (f"{key}: {', '.join(names)} — {how}" for key, (how, names) in BOARD.items())
    kinds = "|".join(NEW_KINDS)
    lines.append(f"Add your own: reelspec new {kinds} NAME (project folder, no code change).")
    return "\n".join(lines) + "\n"


def _add_own(part: str) -> str:
    kind = "typeset" if part == "type" else part
    if kind in NEW_KINDS:
        return f"add your own: reelspec new {kind} NAME"
    return f"tune its knobs: reelspec options {part}"


def options_json(cat: dict[str, Part], part: str | None = None) -> Json:
    chosen = [cat[part]] if part else list(cat.values())
    board = {} if part else {"board": {k: {"how": h, "names": n} for k, (h, n) in BOARD.items()}}
    return {"parts": {p.name: asdict(p) for p in chosen}, **board}


# --- tune -------------------------------------------------------------------------------------


def _theme_entry(name: str, project: Project) -> Json:
    """A built-in or project theme with what it extends under it (project themes only)."""
    part = project.get("theme", name)
    if part is None:
        return dict(data_entry("theme", name)) if name in registry_names()["theme"] else {}
    parent = part.entry.get("extends")
    under = _theme_entry(parent, project) if isinstance(parent, str) and parent != name else {}
    return {**under, **part.entry}


def _value(part: str, raw: Any) -> str | None:
    """The entry name a theme key sets: `palette: ocean`, `type: {set: slab}`, ..."""
    key = {"type": "set", "background": "type", "surface": "style", "motion": "profile"}
    if isinstance(raw, str) and part != "type":
        return raw
    if isinstance(raw, dict):
        got = raw.get(key.get(part, ""))
        return got if isinstance(got, str) else "inline"
    return None


def current(board: Json, base: Path) -> tuple[dict[str, tuple[str, str]], Json, Json]:
    """Per tuned part (current value, where it comes from), the theme entry and the dials
    in force, for a board's `theme`."""
    project = load_project(base)
    raw = board.get("theme")
    if raw is not None and not isinstance(raw, (str, dict)):
        raise ValueError(f"theme must be a name or a mapping, got {raw!r}")
    obj: Json = {"name": raw} if isinstance(raw, str) else dict(raw or {})
    key = selector(obj, project.names("theme"))
    name = obj.get(key) if key else None
    name = name if isinstance(name, str) else (DEFAULT_THEME if raw is None else None)
    theme = _theme_entry(name, project) if name else {}
    if name is None:
        source = "inline"
    elif project.get("theme", name):
        source = project.parts["theme"][name].source
    else:
        source = "built-in" if theme else f"file {name}"
    out = {"theme": (name or "inline", source)}
    for part in TUNED[1:]:
        own, base_value = _value(part, obj.get(part)), _value(part, theme.get(part))
        if own is not None:
            out[part] = (own, "board")
        elif base_value is not None:
            out[part] = (base_value, f"theme {name}")
        else:
            out[part] = ("theme's own" if part != "surface" else "soft", f"theme {name}")
    dials = {**theme.get("dials", {}), **{d: obj[d] for d in DIALS if d in obj}}
    return out, theme, {d: dial_value(d, v) for d, v in dials.items()}


def nearest(part: Part, now: str, tags: set[str], n: int = 3) -> list[str]:
    """The `n` entries nearest `now`: most tags shared with `tags` (the current entry's and
    the theme's), then nearest in catalogue order."""
    names = [e.name for e in part.entries]
    at = names.index(now) if now in names else 0

    def score(i: int) -> tuple[float, int]:
        e = part.entries[i]
        both = tags | set(e.tags)
        shared = len(tags & set(e.tags)) / len(both) if both else 0.0
        return (-shared, min(abs(i - at), len(names) - abs(i - at)))

    order = sorted((i for i, e in enumerate(part.entries) if e.name != now), key=score)
    return [names[i] for i in order[:n]]


def dial_moves(theme: Json, dials: Json, n: int = 3) -> list[str]:
    """The `n` dial moves that change the most knobs: an enum dial to its next value, a
    number dial to the far end."""
    maps = {**DIAL_MAP, **(theme.get("dial_map") or {})}
    moves = []
    for dial, values in DIALS.items():
        now = dials.get(dial)
        if values:
            now = now if now in values else values[len(values) // 2 if len(values) > 2 else 0]
            to: Any = values[(values.index(now) + 1) % len(values)]
        else:
            now = now if isinstance(now, int | float) else 0.5
            to = 0 if now >= 0.5 else 1
        moved = list(maps.get(dial, {}))
        moves.append((len(moved), f"{dial} {now} -> {to} (moves {', '.join(moved)})"))
    return [m for _, m in sorted(moves, key=lambda m: -m[0])[:n]]


def tune_text(board: Json, base: Path, label: str) -> str:
    cat = catalogue(base)
    now, theme, dials = current(board, base)
    theme_tags = set(theme.get("tags", []) or [])
    lines = [f"Look of {label}; set any of these under `theme:`."]
    for part, (value, source) in now.items():
        entry = cat[part].get(value)
        tags = theme_tags | set(entry.tags if entry else ())
        alts = ", ".join(nearest(cat[part], value, tags))
        lines.append(f"{part}: {value} ({source}); try {alts}; {_add_own(part)}")
    lines.append(f"dials: {'; '.join(dial_moves(theme, dials))}")
    lines.append(
        "More: `reelspec options PART` (knobs), `reelspec looks BOARD -o sheet.png` (compare)."
    )
    return "\n".join(lines) + "\n"


# --- new --------------------------------------------------------------------------------------


def _storyboard(path: Path) -> Json:
    from reelspec.model import parse

    raw = parse(path)
    if not isinstance(raw, dict):
        raise ValueError(f"{path} is not a storyboard")
    return raw


def tune_board(path: Path) -> str:
    """`tune_text` of a storyboard file."""
    return tune_text(kits.look(_storyboard(path), path.parent), path.parent, path.name)


def _yaml_value(value: Any) -> str:
    return json.dumps(value)  # JSON is YAML, and quotes what needs quoting


def _knob_comments(knobs: dict[str, Json], indent: str = "  ") -> list[str]:
    out = []
    for key, k in knobs.items():
        default = f" (default {_yaml_value(k['default'])})" if k.get("default") is not None else ""
        out.append(f"{indent}# {key}: {_span(k)}{default} — {k['doc']}")
    return out


def _skeleton(kind: str, name: str, cat: dict[str, Part]) -> str:
    """The commented YAML of a data part, its values copied from a built-in."""
    head = [
        f"# A {kind} of this project (`reelspec new {kind} {name}`); edit, then `reelspec check`."
    ]
    if kind == "theme":
        base = next(e for e in cat["theme"].entries if e.tags and e.source == plugins.BUILTIN)
        parts = {p: ", ".join(e.name for e in cat[p].entries[:6]) for p in TUNED[1:]}
        body = [
            f"{name}:",
            f"  doc: {_yaml_value('My theme, from ' + base.name + '.')}",
            f"  tags: {_yaml_value(list(base.tags[:2]))}",
            f"  extends: {base.name}  # any theme: `reelspec options theme`",
            "  # Parts (uncomment to swap; all names: `reelspec options PART`):",
            *(f"  # {p}: {v.split(', ')[0]}  # {v}, ..." for p, v in parts.items() if p != "type"),
            f"  # type: {{ set: {cat['type'].entries[0].name} }}",
            "  # Dial defaults (a board can still set its own):",
            *_knob_comments(cat["theme"].knobs["dials"]),
        ]
        use = f"theme: {name}"
    elif kind == "palette":
        base_name = palettes.builtin_names()[0]
        src = palettes.builtin(base_name)
        body = [
            f"{name}:",
            f"  doc: {_yaml_value('My colours, from ' + base_name + '.')}",
            f"  tags: {_yaml_value(src.get('tags', []))}",
            *(f"  {k}: {_yaml_value(src[k])}" for k in (*palettes.SOURCES, "accents") if k in src),
            '  # Only primary is needed; `reelspec palette from "#hex,#hex"` derives the rest.',
            *_knob_comments({**cat["palette"].knobs[""], **cat["palette"].knobs["more"]}),
        ]
        use = f"theme: {{ palette: {name} }}"
    elif kind == "background":
        bg = BACKGROUNDS["radial"]
        body = [
            f"{name}:",
            f"  doc: {_yaml_value('My background, from radial.')}",
            "  type: radial  # any type: `reelspec options background`",
            *(f"  {k}: {_yaml_value(v)}" for k, v in bg.example.items()),
            *_knob_comments(
                {k: _knob(FIELDS[k]) for k in bg_knobs("radial") if k not in bg.example}
            ),
        ]
        use = "listed by `reelspec options background`"
    elif kind == "skin":
        window = next(e for e in cat["skin"].entries if e.group == "window")
        body = [
            f"{name}:",
            f"  doc: {_yaml_value('My window, from ' + window.name + '.')}",
            "  kind: window",
            f"  extends: {window.name}  # any window skin: `reelspec options skin`",
            *_knob_comments(cat["skin"].knobs["window"]),
        ]
        use = f"a frame-window's skin: {name}"
    else:  # typeset
        base_name = typesets.builtin_names()[0]
        src = typesets.builtin(base_name)
        body = [
            f"{name}:",
            f"  doc: {_yaml_value('My fonts, from ' + base_name + '.')}",
            *(f"  {r}: {_yaml_value(src[r])}" for r in typesets.ROLES if r in src),
            "  # Fonts by role: google:Family:weights, system:Family, a font file or a family.",
        ]
        use = "listed by `reelspec options type`"
    return "\n".join([*head, f"# Use: {use}", *body]) + "\n"


def _plugin(kind: str, name: str) -> tuple[str, str]:
    """A code plugin's `__init__.py` and JS for one element or action."""
    if kind == "element":
        py = f'''"""A reelspec plugin: the `{name}` element, drawn by {name}.js."""

from reelspec.elements import Element
from reelspec.plugins import Api

reelspec_api = 1  # the plugin API this was written for


def reelspec_plugin(api: Api) -> None:
    api.element(
        Element(
            name="{name}",
            doc="A box with one line of text.",
            schema={{"type": "object", "properties": {{"text": {{"type": "string"}}}}}},
            actions=("fade-in", "fade-out"),
            size=(320, 120),
            example={{"type": "{name}", "text": "Hello"}},
            style_keys=("radius", "fill", "color"),
        ),
        js="{name}.js",
    )
'''
        js = f"""// The `{name}` element: build(node, el) draws it once; actions animate the node.
'use strict';
(() => {{
  window.reelspec.register.element('{name}', {{
    size: [320, 120],
    build(node, el) {{
      const d = node.appendChild(document.createElement('div'));
      d.textContent = el.text || '';
      d.style.cssText = 'position:absolute;inset:0;display:flex;align-items:center;'
        + 'justify-content:center;border-radius:var(--radius, 16px);'
        + 'background:var(--panel);color:var(--ink);font:600 32px sans-serif';
    }},
  }});
}})();
"""
        return py, js
    py = f'''"""A reelspec plugin: the `{name}` action, drawn by {name}.js."""

from reelspec.actions import Action
from reelspec.plugins import Api

reelspec_api = 1  # the plugin API this was written for


def reelspec_plugin(api: Api) -> None:
    api.action(
        Action(
            name="{name}",
            doc="Grow the target a little and back.",
            params={{"type": "object", "properties": {{}}}},
            dur=0.5,
            every=True,  # every element accepts it
        ),
        js="{name}.js",
    )
'''
    js = f"""// The `{name}` action: apply(state, p) changes the target's state at progress p (0-1).
'use strict';
(() => {{
  window.reelspec.register.action('{name}', {{
    dur: 0.5,
    apply(st, p) {{ st.scale *= 1 + 0.2 * Math.sin(Math.PI * p); }},
  }});
}})();
"""
    return py, js


def _list_plugin(config: Path, rel: str) -> bool:
    """Add `rel` to `[plugins] paths` of `config`; False when it cannot be done safely."""
    text = config.read_text(encoding="utf-8")
    listed = tomllib.loads(text).get("plugins", {}).get("paths", [])
    if rel in listed:
        return True
    if "plugins" not in tomllib.loads(text):
        config.write_text(text.rstrip("\n") + f'\n\n[plugins]\npaths = ["{rel}"]\n', "utf-8")
        return True
    new, n = re.subn(r"(?m)^(paths\s*=\s*\[)", rf'\1"{rel}", ', text, count=1)
    if n != 1 or tomllib.loads(new).get("plugins", {}).get("paths", [None])[0] != rel:
        return False
    config.write_text(new.replace(f'"{rel}", ]', f'"{rel}"]'), encoding="utf-8")
    return True


def new(kind: str, name: str, root: Path) -> tuple[list[Path], str]:
    """Scaffold `kind` `name` in the project of `root`; the files written and how to use it.
    Raises ValueError for a bad name, a built-in code name or a file that exists."""
    if not NAME.fullmatch(name):
        raise ValueError(f"name {name!r}: lower-case letters, digits and -, from a letter")
    if kind in CODE_KINDS and plugins.OWNERS.get((kind, name)) == plugins.BUILTIN:
        raise ValueError(f"{kind} {name!r} is built in; pick another name")
    config = find_config(root)
    written = []
    if config is None:
        config = root / CONFIG
        config.write_text('[parts]\ndir = "reelspec"  # this project\'s parts\n', "utf-8")
        written.append(config)
    project_root = config.parent
    if kind in DATA_KINDS:
        sub = (
            tomllib.loads(config.read_text(encoding="utf-8"))
            .get("parts", {})
            .get("dir", "reelspec")
        )
        folder, why = _inside(project_root.resolve(), sub, "[parts] dir")
        if folder is None:
            raise ValueError(f"{config}: {why}")
        dest = folder / f"{kind}s" / f"{name}.yaml"
        if dest.exists():
            raise ValueError(f"{dest} exists")
        text = _skeleton(kind, name, catalogue(project_root))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        use = text.splitlines()[1].removeprefix("# Use: ")
        return [*written, dest], use
    folder = project_root / "plugins" / name
    if folder.exists():
        raise ValueError(f"{folder} exists")
    py, js = _plugin(kind, name)
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text(py, encoding="utf-8")
    (folder / f"{name}.js").write_text(js, encoding="utf-8")
    written += [folder / "__init__.py", folder / f"{name}.js"]
    rel = f"plugins/{name}"
    if not _list_plugin(config, rel):
        return written, f'add "{rel}" to [plugins] paths in {config}'
    usage = f"{{type: {name}, text: Hello}}" if kind == "element" else f"{{action: {name}}}"
    if not trust.trusted(project_root):
        return written, f"{usage}, after `reelspec trust` once in {project_root}: it is code"
    return written, f"{usage} (listed in {config.name})"


# --- looks ------------------------------------------------------------------------------------


def look_tiles(
    raw: Json, base: Path, themes: list[str], dials: list[str]
) -> list[tuple[str, Json]]:
    """Labelled variants of a board: each theme (default: the board's and its 3 nearest)
    times each combination of dial values (`energy=0,1`)."""
    obj = raw.get("theme")
    obj = dict(obj) if isinstance(obj, dict) else {}
    obj.pop("extends", None)
    if not themes:
        now, theme, _ = current(kits.look(raw, base), base)
        name = now["theme"][0]
        part = catalogue(base)["theme"]
        themes = [name, *nearest(part, name, set(theme.get("tags", []) or []))]
    settings: list[list[tuple[str, Any]]] = []
    for text in dials:
        dial, _, values = text.partition("=")
        if dial not in DIALS or not values:
            raise ValueError(f"--dial {text!r}: DIAL=v1,v2 with a dial of {', '.join(DIALS)}")
        settings.append(
            [(dial, v if DIALS[dial] else float(dial_value(dial, v))) for v in values.split(",")]
        )
    tiles = []
    for name in themes:
        for combo in itertools.product(*settings):
            label = " ".join([name, *(f"{d}={v}" for d, v in combo)])
            tiles.append((label, {**raw, "theme": {**obj, "name": name, **dict(combo)}}))
    return tiles


# --- the verbs --------------------------------------------------------------------------------


def add_parser(sub: Any) -> None:
    options = sub.add_parser("options", help="the catalogue of looks: parts, entries, knobs")
    options.add_argument("part", nargs="?", choices=PARTS, help="one part, with its knobs")
    options.add_argument("--json", action="store_true", help="as JSON, with every source")
    tune = sub.add_parser("tune", help="a board's look, 3 alternatives per part, dial moves")
    tune.add_argument("board", type=Path, help="storyboard file (YAML or JSON)")
    new_p = sub.add_parser("new", help="scaffold your own part in the project folder")
    new_p.add_argument("kind", choices=NEW_KINDS)
    new_p.add_argument("name")
    new_p.add_argument("--root", type=Path, default=Path("."), help="where (default: here)")
    looks = sub.add_parser("looks", help="PNG of the board across themes and dial values")
    looks.add_argument("board", type=Path, help="storyboard file (YAML or JSON)")
    looks.add_argument("-o", type=Path, required=True, metavar="FILE.png")
    looks.add_argument("--themes", help="comma list (default: the board's and 3 nearest)")
    looks.add_argument(
        "--dial", action="append", default=[], metavar="DIAL=V1,V2", help="repeatable"
    )
    looks.add_argument("--preset", help="output preset (default: the board's)")
    looks.add_argument("--force", action="store_true", help="draw despite resolve errors")
    looks.add_argument(
        "--offline",
        dest="font_mode",
        action="store_const",
        const="offline",
        default="online",
        help="fonts from the cache only, no network",
    )


def run(args: argparse.Namespace) -> int:
    from reelspec.model import BoardError

    base = args.board.parent if args.verb in ("tune", "looks") else Path.cwd()
    if args.verb != "new":
        for f in plugins.load(base):
            print(f"reelspec: {f.code} {f.message}", file=sys.stderr)
    try:
        if args.verb == "options":
            cat = catalogue(base)
            if args.json:
                print(json.dumps(options_json(cat, args.part), indent=1))
            else:
                sys.stdout.write(options_text(cat, args.part))
        elif args.verb == "new":
            paths, use = new(args.kind, args.name, args.root)
            for path in paths:
                print(f"wrote {path}", file=sys.stderr)
            print(f"use: {use}")
        else:
            if args.verb == "looks":
                return _looks(args, _storyboard(args.board), base)
            sys.stdout.write(tune_board(args.board))
    except (ValueError, OSError) as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    except BoardError as exc:
        for f in exc.findings:
            print(f"{f.severity} {f.code} {f.pointer or '/'}: {f.message}", file=sys.stderr)
        return 1
    return 0


def _looks(args: argparse.Namespace, raw: Json, base: Path) -> int:
    from reelspec.render import UsageError
    from reelspec.styles_sheet import tiles_sheet

    themes = [t for t in (args.themes or "").split(",") if t]
    tiles = look_tiles(raw, base, themes, args.dial)
    try:
        out = tiles_sheet(args.board, tiles, args.o, args.preset, args.force, None, args.font_mode)
    except UsageError as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    for f in out.findings:
        print(f"{f.severity} {f.code} {f.pointer or '/'}: {f.message}", file=sys.stderr)
    if not out.outputs:
        return 1
    print(f"wrote {args.o} ({len(tiles)} tiles)", file=sys.stderr)
    return 0
