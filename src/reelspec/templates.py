"""Template registry: name -> schema fragment, docs line, default animation seconds.

The default seconds are the page's `anims` for each template's small example, rounded up to
half a second; static checks time a board with them when no page is at hand.

The storyboard JSON Schema is assembled from these fragments; regenerate the committed
file with `uv run python -m reelspec.templates` after changing one.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reelspec import pacing
from reelspec.backgrounds import bg_schema
from reelspec.styles import CORNERS, LATER_TRANSITIONS, MOTION_PROFILES, NEW_TRANSITIONS, SURFACES

Json = dict[str, Any]
# A canvas preset: template fields -> (canvas, sources); sources[j] maps the j-th element's
# fields ("" for the element itself) to the template field pointer it draws.
Expand = Callable[[Json], tuple[Json, list[dict[str, str]]]]

SCHEMA_ID = "https://reelspec.dev/schema/v1/storyboard.json"
SCHEMA_FILE = Path(__file__).parent / "schema" / "storyboard.schema.json"
TRANSITIONS = ["cut", "fade", "slide", "zoom", "wipe", *NEW_TRANSITIONS, *LATER_TRANSITIONS]
EASES = ["linear", "in", "out", "in-out", "soft", "spring", "bounce", "elastic"]
EASES += ["ease", "ease-in", "ease-out", "ease-in-out"]  # CSS's named cubic-beziers
STRENGTHS = ("spring", "bounce", "elastic")  # eases that take a strength: {bounce: 0.4}
# a timeline entry's `ease`: a name, a cubic-bezier [x1, y1, x2, y2] (x in 0..1), steps(n) or
# a strength
EASE: Json = {
    "anyOf": [
        {"enum": EASES},
        {
            "type": "array",
            "prefixItems": [{"type": "number", "minimum": 0, "maximum": 1}, {"type": "number"}] * 2,
            "items": False,
            "minItems": 4,
        },
        {"type": "string", "pattern": r"^steps\([1-9][0-9]*\)$"},
        {
            "type": "object",
            "description": "A strength, 0 to 1: how far spring and elastic swing past the end,"
            " or how high bounce first rebounds, as a share of the way.",
            "properties": {
                k: {"type": "number", "exclusiveMinimum": 0, "maximum": 1} for k in STRENGTHS
            },
            "additionalProperties": False,
            "minProperties": 1,
            "maxProperties": 1,
        },
    ]
}
CANVAS = "canvas"  # the scene key beside the templates
# drawspec's theme names -> reelspec's, so one brand file serves both (resolved by `theme`)
DRAWSPEC_COLORS = {"ground": "bg", "rule": "line"}
DRAWSPEC_FONTS = {"sans": "body", "serif": "heading", "mono": "code"}
# theme colour keys; k, s, n are code colours (keyword, string, number)
THEME_COLORS = (
    "bg", "panel", "ink", "dim", "accent", "accent2", "userBubble", "line", "shadow", "k", "s", "n",
)  # fmt: skip
BRAND_LOCKS = ("palette", "fonts", "logo")  # a brand's `lock`: what a board may not override
BRAND_ALLOWS = ("bg", "transition", "pace", "layout", "motion")  # what `style: auto` may vary
ID_PATTERN = "^[A-Za-z][A-Za-z0-9_-]*$"  # no colon: `box:` stays a target prefix
# Built-in stroke icons (24-unit grid); the page draws the same names.
ICONS = (
    "check", "x", "plus", "minus", "arrow-right", "arrow-left", "arrow-up", "arrow-down",
    "chevron-right", "search", "star", "heart", "user", "mail", "lock", "file", "folder",
    "play", "info", "alert", "link", "clock", "send",
)  # fmt: skip
ICON: Json = {"type": "string", "description": "An icon's name (`icons.py`)."}
RELATIVE_AT = r"^\+\d+(\.\d+)?$"  # "+s": seconds after the previous timeline entry ends

STR: Json = {"type": "string"}
NUM: Json = {"type": "number"}
# The px of an element's text.
TEXT_PX: Json = {"type": "number", "minimum": 8, "maximum": 400}
POS: Json = {"type": "number", "exclusiveMinimum": 0}
LOCALE: Json = {
    "type": "string",
    "pattern": r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$",
    "description": "A BCP 47 locale for digit grouping and decimals, e.g. en-US, de-DE.",
}
BOOL: Json = {"type": "boolean"}
ASSET: Json = {"$ref": "#/$defs/asset"}


def stand_in(text: str, color: str) -> Json:
    """A picture for a template's example, so that it draws without any file."""
    return {
        "html": '<div style="height:100%;display:grid;place-items:center;color:#fff;'
        f'font:700 40px sans-serif;background:{color}">{text}</div>'
    }


