"""Action registry: name -> docs line, params schema, default duration.

Actions are what a timeline entry does to its target. An element entry lists the actions
it accepts; `camera` actions target the scene's camera instead of an element. Each
group's entries live in their own module (`actions_basic.py`, ...), registered below, and
are drawn by `runtime/actions/*.js`. Built-ins register through the plugin API.
"""

from dataclasses import dataclass, field
from typing import Any

Json = dict[str, Any]


@dataclass(frozen=True)
class Action:
    name: str
    doc: str
    params: Json  # closed object schema of the params (beside at, target, action, dur, ease)
    dur: float  # default seconds when an entry gives no `dur`
    camera: bool = False  # targets `camera`, not an element
    enter: bool = (
        False  # an element whose first entry (set, animate, boil aside) is this starts hidden
    )
    ease: str | None = None  # built-in ease (runtime's own); the theme's motion.ease skips it
    example: Json = field(default_factory=dict)
    targets: tuple[str, ...] = ()  # params naming an element id, a field pointer or a region
    words: tuple[str, ...] = ()  # what those params may say instead (`left`)
    # what it drives on its target (`opacity`, `scale`, `position`, `camera`, ...): two
    # entries on one target sharing one at once are `E-TIMELINE`
    drives: tuple[str, ...] = ()
    every: bool = False  # every element accepts it (beside each element's own actions)

    def drives_of(self, entry: Json) -> set[str]:
        """What this entry drives: `animate` only the keys of its `to`; a `set` and a `flip`
        that change the target's `text` share that too, and such a `flip` drives what
        `typewriter` does. With `unit` it draws the text's letters itself."""
        if "unit" in entry:
            return {*self.drives, "letters"}
        if self.name == "animate":
            return animate_drives(entry)
        if self.name == "set" and "text" in set_props(entry):
            return {*self.drives, "props.text"}
        if self.name == "flip" and "text" in entry:
            return {*self.drives, "props.text", "text"}
        return set(self.drives)


ACTIONS: dict[str, Action] = {}


from reelspec.actions_ai import AI_ACTIONS  # noqa: E402  (entries need Action)
from reelspec.actions_ai import stream_durs as stream_durs  # noqa: E402  (for resolve)
from reelspec.actions_basic import BASIC_ACTIONS  # noqa: E402
from reelspec.actions_boil import BOIL  # noqa: E402
from reelspec.actions_camera import CAMERA_ACTIONS  # noqa: E402
from reelspec.actions_cursor import CURSOR_ACTIONS  # noqa: E402
from reelspec.actions_diagram import BECOME_ACTION  # noqa: E402
from reelspec.actions_extra import EXTRA_ACTIONS  # noqa: E402
from reelspec.actions_flip import FLIP_ACTIONS  # noqa: E402
from reelspec.actions_genie import GENIE_ACTIONS  # noqa: E402
from reelspec.actions_inplace import INPLACE_ACTIONS, set_props  # noqa: E402
from reelspec.actions_letters import LETTER_ACTIONS  # noqa: E402
from reelspec.actions_motion import MOTION_ACTIONS, animate_drives  # noqa: E402
from reelspec.plugins import BUILTIN, Api  # noqa: E402

_api = Api(BUILTIN)
for _a in [
    *BASIC_ACTIONS, *INPLACE_ACTIONS, *AI_ACTIONS, *CURSOR_ACTIONS, *CAMERA_ACTIONS,
    *EXTRA_ACTIONS, *GENIE_ACTIONS, *MOTION_ACTIONS, *LETTER_ACTIONS,
    BECOME_ACTION,
    BOIL,
    *FLIP_ACTIONS,
]:  # fmt: skip
    _api.action(_a)
_api.commit()
