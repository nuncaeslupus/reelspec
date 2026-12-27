"""The `weather` element: a sky of a kind that moves by itself (runtime/elements/weather.js). A
point of a `map` takes one too, as `weather`."""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import STR, Json, obj

KINDS = ("sun", "moon", "partly-cloudy", "cloudy", "rain", "storm", "snow", "fog", "wind")
COLORS = {
    "sun": "#f9b52b",
    "moon": "#f2dfa0",
    "cloud": "#dfe7ef",
    "dark": "#9fb0c3",
    "rain": "#3f9be0",
    "snow": "#ffffff",
    "bolt": "#ffc933",
}


def weather_of(el: Json) -> Json:
    """Its colours, with its own over the usual ones."""
    own: dict[str, str] = el.get("colors", {})
    return {**COLORS, **own}


WEATHER = Element(
    "weather",
    f"The weather as a drawing that moves by itself: `kind` {', '.join(KINDS)}. `colors`:"
    f" {', '.join(COLORS)}. On a `map`, a point takes it as `weather: rain`.",
    obj(["kind"], kind={"enum": list(KINDS)}, colors=obj([], **dict.fromkeys(COLORS, STR))),
    COMMON,
    (240, 240),
    {"type": "weather", "kind": "partly-cloudy"},
)
WEATHER_ELEMENTS = [WEATHER]