# v0.6 look (`look`): dials move several knobs at once; part knobs are checked there (E-PART)
DIALS: dict[str, list[str] | None] = {
    "tone": ["light", "dark"],
    "contrast": ["low", "normal", "high"],
    "density": ["compact", "normal", "airy"],
    **dict.fromkeys(("energy", "roundness", "depth", "texture")),
}
DIAL_WORDS = {"low": 0.2, "medium": 0.5, "high": 0.8}  # a number dial also takes these


def _range(low: float, high: float | None = None) -> Json:
    return {"type": "number", "minimum": low, **({"maximum": high} if high is not None else {})}


# typed part knobs; look.py checks the same bounds (E-PART), the page writes them into CSS
SURFACE_KNOBS: Json = {
    "type": "object",
    "properties": {
        "style": {"enum": SURFACES},
        "blur": _range(0),
        "opacity": _range(0, 1),
        "elevation": _range(0, 1),
        "border": {
            **STR,
            "pattern": r"^(#[0-9a-fA-F]{3,8}|rgba?\([0-9.,%\s/]+\)|[a-zA-Z]+(\.[0-9]+)?)$",
            "description": "A theme colour role, a palette ramp step (primary.300) or a hex,"
            " rgb() or named CSS colour.",
        },
    },
}
DENSITY_KNOBS: Json = {
    "type": "object",
    "properties": {"gap": _range(0), "padding": _range(0), "text_scale": _range(0.5, 2)},
}
LOOK_SCHEMA: Json = {
    **{
        d: {"enum": v}
        if v
        else {
            "anyOf": [_range(0, 1), {**STR, "enum": list(DIAL_WORDS)}],
            "description": "A number 0-1, or low (0.2), medium (0.5), high (0.8).",
        }
        for d, v in DIALS.items()
    },  # fmt: skip
    "density": {
        "anyOf": [{"enum": DIALS["density"]}, DENSITY_KNOBS],
        "description": "A density dial value, or knobs: gap, padding, text_scale.",
    },
    "type": {
        "type": "object",
        "description": "Type part: set (a type set), scale (0.8-1.4), weight (light, regular,"
        " bold), and fonts by role: heading, body, ui, code.",
    },
    "shape": {
        "type": "object",
        "properties": {
            "radius": _range(0),
            "stroke": _range(0),
            "corner": {"enum": CORNERS},
        },
        "description": "Shape knobs: radius, stroke, corner.",
    },
    "dials": {"type": "object", "description": "A theme's dial defaults."},
    "dial_map": {
        "type": "object",
        "additionalProperties": {
            "type": "object",
            "additionalProperties": {"type": "array", "minItems": 1},
        },
        "description": "Per dial, knob paths and their values from dial 0 to 1.",
    },
}
CODE: Json = {"$ref": "#/$defs/code"}
XY: Json = {"type": "array", "items": NUM, "minItems": 2, "maxItems": 2}
PAIR: Json = {"type": "array", "items": POS, "minItems": 2, "maxItems": 2}
TARGET: Json = {
    "description": (
        "An element id, a field pointer such as /title/text, [x, y], [x, y, w, h] or"
        " box:<image>#<name> (a capture's box, scaled to where that image is drawn)."
    ),
    "anyOf": [STR, {"type": "array", "items": NUM, "minItems": 2, "maxItems": 4}],
}


VAR_TYPES = ("text", "number", "image", "colour", "list")
VAR_NAME = r"^(?!(t|row)\.)[A-Za-z_][\w.-]*$"  # {{t.key}} and {{row.col}} are reserved


