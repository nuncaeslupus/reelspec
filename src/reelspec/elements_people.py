"""People, the illustrated hand (R28, X2-a) and voice elements (R32), drawn by
`runtime/elements/people.js`.

`person` and `hand` are drawn from parts in `assets/people.yaml` (the hand is the classic
pointing-hand cursor drawn large, an own path); the `pose` action tweens a person's arms to
another pose. The page gets people.yaml as data:
`python -m reelspec.elements_people` writes them into people.js's `DATA` line (a test
checks it matches).

Voice (R32): `waveform` draws `bars` bars whose heights are a seeded function of t, scaled
by `level` (0 draws flat bars at the floor height; `animate` tweens it); `ripple` draws
`rings` rings that grow from the centre and fade, one cycle every `period` s, evenly out of
phase. Both are pure functions of t.
"""

import json
import re
from pathlib import Path
from typing import Any

import yaml

from reelspec.actions import Action
from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.figures import figure_schema
from reelspec.templates import ASSET, BOOL, POS, STR, TARGET, XY, Json, obj
from reelspec.textures import BASES, SHARE

ASSETS = Path(__file__).parent / "assets"
PEOPLE: Json = yaml.safe_load((ASSETS / "people.yaml").read_text())
POSES = tuple(PEOPLE["poses"])
MOODS = tuple(PEOPLE["moods"])
POSE: Json = {"enum": list(POSES)}
_SIGNED: Json = {"type": "number", "minimum": -1, "maximum": 1}
_SHARE: Json = {"type": "number", "minimum": 0, "maximum": 1}
MOOD: Json = {
    "anyOf": [
        {"enum": list(MOODS)},
        obj(
            [],
            smile=_SIGNED,
            brow={"type": "number", "minimum": -40, "maximum": 40},
            lift={"type": "number", "minimum": -4, "maximum": 8},
            **dict.fromkeys(("open", "lids", "tears", "wink"), _SHARE),
        ),
    ],
    "description": f"{', '.join(MOODS)}, or a face of your own: `smile` -1 to 1, `brow` degrees"
    " (below 0 sad, above 0 angry), `lift` of the brows, and 0 to 1 of `open` (its mouth),"
    " `lids`, `tears`, `wink`.",
}
SIDES = ("left", "right", "up", "down", "front")
GAITS = ("walk", "run", "sneak")
GESTURES = (
    *("nod", "no", "wave", "clap", "shrug", "point", "think", "cheer", "laugh", "dance"),
    "shiver",
)
GAIT: Json = {
    "anyOf": [
        {"enum": [*GAITS, *BASES["gait"]]},
        obj(
            [],
            kind={"enum": ["walk", *BASES["gait"]]},
            energy=SHARE,
            weight=SHARE,
            stiff=SHARE,
            bent=SHARE,
            limp=SHARE,
            arms=SHARE,
        ),
    ],
    "description": f"{', '.join([*GAITS, *BASES['gait']])}; or `{{kind, energy, weight, stiff,"
    " bent, limp, arms}`, each 0 to 1 and over the `kind` if there is one: energy long quick"
    " steps, weight heavy ones that sway, arms held out to the sides.",
}
PALETTE: Json = {"type": "array", "items": STR, "minItems": 1, "maxItems": 3}
HAND_ACTIONS = ("move", "hover", "click", "tap")  # the cursor actions a hand takes
DATA_LINE = re.compile(r"^  const DATA = .*$", re.M)


def data_line() -> str:
    """people.js's `DATA` line: people.yaml."""
    blob = json.dumps({"people": PEOPLE}, separators=(",", ":"), sort_keys=True)
    return f"  const DATA = {blob}; // python -m reelspec.elements_people"


def gait_of(said: str | Json) -> str | Json:
    """A way of walking as the page takes it: one of its own by name, or all the settings."""
    if isinstance(said, str):
        return BASES["gait"].get(said, said)  # type: ignore[no-any-return]
    return {**BASES["gait"].get(said.get("kind"), {}), **said}


