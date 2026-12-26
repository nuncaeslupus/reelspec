"""`E-MASK` (browser): a `mask` that hides all of its element, for as long as it is on screen.

Each masked element is drawn by itself, with its mask and without it, at `MOMENTS` of its
scene, then every `STEP` of it: the mask is wrong when there is something to show at one of
them and it shows none of it at any. Nothing is drawn on a board without a `mask`.
"""

import io
import math
from typing import Any

from PIL import Image

from reelspec.model import Finding
from reelspec.runtime import Session
from reelspec.timeline import SceneTime, Timeline

MOMENTS = (0.98, 0.5)  # shares of a scene: most masks show something at one of these
STEP = 0.1  # seconds between the looks at one that does not
FAINT = 8  # of 255: less than this is not seen
MESSAGE = (
    "the `mask` hides all of this element: put its shape or text over what the element draws"
    " (`at` is measured inside the element)"
)

ALONE = """([ptr, how]) => {
  document.documentElement.classList.toggle('alone', ptr != null);
  for (const n of document.querySelectorAll('[data-alone]')) delete n.dataset.alone;
  const n = ptr != null && document.querySelector('[data-masked="' + CSS.escape(ptr) + '"]');
  if (n) n.dataset.alone = how;
}"""


def _shows(session: Session, pointer: str, how: str) -> bool:
    session.page.evaluate(ALONE, [pointer, how])
    try:
        with Image.open(io.BytesIO(session.cutout())) as im:
            _, most = im.convert("RGBA").getchannel("A").getextrema()
    finally:
        session.page.evaluate(ALONE, [None, ""])
    return isinstance(most, int | float) and most > FAINT


def _hides(session: Session, pointer: str, time: SceneTime) -> bool:
    """The element has something to show in its scene, and its mask shows none of it."""
    steps = math.ceil(time.dur / STEP)
    something = False
    for share in (*MOMENTS, *((k + 0.5) / steps for k in range(steps))):
        session.seek(time.start + share * time.dur)
        if _shows(session, pointer, "masked"):
            return False
        something = something or _shows(session, pointer, "bare")
    return something


def mask_checks(session: Session, board: dict[str, Any], tl: Timeline) -> list[Finding]:
    out = []
    for i, (scene, time) in enumerate(zip(board["scenes"], tl.scenes, strict=True)):
        overlays = scene.get("overlays") or []
        lists = {
            "canvas/elements": (scene.get("canvas") or {}).get("elements") or [],
            **(
                {"overlays/elements": overlays.get("elements") or []}
                if isinstance(overlays, dict)
                else {"overlays": overlays}
            ),
        }
        for path, elements in lists.items():
            for j, el in enumerate(elements):
                if "mask" not in el:
                    continue
                ptr = f"/scenes/{i}/{path}/{j}"
                if _hides(session, ptr, time):
                    out.append(Finding(ptr + "/mask", "E-MASK", "error", MESSAGE, scene=i))
    return out