# [from, to]: numbers, or constant formulas such as 2*pi (see `formula`)
SPAN: Json = {
    "type": "array",
    "items": {"anyOf": [NUM, STR]},
    "minItems": 2,
    "maxItems": 2,
}


def obj(required: list[str], **props: Json) -> Json:
    """A closed object schema: unknown fields are errors, so typos surface."""
    out: Json = {"type": "object", "properties": props, "additionalProperties": False}
    if required:
        out["required"] = required
    return out


def items_of(item: Json, *, path_ok: bool = False) -> Json:
    """A non-empty array of `item`; with path_ok also a path to a JSON file."""
    arr: Json = {"type": "array", "items": item, "minItems": 1}
    return {"anyOf": [STR, arr]} if path_ok else arr


@dataclass(frozen=True)
class Template:
    name: str
    doc: str
    anim: float
    schema: Json
    example: Json
    expand: Expand | None = None  # set for canvas presets (expanded in Python, not the page)
    # A canvas preset laid out for the picture's own shape: (fields, canvas_presets.build.Space).
    fluid: Callable[[Json, Any], tuple[Json, list[dict[str, str]]]] | None = None


_T = [
    Template(
        "title",
        "Big heading with an optional subtitle.",
        1.0,
        obj(["text"], text=STR, sub=STR),
        {"text": "reelspec"},
    ),
    Template(
        "outro",
        "Closing card: text, install command and URL.",
        1.5,
        obj(["text"], text=STR, sub=STR, cmd=STR, url=STR),
        {"text": "Try it", "cmd": "uvx reelspec"},
    ),
    Template(
        "chat",
        "Ask an assistant, see its answer and the result.",
        2.5,
        obj(
            ["user", "agent"],
            user=STR,
            agent=STR,
            agentName=STR,
            result=ASSET,
            resultW=POS,
            resultH=POS,
            caption=STR,
            cps=POS,
        ),
        {"user": "Draw a diagram", "agent": "Here it is."},
    ),
    Template(
        "split",
        "Source code typed on the left, its result on the right.",
        3.0,
        obj(
            ["code", "result"],
            title=STR,
            file=STR,
            code=CODE,
            lang=STR,
            cmd=STR,
            result=ASSET,
            resultW=POS,
            resultH=POS,
            codeW=POS,
            fontSize=POS,
            typeDur=POS,
            wrap=BOOL,
            caption=STR,
        ),
        {"code": "print('hi')", "result": stand_in("hi", "#2563eb")},
    ),
    Template(
        "terminal",
        "A short shell session in large type.",
        2.0,
        obj(
            ["lines"],
            title=STR,
            file=STR,
            w=POS,
            h=POS,
            fontSize={
                "anyOf": [POS, {"const": "fill"}],
                "description": "Pixels, or `fill`: as large as the window allows.",
            },
            cps=POS,
            lines={
                "anyOf": [
                    STR,
                    items_of(
                        {
                            "oneOf": [
                                obj(["cmd"], cmd=STR, pause=POS),
                                obj(["out"], out=STR),
                            ]
                        }
                    ),
                ]
            },
        ),
        {"lines": [{"cmd": "pip install reelspec"}, {"out": "done"}]},
    ),
    Template(
        "stack",
        "Code and result cards piling up, tilted.",
        1.5,
        obj(
            ["items"],
            title=STR,
            every=POS,
            cardW=POS,
            cardH=POS,
            items=items_of(
                {
                    "oneOf": [
                        obj(["code"], code=CODE, lang=STR, file=STR),
                        obj(["result"], result=ASSET),
                    ]
                },
                path_ok=True,
            ),
        ),
        {"items": [{"code": "x = 1"}, {"result": stand_in("1", "#2563eb")}]},
    ),
    Template(
        "gallery",
        "A grid of results popping in.",
        1.5,
        obj(
            ["items"],
            title=STR,
            cols={"type": "integer", "minimum": 1},
            ratio=POS,
            zoomIn=BOOL,
            every=POS,
            caption=STR,
            bigW=POS,
            bigH=POS,
            items=items_of(
                {
                    "anyOf": [
                        ASSET,
                        obj(["result"], result=ASSET, label=STR, caption=STR),
                    ]
                },
                path_ok=True,
            ),
        ),
        {"items": [stand_in("A", "#2563eb"), stand_in("B", "#c2410c")]},
    ),
    Template(
        "layers",
        "Sheets stacking, each with a tab label.",
        1.5,
        obj(
            ["items"],
            title=STR,
            cardW=POS,
            step=NUM,
            every=POS,
            caption=STR,
            items=items_of(
                obj(["label", "result"], label=STR, note=STR, result=ASSET, h=POS), path_ok=True
            ),
        ),
        {"items": [{"label": "base", "result": stand_in("Base", "#2563eb")}]},
    ),
    Template(
        "window",
        "Screenshots in turn, slowly drifting.",
        2.0,
        obj(
            ["items"],
            title=STR,
            w=POS,
            h=POS,
            items=items_of(obj(["result"], result=ASSET, caption=STR)),
        ),
        {"items": [{"result": stand_in("Your screenshot", "#2563eb")}]},
    ),
    Template(
        "zoom",
        "Two renderings side by side, zooming into the same point.",
        6.0,
        obj(
            ["a", "b"],
            title=STR,
            a=ASSET,
            b=ASSET,
            labelA=STR,
            labelB=STR,
            aspect=POS,
            focus=XY,
            max=POS,
            caption=STR,
        ),
        {"a": stand_in("A", "#2563eb"), "b": stand_in("B", "#c2410c")},
    ),
    Template(
        "compare",
        "Before/after: a divider sweeps across from one to the other.",
        3.5,
        obj(
            ["from", "to"],
            title=STR,
            **{"from": ASSET},
            to=ASSET,
            fromLabel=STR,
            toLabel=STR,
            caption=STR,
            w=POS,
            h=POS,
            sweep=POS,
        ),
        {"from": stand_in("Before", "#57534e"), "to": stand_in("After", "#2563eb")},
    ),
    Template(
        "numbers",
        "Horizontal bars growing in turn, with an optional counter.",
        2.0,
        obj(
            ["items"],
            title=STR,
            unit=STR,
            min=NUM,
            max=NUM,
            decimals={"type": "integer", "minimum": 0},
            comma=BOOL,
            every=POS,
            caption=STR,
            axisNote=STR,
            barH=POS,
            gap=NUM,
            big=obj(["label", "to"], label=STR, to=NUM, unit=STR, **{"from": NUM}),
            items=items_of(obj(["label", "value"], label=STR, value=NUM, note=STR, ref=BOOL)),
        ),
        {"items": [{"label": "reelspec", "value": 3}]},
    ),
    Template(
        "board",
        "A task board: cards move between columns, one step at a time.",
        3.5,
        obj(
            ["data"],
            title=STR,
            every=POS,
            caption=STR,
            data={
                "anyOf": [
                    STR,
                    obj(
                        ["columns", "steps", "cards"],
                        columns=items_of(STR),
                        steps=items_of(STR),
                        cards=items_of(
                            obj(
                                ["id", "title", "stages"],
                                id=STR,
                                title=STR,
                                stages=items_of(STR),
                                blocked={"type": "array", "items": {"type": ["string", "null"]}},
                            )
                        ),
                    ),
                ]
            },
        ),
        {
            "data": {
                "columns": ["To do", "Done"],
                "steps": ["Start", "Ship"],
                "cards": [{"id": "T1", "title": "Write the spec", "stages": ["To do", "Done"]}],
            }
        },
    ),
]

