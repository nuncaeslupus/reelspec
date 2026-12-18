"""People, the illustrated hand, vendored icons (R28, X2-a) and voice elements (R32),
drawn by `runtime/elements/people.js`.

`person` and `hand` are drawn from parts in `assets/people.yaml`; the hand is Font Awesome
Free's `hand-pointer` (CC BY 4.0), its solid and regular SVGs in `assets/hand/`, each listed
with its sha256 in `manifest.json` (licence: `LICENSES/fontawesome.txt`). The `pose` action
tweens a person's arms to another pose. `icon` gains the Lucide (ISC) icons in
`assets/icons/`, each listed with its sha256 in `manifest.json` (licence:
`LICENSES/lucide.txt`). The page gets both as data:
`python -m reelspec.elements_people` writes them into people.js's `DATA` line (a test
checks it matches).

Voice (R32): `waveform` draws `bars` bars whose heights are a seeded function of t, scaled
by `level` (0 draws flat bars at the floor height; `animate` tweens it); `ripple` draws
`rings` rings that grow from the centre and fade, one cycle every `period` s, evenly out of
phase. Both are pure functions of t.
"""

import dataclasses
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

from reelspec.actions import Action
from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import BOOL, STR, TARGET, Json, obj

ASSETS = Path(__file__).parent / "assets"
ICON_DIR = ASSETS / "icons"
MANIFEST: Json = json.loads((ICON_DIR / "manifest.json").read_text())
HAND_DIR = ASSETS / "hand"
HAND_MANIFEST: Json = json.loads((HAND_DIR / "manifest.json").read_text())
PEOPLE: Json = yaml.safe_load((ASSETS / "people.yaml").read_text())
POSES = tuple(PEOPLE["poses"])
POSE: Json = {"enum": list(POSES)}
PALETTE: Json = {"type": "array", "items": STR, "minItems": 1, "maxItems": 3}
HAND_ACTIONS = ("move", "hover", "click", "tap")  # the cursor actions a hand takes
DATA_LINE = re.compile(r"^  const DATA = .*$", re.M)
_SVG = "{http://www.w3.org/2000/svg}"


def icon_nodes(name: str) -> list[list[Any]]:
    """A vendored icon's child elements as [tag, attrs], as the page draws them."""
    root = ET.parse(ICON_DIR / f"{name}.svg").getroot()
    return [[c.tag.removeprefix(_SVG), dict(c.attrib)] for c in root]


def hand_part(tag: str, attrs: Json) -> list[Any]:
    """A hand part with its `src` (a vendored SVG in `assets/hand/`) replaced by that file's
    path `d`, cut to its first `subpaths` subpaths when given."""
    if "src" not in attrs:
        return [tag, attrs]
    (path,) = ET.parse(HAND_DIR / attrs["src"]).getroot().iter(f"{_SVG}path")
    d = path.attrib["d"]
    if "subpaths" in attrs:
        d = "".join(re.findall(r"[Mm][^Mm]*", d)[: attrs["subpaths"]])
    rest = {k: v for k, v in attrs.items() if k not in ("src", "subpaths")}
    return [tag, {**rest, "d": d}]


def data_line() -> str:
    """people.js's `DATA` line: the icons' nodes and people.yaml, the hand's paths read from
    its vendored SVGs."""
    hand = {**PEOPLE["hand"], "parts": [hand_part(*p) for p in PEOPLE["hand"]["parts"]]}
    people = {**PEOPLE, "hand": hand}
    data = {"icons": {n: icon_nodes(n) for n in MANIFEST["icons"]}, "people": people}
    blob = json.dumps(data, separators=(",", ":"), sort_keys=True)
    return f"  const DATA = {blob}; // python -m reelspec.elements_people"


def with_icons(icon: Element) -> Element:
    """The built-in `icon` element, its `name` also taking the vendored icons."""
    props = icon.schema["properties"]
    names = [*props["name"]["enum"], *MANIFEST["icons"]]
    schema = {**icon.schema, "properties": {**props, "name": {"enum": names}}}
    doc = icon.doc + " Also generic service icons from Lucide (ISC): `database`, `cloud`, ..."
    return dataclasses.replace(icon, doc=doc, schema=schema)


PEOPLE_ELEMENTS: list[Element] = [
    Element(
        "person",
        "A drawn person: `pose` (stand, phone-call, laptop, point, wave; default stand),"
        " `talking: true` moves the mouth, `palette: [skin, hair, shirt]` (theme tokens or"
        " CSS colours). The `pose` action tweens the arms to another pose.",
        obj([], pose=POSE, talking=BOOL, palette=PALETTE),
        (*COMMON, "pose", "set"),
        (200, 240),
        {"type": "person", "pose": "wave", "talking": True},
    ),
    Element(
        "hand",
        "A large classic pointing-hand cursor (`style: illustrated`), Font Awesome Free's"
        " `hand-pointer` (CC BY 4.0): white fill, dark outline, index finger up, with the"
        " cursor actions move, hover, click and tap; its fingertip"
        " sits on `at` [x, y] or its target's centre. `palette: [skin, hair, shirt]`: its"
        " skin colour fills the hand instead of white (hair and shirt are unused).",
        obj([], style={"enum": ["illustrated"]}, target=TARGET, palette=PALETTE),
        (*COMMON, *HAND_ACTIONS),
        (56, 64),  # people.yaml hand.view
        {"type": "hand", "style": "illustrated", "target": "/title/text"},
        ("target",),
    ),
]

POSE_ACTION = Action(
    "pose",
    "A `person` moves its arms to `pose` over the entry (stand, phone-call, laptop, point,"
    " wave); a phone or laptop fades in or out with it.",
    obj(["pose"], pose=POSE),
    0.4,
    example={"at": 1, "target": "ana", "action": "pose", "pose": "wave"},
    drives=("pose",),
)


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
