"""The parts by what a video shows, for `reelspec find people` and the like: each group's parts,
what to say of them, and the guide (`reelspec guide NAME`) that tells how to use them together.

Every element, action and template is in one group (tests/test_find.py), but for the two that
reelspec makes by itself.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Group:
    use: str
    guide: str  # "" when the parts' own fields say enough
    template: str = ""
    element: str = ""
    action: str = ""

    def parts(self) -> list[str]:
        kinds = ("template", "element", "action")
        return [f"{kind}:{name}" for kind in kinds for name in getattr(self, kind).split()]


MADE = ("element:chart-ref", "element:diagram-piece")  # never written on a board
GROUPS = {
    "people": Group(
        "characters that stand, walk, talk and point",
        "characters",
        element="person hand team",
        action="pose walk jump look talk gesture",
    ),
    "places": Group(
        "maps and routes; sea, dunes, hills, clouds; sun, lamp", "maps", element="map relief light"
    ),
    "objects": Group(
        "vehicles, animals, weather, solids, rooms, drawings, pictures, shapes and icons",
        "drawings",
        template="gallery zoom layers",
        element="image video svg shape icon clock logo brand-logo logo-wall sticker qr"
        " before-after vehicle animal weather solid room",
        action="morph become",
    ),
    "data": Group(
        "charts, numbers, counts and tables",
        "charts",
        template="numbers",
        element="chart kpi growth counter bar periods table waveform",
        action="count",
    ),
    "process": Group(
        "steps, flows, diagrams and timelines",
        "diagrams",
        template="diagram steps board stack",
        element="diagram flow connector timeline stepper checklist run",
    ),
    "text": Group(
        "titles, words that move, quotes and notes",
        "motion",
        template="title outro quote",
        element="text math badge footnote quote callout balloon highlight arrow cta list",
        action="typewriter scramble-in scramble-out wave glitch flip-in flip-out insert",
    ),
    "screens": Group(
        "apps, web pages, phones, terminals, code, chats and the cursor",
        "canvas",
        template="chat split terminal window compare device shot",
        element="frame-window frame-browser frame-device frame-terminal html cursor kbd composer"
        " bubble button modal popup consent toast search tooltip prompt-box agent-message thinking"
        " tool-call diff file-tree extension-popup model-badge sessions edit-list connector-row",
        action="click hover tap swipe type scroll send stream tick show-tooltip",
    ),
    "layout": Group(
        "cards, rows and grids that place what they hold",
        "layouts",
        template="features promo",
        element="block group stack row grid split overlay center card feature-grid",
    ),
    "effects": Group(
        "confetti, smoke, shines, bangs and ways to appear or leave",
        "effects",
        element="particles shine bang countdown ripple sparkle",
        action="fade-in fade-out slide-in slide-out pop-in pop-out scale-in scale-out blur-in"
        " blur-out wipe-in wipe-out scatter-in scatter-out explode-in explode-out drop-in drop-out"
        " dust-in dust-out pixelate-in pixelate-out genie-in genie-out burst",
    ),
    "moves": Group(
        "moving, turning, drawing and changing what is there, and the camera",
        "motion",
        action="move animate along set remove grow draw pulse wiggle glow spotlight shake stick"
        " marquee boil flip zoom-to pan follow turn",
    ),
}