TEMPLATES: dict[str, Template] = {t.name: t for t in _T}

# Fields a viewer reads, as JSON-pointer paths below the template key; `*` is each list item.
# Code is left out: its typing time is part of the template's animation.
TEXT_FIELDS: dict[str, tuple[str, ...]] = {
    "title": ("text", "sub"),
    "outro": ("text", "sub", "cmd", "url"),
    "chat": ("user", "agent", "caption"),
    "split": ("title", "caption"),
    "terminal": ("title", "lines", "lines/*/cmd", "lines/*/out"),
    "stack": ("title",),
    "gallery": ("title", "caption", "items/*/label", "items/*/caption"),
    "layers": ("title", "caption", "items/*/label", "items/*/note"),
    "window": ("title", "items/*/caption"),
    "zoom": ("title", "labelA", "labelB", "caption"),
    "compare": ("title", "fromLabel", "toLabel", "caption"),
    "numbers": ("title", "caption", "axisNote", "items/*/label", "items/*/note", "big/label"),
    "board": ("title", "caption", "data/columns/*", "data/steps/*", "data/cards/*/title"),
    "steps": ("title", "caption", "items/*", "items/*/title", "items/*/text"),
    "features": ("title", "caption", "items/*/title", "items/*/text"),
    "device": ("title", "text", "caption"),
    "shot": ("text", "sub"),
    "promo": ("text", "sub"),
    "quote": ("text", "author", "role"),
    "diagram": ("title", "spec/nodes/*/text"),
}


