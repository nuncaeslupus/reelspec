"""`variants`: a board's or a style's own kinds of what comes in kinds: a `figure`, a `gait`,
a `texture`, a `relief`, a `light`. Each is a name for settings over a `kind`, which may be
another variant, and is written wherever a built-in one is. `use_variants` puts the settings in its
place, so that nothing after it knows of variants."""

from typing import Any

from reelspec.elements_light import LIGHT
from reelspec.elements_people import GAIT
from reelspec.elements_relief import RELIEF
from reelspec.figures import OWN
from reelspec.model import Finding, _pointer
from reelspec.templates import STR, Json, obj
from reelspec.textures import BASES, SETTINGS, over

USE: Json = {**STR, "description": "What it is and when to use it, in the words `find` looks for."}
NESTED: Json = {"type": ["string", "object"]}
FIELDS = ("figure", "gait", "texture")  # written as `figure: NAME`; the others are elements
_TAKES = {"figure": ["person"], "gait": [], "texture": ["shape", "relief"]}  # the elements
_SETTINGS: dict[str, Json] = {
    "figure": OWN | {"gait": NESTED},
    "gait": GAIT["anyOf"][1]["properties"],
    "texture": SETTINGS["properties"],
    "relief": RELIEF.schema["properties"] | {"texture": NESTED},
    "light": LIGHT.schema["properties"],
}
VARIANTS: Json = obj(
    [],
    **{
        base: {
            "type": "object",
            "description": f"Your own kinds of `{base}` by name: settings over a `kind`.",
            "additionalProperties": obj([], **{**fields, "kind": STR, "use": USE}),
        }
        for base, fields in _SETTINGS.items()
    },
)
VARIANTS["description"] = (
    "Your own kinds, used by name wherever a built-in one is:"
    " `{figure: {luis: {kind: boy, hair: curly}}, gait: {proud: {energy: 0.8}}}`."
)


def _settings(own: Json) -> Json:
    return {k: v for k, v in own.items() if k != "use"}


def _known(base: str) -> list[str]:
    return [*BASES[base], *(["walk"] if base == "gait" else [])]


def _names(base: str, own: Json) -> str:
    return ", ".join(map(str, [*own, *_known(base)]))


def _whole(base: str, own: Json) -> tuple[Json, list[tuple[str, str]]]:
    """Each variant with its settings down to a built-in kind; and what is wrong, by name."""
    done: Json = {}
    wrong = []
    for name in own:
        said, seen = _settings(own[name]), {name}
        while isinstance(kind := said.pop("kind", None), str) and kind in own and kind not in seen:
            seen.add(kind)
            said = over(_settings(own[kind]), said)
        if isinstance(kind, str):  # the schema says of any other
            said["kind"] = kind
            if kind not in _known(base):
                wrong.append((name, f"no `{base}` is called {kind!r}: {_names(base, own)}"))
        elif kind is None and base in ("relief", "light"):
            wrong.append((name, f"it needs a `kind`: {_names(base, own)}"))
        done[name] = said
    return done, wrong


def use_variants(board: Any) -> tuple[Any, list[Finding]]:
    """The board with the settings of each variant where its name was."""
    given = board.get("variants") if isinstance(board, dict) else None
    if not isinstance(given, dict):
        return board, []
    whole: Json = {}
    findings = []
    for base in _SETTINGS:
        own = given.get(base)
        if not isinstance(own, dict) or not all(isinstance(v, dict) for v in own.values()):
            continue  # the schema says it
        whole[base], wrong = _whole(base, own)
        for name, why in wrong:
            at = _pointer(["variants", base, name, "kind"])
            findings.append(Finding(at, "E-SCHEMA", "error", why))
    for base, own in whole.items():  # what one names of another base
        for name in own:
            for field, value in given[base][name].items():
                if field in FIELDS and isinstance(value, str):
                    others = whole.get(field, {})
                    if value not in others and value not in _known(field):
                        at = _pointer(["variants", base, name, field])
                        why = f"no `{field}` is called {value!r}: {_names(field, others)}"
                        findings.append(Finding(at, "E-SCHEMA", "error", why))

    # `inside`: the bases it is in the settings of; none is in its own
    def put(base: str, said: Any, inside: tuple[str, ...]) -> Any:
        own, inside = whole.get(base, {}), (*inside, base)
        if isinstance(said, str):
            return walk(own[said], inside) if said in own else said
        if isinstance(said, dict) and isinstance(kind := said.get("kind"), str) and kind in own:
            said = over(own[kind], {k: v for k, v in said.items() if k != "kind"})
        return walk(said, inside)

    def walk(node: Any, inside: tuple[str, ...] = ()) -> Any:
        if isinstance(node, list):
            return [walk(x, inside) for x in node]
        if not isinstance(node, dict):
            return node
        base = node.get("type")
        own = whole.get(base, {}) if base in ("relief", "light") else {}
        if isinstance(kind := node.get("kind"), str) and kind in own:
            node = over(own[kind], {k: v for k, v in node.items() if k != "kind"})
        takes = [k for k in FIELDS if k not in inside and (base is None or base in _TAKES[k])]
        said = {k: put(k, v, inside) if k in takes else walk(v, inside) for k, v in node.items()}
        if base == "vehicle" and "rider" in node:
            said["rider"] = put("figure", node["rider"], inside)
        return said

    if "scenes" not in board:
        return board, findings
    return board | {"scenes": walk(board["scenes"])}, findings