def figure_example(kind: str) -> Json:
    """How a person of a kind is written."""
    return {"type": "person", "at": [200, 260, 250, 300], "figure": kind, "idle": True}


def gait_example(kind: str) -> Json:
    """How a way of walking is written on a timeline."""
    return {"at": 0, "target": "ana", "action": "walk", "by": [300, 0], "gait": kind, "dur": 2.5}


PERSON_ACTIONS = ("pose", "walk", "jump", "look", "talk", "gesture")

PEOPLE_ELEMENTS: list[Element] = [
    Element(
        "person",
        "A figure that moves by itself: `figure` (who it is: man, girl, king, robot, or its"
        " hair, clothes, eyes, build), `pose` (default stand), `mood` (its face), `idle: true`"
        " (it breathes and blinks), `talking: true`, `flip: true` (it faces left), `view: side`"
        " (as it is when it walks), `palette:"
        " [skin, hair, shirt]` (theme tokens or CSS colours). `src`: an SVG of any character in"
        " place of the drawn one, its parts named (guide `characters`). Actions: `walk`, `jump`,"
        " `look`, `talk`, `gesture`, `pose`.",
        obj(
            [],
            pose=POSE,
            mood=MOOD,
            figure=figure_schema(GAIT),
            talking=BOOL,
            idle=BOOL,
            flip=BOOL,
            view={"enum": ["front", "side"]},
            palette=PALETTE,
            src=ASSET,
        ),
        (*COMMON, *PERSON_ACTIONS, "set"),
        (200, 240),
        {"type": "person", "pose": "wave", "talking": True},
    ),
    Element(
        "hand",
        "A large classic pointing-hand cursor (`style: illustrated`): white fill, dark outline,"
        " index finger up, with the cursor actions move, hover, click and tap; its fingertip"
        " sits on `at` [x, y] or its target's centre. `palette: [skin, hair, shirt]`: its"
        " skin colour fills the hand instead of white (hair and shirt are unused).",
        obj([], style={"enum": ["illustrated"]}, target=TARGET, palette=PALETTE),
        (*COMMON, *HAND_ACTIONS),
        (48, 64),
        {"type": "hand", "style": "illustrated", "target": "/title/text"},
        ("target",),
    ),
]

PEOPLE_ACTIONS = [
    Action(
        "pose",
        "A `person` takes a `pose` (or a list of them, one after another over `dur`), and a"
        " `mood`: " + ", ".join(MOODS) + ".",
        {
            **obj(
                [],
                pose={"anyOf": [POSE, {"type": "array", "items": POSE, "minItems": 1}]},
                mood=MOOD,
            ),
            "anyOf": [{"required": ["pose"]}, {"required": ["mood"]}],
        },
        0.4,
        example={"at": 1, "target": "ana", "action": "pose", "pose": "wave"},
        drives=("pose",),
    ),
    Action(
        "walk",
        "A `person` walks `from` or `to` a place: left or right (out of the picture), [x, y] of its"
        " box, or beside an element; or `by` [dx, dy] px. `from` alone: it comes in to its `at`."
        " `gait` is its way of walking. It turns the way it goes, and its steps fit it."
        " With no `dur` it goes at the natural pace of its `gait` and size.",
        {
            **obj(
                [],
                **{"from": {"anyOf": [XY, TARGET]}},
                to={"anyOf": [XY, TARGET]},
                by=XY,
                gait=GAIT,
            ),
            "anyOf": [{"required": [k]} for k in ("from", "to", "by")],
            "not": {"required": ["to", "by"]},
        },
        2,
        ease="soft",
        example={"at": 0, "target": "ana", "action": "walk", "by": [300, 0], "dur": 2.5},
        targets=("from", "to"),
        words=SIDES[:2],
        drives=("position", "legs"),
    ),
    Action(
        "jump",
        "A `person` crouches, jumps `height` px (default a quarter of its own) and lands, `times`"
        " times; `by` [dx, dy] px on the way.",
        obj([], height=POS, times={"type": "integer", "minimum": 1, "maximum": 20}, by=XY),
        0.9,
        ease="linear",
        example={"at": 0, "target": "ana", "action": "jump", "height": 60},
        drives=("legs",),
    ),
    Action(
        "look",
        "A `person` looks `to` an element, a point [x, y], or left, right, up, down or front, and"
        " keeps looking there.",
        obj(["to"], to={"anyOf": [XY, TARGET]}),
        0.3,
        ease="in-out",
        example={"at": 0, "target": "ana", "action": "look", "to": "right"},
        targets=("to",),
        words=SIDES,
        drives=("look",),
    ),
    Action(
        "talk",
        "A `person` talks for `dur`: its mouth, its head and its hands (`still: true`: the mouth"
        " alone).",
        obj([], still=BOOL),
        2,
        ease="linear",
        example={"at": 0, "target": "ana", "action": "talk", "dur": 2.5},
        drives=("mouth",),
    ),
    Action(
        "gesture",
        "A `person` does something for `dur` and goes back to its pose: `kind` "
        + ", ".join(GESTURES)
        + ".",
        obj(["kind"], kind={"enum": list(GESTURES)}),
        1.5,
        ease="linear",
        example={"at": 0, "target": "ana", "action": "gesture", "kind": "nod"},
        drives=("gesture",),
    ),
]