def scene_kind(scene: dict[str, Any]) -> str:
    """The scene's template name, or `canvas`."""
    return next(k for k in scene if k in TEMPLATES or k == CANVAS)


def text_values(name: str, fields: Any) -> list[tuple[str, str]]:
    """(pointer below the template key, string) for each text field present in a scene."""
    out: list[tuple[str, str]] = []

    def walk(node: Any, parts: list[str], at: str) -> None:
        if not parts:
            if isinstance(node, str):
                out.append((at, node))
        elif parts[0] == "*":
            if isinstance(node, list):
                for i, item in enumerate(node):
                    walk(item, parts[1:], f"{at}/{i}")
        elif isinstance(node, dict) and parts[0] in node:
            walk(node[parts[0]], parts[1:], f"{at}/{parts[0]}")

    for path in TEXT_FIELDS.get(name, ()):
        walk(fields, path.split("/"), "")
    return out


def _when(key: str, name: str, frag: Json) -> Json:
    """If `key` is `name`, the fields of `frag` apply (closed by unevaluatedProperties,
    unless `frag` is open: `additionalProperties: true`, such as `set`'s)."""
    then: Json = {"properties": frag.get("properties", {})}
    if frag.get("required"):
        then["required"] = frag["required"]
    if "not" in frag:  # fields that exclude each other
        then["not"] = frag["not"]
    if "anyOf" in frag:  # fields of which one is needed
        then["anyOf"] = frag["anyOf"]
    if frag.get("additionalProperties") is True:
        then["additionalProperties"] = True
    return {"if": {"properties": {key: {"const": name}}, "required": [key]}, "then": then}


