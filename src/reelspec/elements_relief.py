"""`relief`: layers of one wavy line, which its settings make a sea, dunes, mountains or clouds.
Drawn by `runtime/elements/relief.js` from what `resolve_bases` puts in `_of`."""

from reelspec.elements import Element, elements_of, timelines_of
from reelspec.elements_animals import animal_of
from reelspec.elements_basic import COMMON
from reelspec.elements_light import alive as shining
from reelspec.elements_light import light_of
from reelspec.elements_vehicles import rides, vehicle_of
from reelspec.elements_weather import weather_of
from reelspec.templates import POS, STR, Json, obj
from reelspec.textures import BASES, DRIFT, SHARE, TEXTURE, moves, over, texture_of

RELIEF: Element = Element(
    "relief",
    f"Land, water or clouds in layers, from far to near: `kind: {'|'.join(BASES['relief'])}`,"
    " and any setting over it. 0 to 1: `sharp` (0 round, 1 a peak, -1 a bulge), `rough`,"
    " `vary` (how unlike its crests are), `shade`, `swell`, `recede` (how much smaller the"
    " far layers are); `lean` -1 to 1. `colors`"
    " far to near, `height` and `length` px of a crest, `layers`, `horizon` (0 top, 0.95 low)"
    " where the far one lies, `drift` px/s, `crest` its line, `cap` the snow on top, `haze`,"
    " `texture`, `light`, `seed`.",
    obj(
        ["kind"],
        kind={"enum": list(BASES["relief"])},
        colors={"type": "array", "items": STR, "minItems": 1, "maxItems": 6},
        layers={"type": "integer", "minimum": 1, "maximum": 12},
        height={"type": "number", "exclusiveMinimum": 0, "maximum": 20000},
        length={"type": "number", "minimum": 20, "maximum": 20000},
        horizon={"type": "number", "minimum": 0, "maximum": 0.95},
        sharp={"type": "number", "minimum": -1, "maximum": 1},
        lean={"type": "number", "minimum": -1, "maximum": 1},
        rough=SHARE,
        vary=SHARE,
        steps={"type": "integer", "minimum": 0, "maximum": 12},
        shade=SHARE,
        swell=SHARE,
        recede=SHARE,
        drift=DRIFT,
        crest=obj([], color=STR, width=POS, amount=SHARE),
        cap=obj([], color=STR, amount=SHARE),
        haze=obj([], color=STR, amount=SHARE),
        light=obj([], amount=SHARE, color=STR, **{"from": {"enum": ["left", "right"]}}),
        texture=TEXTURE,
        seed={"type": "integer", "minimum": 0},
    ),
    COMMON,
    (1920, 700),
    {"type": "relief", "kind": "sea"},
)
RELIEF_ELEMENTS = [RELIEF]
PLAIN: Json = {  # what a preset leaves out
    "horizon": 0.15, "sharp": 0, "lean": 0, "rough": 0, "vary": 0.6, "steps": 0, "shade": 0,
    "swell": 0, "recede": 0.5, "drift": 0, "light": {"from": "left", "amount": 0.5},
    "crest": None, "cap": None, "haze": None, "texture": None,
}  # fmt: skip
WHOLE: Json = {  # of those that take several, what one leaves out
    "crest": {"color": "#ffffff", "width": 2, "amount": 0.6},
    "cap": {"color": "#ffffff", "amount": 0.4},
    "haze": {"color": "#ffffff", "amount": 0.5},
    "light": PLAIN["light"],
}


def relief_of(el: Json) -> Json:
    """All the settings of a `relief`."""
    names = RELIEF.schema["properties"].keys() - {"kind", "seed"}
    under = PLAIN | BASES["relief"][el["kind"]]
    all_ = over(under, {k: el[k] for k in names if k in el and k != "texture"})
    for k, whole in WHOLE.items():
        if all_[k] is not None:
            all_[k] = whole | all_[k]
    said = el.get("texture", under["texture"])
    return all_ | {"texture": said and texture_of(said)}


