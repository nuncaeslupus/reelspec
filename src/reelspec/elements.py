"""Element registry: name -> docs line, schema fragment, default size, accepted actions.

Same shape as the template registry, so the v0.5 plugin API only opens it up. Each
group's entries live in their own module (`elements_basic.py`, ...), registered below, and
are drawn by `runtime/elements/*.js`; each name also exists in the page's JS registry.
Element names share one name space with templates, actions, skins and themes, so an
element that would clash with a template is `frame-<name>`.
"""

from dataclasses import dataclass, field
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
from reelspec.elements_annotations import ANNOTATIONS  # noqa: E402
from reelspec.elements_basic import BASIC_ELEMENTS  # noqa: E402  (entries need Element)
from reelspec.elements_chart import CHART_ELEMENTS  # noqa: E402
from reelspec.elements_connect import CONNECT_ELEMENTS  # noqa: E402
from reelspec.elements_extra import EXTRA_ELEMENTS  # noqa: E402
from reelspec.elements_flow import FLOW_ELEMENTS  # noqa: E402
from reelspec.elements_frames import FRAMES  # noqa: E402
from reelspec.elements_people import VOICE_ELEMENTS  # noqa: E402
from reelspec.elements_run import RUN_ELEMENTS  # noqa: E402
from reelspec.elements_uikit import UIKIT  # noqa: E402

ELEMENTS.update(
    (e.name, e)
    for e in [*BASIC_ELEMENTS, *ANNOTATIONS, *FRAMES, *UIKIT, *AI_ELEMENTS, *DATA_ELEMENTS]
)
ELEMENTS.update((e.name, e) for e in [*EXTRA_ELEMENTS, *CONNECT_ELEMENTS, *FLOW_ELEMENTS])
ELEMENTS.update((e.name, e) for e in BRAND_ELEMENTS)
ELEMENTS.update((e.name, e) for e in VOICE_ELEMENTS)
ELEMENTS.update((e.name, e) for e in CHART_ELEMENTS)
ELEMENTS.update((e.name, e) for e in RUN_ELEMENTS)

# v0.5 T12: people, the illustrated hand, the `pose` action and the vendored icons
from reelspec.actions import ACTIONS  # noqa: E402
from reelspec.elements_people import PEOPLE_ELEMENTS, POSE_ACTION, with_icons  # noqa: E402

ELEMENTS.update((e.name, e) for e in PEOPLE_ELEMENTS)
ELEMENTS["icon"] = with_icons(ELEMENTS["icon"])
ACTIONS[POSE_ACTION.name] = POSE_ACTION