def _canvas_defs() -> Json:
    """Schema of canvas elements and timeline entries, from the element and action registries."""
    from reelspec.actions import ACTIONS  # the registries' entries may import this module
    from reelspec.cutout import MASK
    from reelspec.depth import DEPTH
    from reelspec.elements import ELEMENTS
    from reelspec.layout import relation_schema, with_align_to
    from reelspec.paints import BLEND, FILTER
    from reelspec.placing import PLACED

    relation_props, relation_when = relation_schema()

    ident: Json = {"type": "string", "pattern": ID_PATTERN}
    coord: Json = {"anyOf": [NUM, {"type": "string", "pattern": r"^-?\d+(\.\d+)?%$"}]}
    at: Json = {
        "description": "[x, y] or [x, y, w, h] in design-space px, or strings with %.",
        "anyOf": [
            *({"type": "array", "items": coord, "minItems": n, "maxItems": n} for n in (2, 4)),
            PLACED,
        ],
    }
    etype: Json = {"type": "string"} | ({"enum": list(ELEMENTS)} if ELEMENTS else {})
    region: Json = {"type": "array", "items": NUM, "minItems": 4, "maxItems": 4}
    elements: Json = {"type": "array", "items": {"$ref": "#/$defs/element"}, "minItems": 1}
    timeline: Json = {"type": "array", "items": {"$ref": "#/$defs/entry"}}
    return {
        "element": {
            "type": "object",
            "description": "A registered element: type, optional id, at, in, skin, its fields.",
            "required": ["type"],
            "properties": {
                "type": etype,
                "id": ident,
                "at": at,
                "in": ident,
                "skin": {
                    "anyOf": [STR, {"type": "object"}],
                    "description": "A skin name, or {extends: name, ...knobs} to tune one.",
                },
                "class": {
                    "anyOf": [STR, {"type": "array", "items": STR}],
                    "description": "Class names that `styles:` rules `.name` select.",
                },
                "mask": MASK,
                "depth": DEPTH,
                "filter": FILTER,
                "blend": BLEND,
                "variant": {**STR, "description": "A named style set from `styles: variants`."},
                "style": {"description": "Style keys over every `styles:` rule (a mapping)."},
                "slot": {
                    "enum": ["top", "main", "aside", "bottom"],
                    "description": "Its slot on a `layout: page` canvas (default main).",
                },
                **relation_props,
            },  # fmt: skip
            "allOf": [
                *(_when("type", e.name, with_align_to(e.schema)) for e in ELEMENTS.values()),
                *relation_when,
            ],
            "unevaluatedProperties": False,
        },
        "entry": {
            "type": "object",
            "description": "Timeline entry: at (seconds or '+s'), target, action, its params.",
            "required": ["at", "target", "action"],
            "properties": {
                "at": {
                    "anyOf": [{"type": "number", "minimum": 0}, {**STR, "pattern": RELATIVE_AT}]
                },
                "target": {
                    "description": (
                        "Element id, camera, field pointer, region or box:<img>#<name>;"
                        " or a list of ids, which start `stagger` seconds apart."
                    ),
                    "anyOf": [STR, region, {"type": "array", "items": STR, "minItems": 1}],
                },
                "action": STR,
                "dur": {"type": "number", "minimum": 0},
                "ease": EASE,
                "repeat": {
                    "anyOf": [{"type": "integer", "minimum": 1}, {"const": "loop"}],
                    "description": "Times it plays, `dur` s each, or loop: to the scene's end.",
                },
                "stagger": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Seconds between the starts of a list's targets.",
                },
            },
            "allOf": [_when("action", a.name, a.params) for a in ACTIONS.values()],
            "unevaluatedProperties": False,
        },
        "canvas": obj(
            ["elements"],
            size={"type": "array", "items": POS, "minItems": 2, "maxItems": 2},
            bg={"$ref": "#/$defs/bg"},
            metre={
                **POS,
                "description": "px to a metre, for `size: real` in an `at` in words (0.14 of the"
                " height).",
            },
            layers={
                "enum": ["ground", "listed"],
                "description": "Who is in front: whoever stands nearer, lower in the picture"
                " (default), or as listed.",
            },
            layout={
                "enum": ["stack", "row", "grid", "page"],
                "description": "Root container: elements without `at` flow in the safe area"
                " (default: none, placed by `at`).",
            },
            elements=elements,
            timeline=timeline,
        ),
        "overlays": {"anyOf": [obj(["elements"], elements=elements, timeline=timeline), elements]},
    }


def _set(names: tuple[str, ...]) -> Json:
    return {"type": "array", "items": {"enum": list(names)}, "uniqueItems": True}


STYLES_SCHEMA: Json = {
    "anyOf": [STR, {"type": "object", "additionalProperties": {"type": "object"}}],
    "description": "Style rules by element type, .class, #id and `variants`, or a style part"
    " name; see `reelspec.styles`.",
}
FIT_SCHEMA: Json = {
    "enum": ["none", "shrink"],
    "description": "shrink: overflowing text shrinks down to the preset's minimum size.",
}