def in_order(line: list[Json]) -> list[Json]:
    """A timeline by the moment each entry starts, as the page plays it."""
    at = [entry.get("at", 0) for entry in line]
    return sorted(line, key=lambda e: e.get("at", 0)) if all(map(_number, at)) else line


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def resolve_bases(board: Json) -> None:
    """Put in each element of a base what the page draws it from, and in each walk its gait."""
    from reelspec.actions_inplace import set_props
    from reelspec.elements_people import gait_of
    from reelspec.figures import figure_of, said_of
    from reelspec.layers import resolve_layers
    from reelspec.presets import design_size, of_board
    from reelspec.real import Places, natural

    preset = of_board(board)
    screen = design_size(preset) if preset else (0, 0)
    for scene in board["scenes"]:
        own: Json = {}  # the way of walking of each figure
        people = {
            el["id"]: el
            for _, el in elements_of(scene)
            if el.get("type") == "person" and "id" in el
        }
        wide = (scene.get("canvas") or {}).get("size", screen)[0]
        grown: Json = {}  # every size a solid takes later
        for _, el in elements_of(scene):
            if el.get("type") == "person" and "figure" in el:
                el["_figure"] = figure_of(el["figure"])
                if "gait" in (said := said_of(el["figure"])):
                    own[el.get("id")] = said["gait"]
        for _, line in timelines_of(scene):
            there = Places((el for _, el in elements_of(scene)), wide)
            for entry in in_order(line):
                to = set_props(entry) if entry.get("action") == "set" else entry.get("to")
                if isinstance(to, dict) and "dims" in to:
                    named = entry.get("target")
                    for name in named if isinstance(named, list) else [named]:
                        grown.setdefault(str(name), []).append(to["dims"])
                if entry.get("action") != "walk":
                    there.read(entry)
                    continue
                if "gait" in entry:
                    entry["_gait"] = gait_of(entry["gait"])
                elif own:
                    entry["_gaits"] = {k: gait_of(v) for k, v in own.items() if k}
                named = entry.get("target")
                takes = [
                    natural(way, people[k], entry.get("gait") or own.get(k) or "walk")
                    for k in (named if isinstance(named, list) else [named])
                    if isinstance(k, str) and k in people and (way := there.walk(entry, k))
                ]
                if known := [s for s in takes if s]:
                    entry["_natural"] = max(known)
                    if "dur" not in entry:
                        entry["_paced"] = True
                        entry["dur"] = round(max(0.4, max(known)), 2)
        for path, el in elements_of(scene):
            if "texture" in (look := el.get("filter") or {}):
                el["filter"] = look | {"texture": texture_of(look["texture"])}
            if el.get("type") == "relief" and el.get("kind") in BASES["relief"]:
                el["_of"] = relief_of(el)
            elif el.get("type") == "vehicle":
                el["_of"] = vehicle_of(el)
            elif el.get("type") == "solid" and str(el.get("id")) in grown:
                el["_grown"] = grown[str(el["id"])]
            elif el.get("type") == "animal":
                el["_of"] = animal_of(el)
            elif el.get("type") == "weather":
                el["_of"] = weather_of(el)
            elif el.get("type") == "light" and el.get("kind") in BASES["light"]:
                el["_of"] = light_of(el)
                if not el["_of"]["disc"] and path[0] == "canvas" and "blend" not in el:
                    el["blend"] = "hard-light"
                    el["_of"]["blended"] = True
            elif el.get("type") == "shape" and "texture" in el and el.get("kind") != "line":
                el["_texture"] = texture_of(el["texture"])

        if isinstance(canvas := scene.get("canvas"), dict):
            resolve_layers(canvas, canvas.get("size", screen))


def alive(el: Json) -> bool:
    """Whether a resolved element of a base moves by itself all the time."""
    if el.get("type") == "light" and "_of" in el:
        return shining(el["_of"])
    if el.get("type") in ("animal", "weather"):  # it breathes, flies or swims; it rains
        return True
    if "_afloat" in el:
        return True
    if el.get("type") == "solid":
        return bool(el.get("spin"))
    if el.get("type") == "map":
        return any("weather" in p for p in el.get("points", []))
    if el.get("type") == "vehicle" and "_of" in el:
        return rides(el["_of"])
    if el.get("type") == "clock":  # its second hand
        return bool(el.get("seconds"))
    of, texture = el.get("_of") or {}, el.get("_texture") or (el.get("_of") or {}).get("texture")
    return bool(of.get("drift") or of.get("swell") or (texture and moves(texture)))


def example(kind: str) -> Json:
    """How a preset is written on a board of 1920 by 1080."""
    return {"type": "relief", "kind": kind, "at": [0, 380, 1920, 700]}