def person_sources(board: Json) -> list[Any]:
    """`E-ASSET` for a character's `src` that is no SVG: it has no parts to move; and one with both
    a `src` and a `figure`."""
    from reelspec.elements import elements_of
    from reelspec.model import Finding, _pointer

    both = "`figure` dresses the drawn person, and `src` is another drawing: give one of them"
    return [
        Finding(_pointer(["scenes", i, *parts, "figure"]), "E-SCHEMA", "error", both, scene=i)
        for i, scene in enumerate(board["scenes"])
        for parts, el in elements_of(scene)
        if el.get("type") == "person" and "figure" in el and "src" in el
    ] + [
        Finding(_pointer(["scenes", i, *parts, "src"]), "E-ASSET", "error", why, scene=i)
        for i, scene in enumerate(board["scenes"])
        for parts, el in elements_of(scene)
        if el.get("type") == "person" and isinstance(src := el.get("src"), str)
        if not src.lower().endswith(".svg")
        if (why := f"{src} is no SVG: a character is one with named parts (guide `characters`)")
    ]


LEVEL = {"type": "number", "minimum": 0, "maximum": 1}

# --- voice (v0.5 T14): waveform, ripple ---

VOICE_ELEMENTS: list[Element] = [
    Element(
        "waveform",
        "Voice bars: `bars` (default 24) whose heights move with t, scaled by `level` (0..1,"
        " default 0.6; 0 draws flat bars; `animate` `to: {level}` tweens it); `color`.",
        obj(
            [],
            bars={"type": "integer", "minimum": 1, "maximum": 128},
            level=LEVEL,
            color=STR,
        ),
        (*COMMON, "set"),
        (240, 64),
        {"type": "waveform", "bars": 24, "level": 0.6},
    ),
    Element(
        "ripple",
        "Rings that grow from the centre and fade: `rings` (default 3), one cycle every"
        " `period` s (default 1.5), evenly out of phase; `color`.",
        obj(
            [],
            rings={"type": "integer", "minimum": 1, "maximum": 12},
            period={"type": "number", "exclusiveMinimum": 0},
            color=STR,
        ),
        COMMON,
        (160, 160),
        {"type": "ripple", "rings": 3, "period": 1.5},
    ),
]


def write_runtime(js: Path) -> None:
    text = js.read_text(encoding="utf-8")
    js.write_text(DATA_LINE.sub(lambda _: data_line(), text, count=1), encoding="utf-8")


if __name__ == "__main__":
    from reelspec.runtime import RUNTIME_DIR

    write_runtime(RUNTIME_DIR / "elements" / "people.js")