def build_schema() -> Json:
    """Assemble the storyboard schema (draft 2020-12) from the header and the registries."""
    from reelspec.kits import BLOCKS
    from reelspec.variants import VARIANTS  # it reads the registries

    names = list(TEMPLATES)
    scene_props: Json = {name: TEMPLATES[name].schema for name in names}
    scene_props |= {
        CANVAS: {"$ref": "#/$defs/canvas"},
        "overlays": {"$ref": "#/$defs/overlays"},
        "bg": {"$ref": "#/$defs/bg"},
        "dur": POS,
        "transition": {"enum": TRANSITIONS},
        "id": {"type": "string", "pattern": ID_PATTERN},
        "theme": {"anyOf": [STR, {"$ref": "#/$defs/theme"}], "description": "This scene's look."},
        "for": {
            "description": "Which store pictures this scene is (`reelspec pictures`): kinds"
            " (screenshot, tile, banner) or preset names. Default: tile and banner for a"
            " promo scene, else screenshot.",
            "anyOf": [STR, {"type": "array", "items": STR, "minItems": 1}],
        },
        "fit": FIT_SCHEMA,
        "styles": STYLES_SCHEMA,
        **pacing.SCENE_SCHEMA,
    }
    colors = [*THEME_COLORS, *DRAWSPEC_COLORS]
    fonts = ["heading", "body", "ui", "code", *DRAWSPEC_FONTS]
    action_dur: Json = {**STR, "pattern": r"^[a-z][a-z0-9-]*( \d+(\.\d+)?)?$"}
    motion = obj(
        [],
        profile={"enum": list(MOTION_PROFILES), "description": "Entrance easing and speed."},
        ease={"enum": EASES},
        enter={**action_dur, "description": "Enter action and its seconds: 'fade-in 0.3'."},
        exit={**action_dur, "description": "Exit action and its seconds: 'fade-out 0.3'."},
        scale_in=POS,
        cursor_speed={**POS, "description": "Cursor speed in design px per second."},
        speed={**POS, "description": "Entrance speed; 1 is the profile's."},
        stagger={**NUM, "minimum": 0, "description": "Seconds between a list's targets."},
        transition={"enum": TRANSITIONS, "description": "defaults.transition unless set."},
    )
    palette = obj(
        [],
        **{c: STR for c in colors},
        **{k: STR for k in ("primary", "secondary", "neutral", "doc")},
        accents={"type": "array", "items": STR},
        tags={"type": "array", "items": STR},
        roles={"type": "object"},
    )
    theme = obj(
        [],
        extends={**STR, "description": "A built-in theme name or a theme file path."},
        tags={"type": "array", "items": STR, "description": "Mood tags (catalogue only)."},
        radius={"type": "number", "minimum": 0},
        background={"$ref": "#/$defs/bg", "description": "defaults.bg unless the board sets one."},
        transition={"enum": TRANSITIONS, "description": "defaults.transition unless set."},
        surface={
            "anyOf": [{"enum": SURFACES}, SURFACE_KNOBS],
            "description": "How panels are drawn, or knobs: style, blur, opacity, border,"
            " elevation.",
        },
        fonts=obj([], **{f: STR for f in fonts}),
        flow=obj(
            [],
            node={**PAIR, "description": "A flow node's [w, h] in px before fitting."},
            gap={**PAIR, "description": "Px between flow layers, and between nodes of one."},
        ),
        motion={"anyOf": [{**STR, "enum": list(MOTION_PROFILES)}, motion]},
        **{c: STR for c in colors},
        name={**STR, "description": "The theme's (or brand kit's) name; in a look, the theme."},
        palette={"anyOf": [STR, palette], "description": "A palette name, file or object."},
        **LOOK_SCHEMA,
        brand=obj(
            [],
            logo={**STR, "description": "The logo file `brand-logo` draws (board-relative)."},
            lock={**_set(BRAND_LOCKS), "description": "What a board may not override."},
            allow={**_set(BRAND_ALLOWS), "description": "What `style: auto` may vary."},
        ),
    )
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": SCHEMA_ID,
        "title": "reelspec storyboard",
        "type": "object",
        "required": ["version", "title", "scenes"],
        "additionalProperties": False,
        "properties": {
            "$schema": STR,
            "version": {"const": 1},
            "title": STR,
            "description": {**STR, "description": "Alt text for the rendered video."},
            "preset": STR,
            "kit": {
                **STR,
                "description": "A style: its look goes under the board's own, and its blocks"
                " are scene keys and element types too (`reelspec kit show NAME`).",
            },
            "stores": {
                "type": "array",
                "items": STR,
                "minItems": 1,
                "uniqueItems": True,
                "description": "Stores `reelspec pictures` makes this board's pictures for.",
            },
            "theme": {
                "description": "An inline theme, a built-in theme name or a theme file path.",
                "anyOf": [STR, {"$ref": "#/$defs/theme"}],
            },
            "style": {
                "enum": ["auto"],
                "description": "auto: theme, bg, transition and layouts picked from --seed"
                " (default: a hash of the title).",
            },
            "styles": STYLES_SCHEMA,
            "locales": {"type": "array", "items": STR, "minItems": 1, "uniqueItems": True},
            "vars": {
                "type": "object",
                "description": "Variables for {{name}}; t and row are reserved for i18n and batch.",
                "propertyNames": {"pattern": VAR_NAME},
                "additionalProperties": {
                    "anyOf": [
                        {"type": ["string", "number", "boolean"]},
                        obj(
                            [],
                            value={"description": "The value; wins over from."},
                            **{"from": {**STR, "description": "A resolver: 'count:assets/*.png'."}},
                            type={"enum": list(VAR_TYPES), "default": "text"},
                            format={
                                **STR,
                                "description": "compact, grouped, percent, percent:N or fixed:N.",
                            },
                            fallback={"description": "Used when nothing else gives a value."},
                        ),
                    ]
                },
            },
            "variants": {"$ref": "#/$defs/variants"},
            "blocks": BLOCKS
            | {"additionalProperties": {"$ref": "#/$defs/block"}}
            | {"description": "Objects made of elements, each used by its name as a `type`."},
            "data": {
                "description": "The video's figures: a CSV or JSON file whose columns become lists"
                " (price, hour), or {name: file or list}, then name.column. {{price}} fills a"
                " chart's data; {{= max(price) | fixed:2}} works a value out in any text.",
                "anyOf": [
                    STR,
                    {
                        "type": "object",
                        "propertyNames": {"pattern": "^[A-Za-z_]\\w*$"},
                        "additionalProperties": {
                            "anyOf": [
                                STR,
                                {"type": "array", "items": {"type": ["string", "number"]}},
                            ]
                        },
                    },
                ],
            },
            "defaults": obj(
                [],
                numbers={
                    **LOCALE,
                    "description": "Language that writes the numbers of {{= }} and formatted vars:"
                    " es gives 0,25.",
                },
                transition={"enum": TRANSITIONS},
                pace_wpm=POS,
                var_ttl={
                    "type": "number",
                    "minimum": 0,
                    "default": 3600,
                    "description": "Seconds a network resolver's cached result stays fresh.",
                },
                skin={
                    "anyOf": [STR, {"type": "object"}],
                    "description": "Skin of frames that name none: a name, or"
                    " {name: NAME, ...knobs} to tune one.",
                },
                loop={**BOOL, "default": False},
                **pacing.DEFAULTS_SCHEMA,
                fit={**FIT_SCHEMA, "default": "none"},
                bg={"$ref": "#/$defs/bg"},
            ),
            "scenes": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/scene"}},
        },
        "$defs": {
            "variants": VARIANTS,
            "block": BLOCKS["additionalProperties"],
            "theme": theme,
            "bg": bg_schema(),
            "asset": {
                "description": "A path relative to the storyboard, or inline HTML.",
                "anyOf": [STR, obj(["html"], html=STR)],
            },
            "code": {
                "description": (
                    "Literal code text, or {file: path} relative to the storyboard;"
                    " a plain string is never read as a path."
                ),
                "anyOf": [STR, obj(["file"], file=STR)],
            },
            "scene": {
                "type": "object",
                "description": (
                    "Exactly one template key or canvas, plus optional overlays, dur,"
                    " transition, id."
                ),
                "properties": scene_props,
                "additionalProperties": False,
                "oneOf": [{"required": [name]} for name in [*names, CANVAS]],
            },
            **_canvas_defs(),
        },
    }


if __name__ == "__main__":  # run as a script: write the schema of the package's registry
    from reelspec import templates as registry

    SCHEMA_FILE.parent.mkdir(exist_ok=True)
    SCHEMA_FILE.write_text(json.dumps(registry.build_schema(), indent=2) + "\n")
else:  # last, so either import order works: the presets need Template and register here
    import reelspec.canvas_presets  # noqa: F401
    import reelspec.layouts  # noqa: F401
