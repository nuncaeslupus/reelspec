"""Element registry: name -> docs line, schema fragment, default size, accepted actions.

Built-ins register through the plugin API (`plugins.Api`), as a plugin's elements do. Each
group's entries live in their own module (`elements_basic.py`, ...), registered below, and
are drawn by `runtime/elements/*.js`; each name also exists in the page's JS registry.
Element names share one name space with templates, actions, skins and themes, so an
element that would clash with a template is `frame-<name>`.
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

Json = dict[str, Any]


@dataclass(frozen=True)
class Element:
    name: str
    doc: str
    schema: Json  # closed object schema of the element's own fields (beside type, id, at, in, skin)
    actions: tuple[str, ...]  # action names it accepts
    size: tuple[float, float] | None = None  # default [w, h] in design-space px
    example: Json = field(default_factory=dict)
    targets: tuple[str, ...] = ()  # fields naming an element id, a field pointer or a region
    style_keys: tuple[str, ...] = ()  # keys a `styles:` rule may set on it (v0.6 R43)
    measure: Callable[[Json], tuple[float, float]] | None = None  # el -> (w, h); v0.7 layout


ELEMENTS: dict[str, Element] = {}

Parts = list[str | int]


def elements_of(scene: Any) -> list[tuple[Parts, Any]]:
    """(path below the scene, element) for the canvas's elements, then the overlays'."""
    if not isinstance(scene, dict):
        return []
    out: list[tuple[Parts, Any]] = []
    canvas, overlays = scene.get("canvas"), scene.get("overlays")
    if isinstance(canvas, dict) and isinstance(canvas.get("elements"), list):
        out += [(["canvas", "elements", j], e) for j, e in enumerate(canvas["elements"])]
    if isinstance(overlays, list):
        out += [(["overlays", j], e) for j, e in enumerate(overlays)]
    elif isinstance(overlays, dict) and isinstance(overlays.get("elements"), list):
        out += [(["overlays", "elements", j], e) for j, e in enumerate(overlays["elements"])]
    return out


def timelines_of(scene: Any) -> list[tuple[Parts, list[Any]]]:
    """(path below the scene, entries) for the canvas's timeline and the overlays'."""
    if not isinstance(scene, dict):
        return []
    out: list[tuple[Parts, list[Any]]] = []
    for key in ("canvas", "overlays"):
        part = scene.get(key)
        if isinstance(part, dict) and isinstance(part.get("timeline"), list):
            out.append(([key, "timeline"], part["timeline"]))
    return out


from reelspec.brand import BRAND_ELEMENTS  # noqa: E402
from reelspec.elements_ai import AI_ELEMENTS, DATA_ELEMENTS  # noqa: E402
from reelspec.elements_animals import ANIMAL_ELEMENTS  # noqa: E402
from reelspec.elements_annotations import ANNOTATIONS  # noqa: E402
from reelspec.elements_basic import BASIC_ELEMENTS  # noqa: E402  (entries need Element)
from reelspec.elements_chart import CHART_ELEMENTS  # noqa: E402
from reelspec.elements_clock import CLOCK_ELEMENTS  # noqa: E402
from reelspec.elements_connect import CONNECT_ELEMENTS  # noqa: E402
from reelspec.elements_diagram import DIAGRAM_ELEMENTS  # noqa: E402
from reelspec.elements_effects import EFFECT_ELEMENTS  # noqa: E402
from reelspec.elements_extra import EXTRA_ELEMENTS  # noqa: E402
from reelspec.elements_flow import FLOW_ELEMENTS  # noqa: E402
from reelspec.elements_frames import FRAMES  # noqa: E402
from reelspec.elements_light import LIGHT_ELEMENTS  # noqa: E402
from reelspec.elements_map import MAP_ELEMENTS  # noqa: E402

# v0.5 T12: people, the illustrated hand, the `pose` action and the vendored icons
from reelspec.elements_people import (  # noqa: E402
    PEOPLE_ACTIONS,
    PEOPLE_ELEMENTS,
    VOICE_ELEMENTS,  # noqa: E402
)
from reelspec.elements_periods import PERIODS_ELEMENTS  # noqa: E402
from reelspec.elements_relief import RELIEF_ELEMENTS  # noqa: E402
from reelspec.elements_run import RUN_ELEMENTS  # noqa: E402
from reelspec.elements_space import SPACE_ELEMENTS  # noqa: E402
from reelspec.elements_story import STORY_CHECK, STORY_ELEMENTS  # noqa: E402
from reelspec.elements_uikit import UIKIT  # noqa: E402
from reelspec.elements_vehicles import VEHICLE_ELEMENTS  # noqa: E402
from reelspec.elements_weather import WEATHER_ELEMENTS  # noqa: E402
from reelspec.emphasis import with_emphasis  # noqa: E402
from reelspec.layout import LAYOUT_ELEMENTS  # noqa: E402
from reelspec.plugins import BUILTIN, Api  # noqa: E402
from reelspec.styles import builtin_style_keys  # noqa: E402

_api = Api(BUILTIN)
for _e in [
    *BASIC_ELEMENTS, *ANNOTATIONS, *FRAMES, *UIKIT, *AI_ELEMENTS, *DATA_ELEMENTS,
    *EXTRA_ELEMENTS, *EFFECT_ELEMENTS, *CONNECT_ELEMENTS, *FLOW_ELEMENTS,
    *BRAND_ELEMENTS, *VOICE_ELEMENTS, *CHART_ELEMENTS, *RUN_ELEMENTS,
    *PEOPLE_ELEMENTS, *LAYOUT_ELEMENTS, *STORY_ELEMENTS,
    *DIAGRAM_ELEMENTS,
    *MAP_ELEMENTS,
    *PERIODS_ELEMENTS,
    *CLOCK_ELEMENTS,
    *VEHICLE_ELEMENTS,
    *ANIMAL_ELEMENTS,
    *WEATHER_ELEMENTS,
    *SPACE_ELEMENTS,
    *RELIEF_ELEMENTS,
    *LIGHT_ELEMENTS,
]:  # fmt: skip
    _e = with_emphasis(replace(_e, style_keys=_e.style_keys or builtin_style_keys(_e.name)))
    _api.element(_e)
for _p in PEOPLE_ACTIONS:
    _api.action(_p)
_api.check(STORY_CHECK)
_api.commit()
