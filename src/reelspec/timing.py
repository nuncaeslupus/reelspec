"""`repeat`, `stagger` and lists of targets, on every timeline entry (drawn by
`runtime/canvas.js`, which spreads a list into one entry per target and wraps the clock of
a repeated one).

An entry plays `repeat` times over, `dur` seconds each, or with `loop` to the scene's end;
each target of a list starts `stagger` seconds after the one before it.
"""

from typing import Any

from reelspec.elements import timelines_of

Json = dict[str, Any]

# actions that take no `repeat`, and why
NO_REPEAT = {
    "set": "it changes fields once, at its start",
    "insert": "it adds one row; write an entry for each row",
    "remove": "it takes one row out; write an entry for each row",
    "tick": "it checks one row; write an entry for each row",
    "send": "it empties the composer, so there is nothing to send again",
    "marquee": "it already runs to the scene's end",
    "boil": "it already runs to the scene's end",
    "become": "it turns into the other diagram once; write an entry for each turn",
    "follow": "it already holds its target to the scene's end",
}
# actions that take no list of targets, so no `stagger`: these move the one camera
NO_STAGGER = {
    name: "a scene has one camera" for name in ("zoom-to", "pan", "follow", "turn", "shake")
}


def is_list(target: Any) -> bool:
    """A list of targets (a region's numbers are one target)."""
    return isinstance(target, list) and bool(target) and all(isinstance(t, str) for t in target)


def targets_of(entry: Json) -> list[Any]:
    """An entry's targets, one by one."""
    target = entry.get("target")
    return list(target) if isinstance(target, list) and is_list(target) else [target]


def span(entry: Json, dur: float) -> float:
    """An entry's seconds from one pass's `dur`: its passes (one for `loop`), then the wait
    of its last target."""
    repeat, waits = entry.get("repeat"), len(targets_of(entry)) - 1
    passes = repeat if isinstance(repeat, int | float) else 1  # a schema integer may be 3.0
    return float(dur * passes + (entry.get("stagger", 0) * waits if waits else 0))


def shares(entry: Json, start: float, end: float) -> list[tuple[str, float, float]]:
    """(target, start, end) of each target of an entry that runs from `start` to `end`."""
    targets = targets_of(entry)
    lag = entry.get("stagger", 0) if is_list(entry.get("target")) else 0
    wait = lag * (len(targets) - 1)
    return [
        (t if isinstance(t, str) else repr(t), start + n * lag, end - wait + n * lag)
        for n, t in enumerate(targets)
    ]


def error(entry: Json) -> tuple[str, str] | None:
    """(field, why) for a `repeat` or `stagger` that its action or target has no use for."""
    action = entry["action"]
    if "repeat" in entry and action in NO_REPEAT:
        return "repeat", f"{action!r} takes no repeat: {NO_REPEAT[action]}"
    if "stagger" in entry and action in NO_STAGGER:
        return "stagger", f"{action!r} takes no stagger: {NO_STAGGER[action]}"
    # `along` always took one on a single target; beside a `set` it may be the target's field
    if "stagger" in entry and not is_list(entry["target"]) and action not in ("along", "set"):
        return "stagger", "stagger needs a list: target: [one, two, three]"
    return None


def moves_on(scene: Json) -> bool:
    """Something in the scene moves to its end: a `boil` without `dur`, a `loop`, or the sea."""
    from reelspec.elements import elements_of
    from reelspec.elements_relief import alive

    if any(alive(el) for _, el in elements_of(scene)):
        return True
    entries = [e for _, line in timelines_of(scene) for e in line]
    return any(
        e.get("repeat") == "loop" or (e.get("action") == "boil" and e.get("dur") is None)
        for e in entries
    )
