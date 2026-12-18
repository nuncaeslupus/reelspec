"""People, the illustrated hand and vendored icons (R28, X2-a), drawn by
`runtime/elements/people.js`.

`person` and `hand` are drawn from parts in `assets/people.yaml`; the `pose` action tweens a
person's arms to another pose. `icon` gains the Lucide (ISC) icons in `assets/icons/`, each
listed with its sha256 in `manifest.json` (licence: `LICENSES/lucide.txt`). The page gets
both as data: `python -m reelspec.elements_people` writes them into people.js's `DATA` line
(a test checks it matches).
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


def data_line() -> str:
    """people.js's `DATA` line: the icons' nodes and people.yaml."""
    data = {"icons": {n: icon_nodes(n) for n in MANIFEST["icons"]}, "people": PEOPLE}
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
        "An illustrated pointing hand (`style: illustrated`) with the cursor actions move,"
        " hover, click and tap; its fingertip sits on `at` [x, y] or its target's centre."
        " `palette: [skin, hair, shirt]` colours the skin and the cuff.",
        obj([], style={"enum": ["illustrated"]}, target=TARGET, palette=PALETTE),
        (*COMMON, *HAND_ACTIONS),
        (48, 64),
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


def write_runtime(js: Path) -> None:
    text = js.read_text(encoding="utf-8")
    js.write_text(DATA_LINE.sub(lambda _: data_line(), text, count=1), encoding="utf-8")


if __name__ == "__main__":
    from reelspec.runtime import RUNTIME_DIR

    write_runtime(RUNTIME_DIR / "elements" / "people.js")
