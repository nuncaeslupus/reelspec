"""`reelspec find "show a number growing"`: the parts that fit a need, each ready to paste.

An agent that knows what a scene must do, but not what reelspec calls it, asks here instead of
reading whole lists. Everything a board can name is ranked on the words of the need: a part's
name, the words people use for it (`USES`), its tags and its docs line, rarer words counting
more. Local, no network, no model: the same words always give the same answer, and a need that
nothing fits says so. The best part comes with its whole docs line, its fields and the guide to
read, so nothing else has to be asked; a group's name (`people`, `data`: groups.py) lists its parts.
"""

import argparse
import json
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from reelspec import catalog, drawspec_kinds, figures, kits
from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS
from reelspec.elements_animals import KINDS as ANIMALS
from reelspec.elements_light import example as light_example
from reelspec.elements_people import figure_example, gait_example
from reelspec.elements_relief import example as relief_example
from reelspec.elements_space import SOLIDS
from reelspec.elements_vehicles import KINDS as VEHICLES
from reelspec.elements_weather import KINDS as WEATHERS
from reelspec.groups import GROUPS, MADE
from reelspec.icons import names as icon_names
from reelspec.templates import TEMPLATES, Json
from reelspec.textures import BASES
from reelspec.textures import example as texture_example

# fields that every element takes, each with an element that has it
FIELDS: dict[str, tuple[str, Json]] = {
    "mask": (
        "Any element shown only inside a shape or a text; `animate` moves, turns and zooms it.",
        {"type": "video", "src": "sea.mp4", "at": [0, 0, 1280, 720], "mask": {"text": "SEA"}},
    ),
    "depth": (
        "How far behind the canvas an element stands: a moving camera shifts near things more"
        " than far ones.",
        {"type": "image", "src": "hills.png", "at": [-200, 0, 1680, 720], "depth": 3},
    ),
    "filter": (
        "Blur, brightness, contrast, saturation, hue and tint of any element; `animate` moves it.",
        {
            "type": "image",
            "src": "city.jpg",
            "at": [0, 0, 1280, 720],
            "filter": {"blur": 8, "brightness": 0.6},
        },
    ),
    "blend": (
        "How an element's colours mix with what is behind it: `multiply`, `screen`, `overlay`...",
        {"type": "image", "src": "light.jpg", "at": [0, 0, 1280, 720], "blend": "screen"},
    ),
    "shadow": (
        "In `filter`, of any drawing: the shadow it casts on the ground, away from a `light` by its"
        " id, which may move, or by `lean` and `length`.",
        {"type": "person", "at": [300, 400, 300, 400], "filter": {"shadow": {"light": "sun"}}},
    ),
    "volume": (
        "In `filter`, of any drawing: light from one side makes it round, with a `shine`.",
        {"type": "svg", "src": "apple.svg", "at": [300, 400, 200, 200], "filter": {"volume": 0.6}},
    ),
    "border": (
        "In `filter`, of any drawing: a line round its outline, as of a sticker.",
        {
            "type": "svg",
            "src": "apple.svg",
            "at": [300, 400, 200, 200],
            "filter": {"border": {"color": "#ffffff", "width": 8}},
        },
    ),
    "held_by": (
        "In `at`: any element or block in the hand of a `person`; it goes where the hand goes.",
        {"type": "svg", "src": "apple.svg", "at": {"held_by": "ana", "size": [90, 90]}},
    ),
    "above": (
        "In `at`: standing on another element; so `below`, `left_of`, `right_of` and `in`.",
        {"type": "svg", "src": "lamp.svg", "at": {"above": "table", "size": [120, 200]}},
    ),
}
# elements whose `kind` is a drawing
DRAWN: dict[str, Json] = {
    "vehicle": VEHICLES,
    "animal": ANIMALS,
    "weather": dict.fromkeys(WEATHERS, {}),
    "solid": dict.fromkeys(SOLIDS, {}),
}
TOP = 5
DOC_CHARS = 100
TYPE_CHARS = 60  # a longer type is told by the docs line or `describe`
CLAUSE_CHARS = 70
EXAMPLE_CHARS = 330
WEIGHTS = {"name": 3.0, "uses": 2.5, "tags": 1.5, "doc": 1.0}
LEAST = 0.25  # of the need's weight that the best part must cover, else nothing fits
UNKNOWN = 0.4  # what a word that no part has counts, against one that some part has
CLOSE = 0.4  # of the best part's score: below it a part is not worth listing
ICONS_AT_MOST = 3  # of 2,200, among the parts found
STILL = 0.85  # so does a kind of diagram, against an element of reelspec's own
OWN = 1.3  # and what a style of the user's own has goes before a built-in part as fit
ICON = 0.6  # an icon counts for less than a part of the same name: `phone` is a frame first

DRAW = (
    "Say what is seen (English), or draw it: scenery, characters and props are SVG files that "
    "actions move (`reelspec guide drawings`); an object of simple parts goes in `blocks:` "
    "(`reelspec guide composition`)"
)

# What people call a part, or want it for, beyond its own docs line. A key is `kind:name`.
USES: dict[str, str] = {
    "template:title": "opening intro start headline hook name of the project",
    "template:outro": "ending closing end card install command url link call to action",
    "template:chat": "conversation ask ai assistant question answer prompt",
    "template:split": "code beside its result source output",
    "template:terminal": "command line shell console cli commands output install",
    "template:stack": "cards pile",
    "template:gallery": "several pictures photos images grid collage",
    "template:window": "screenshots of an app slideshow",
    "template:zoom": "compare detail quality magnify close up",
    "template:compare": "before after versus difference old new slider",
    "template:numbers": "bar chart ranking statistics compare values",
    "template:board": "kanban tasks columns cards move workflow",
    "template:steps": "how to instructions process numbered tutorial",
    "template:features": "benefits list icons what it does",
    "template:device": "phone mobile app tablet laptop screenshot",
    "template:quote": "testimonial review customer says",
    "template:shot": "app store listing picture",
    "template:promo": "store tile banner",
    "template:diagram": "architecture schema system graph sequence flowchart",
    "block:title-card": "opening intro start chapter section title",
    "block:hook": "opening intro start first seconds line catch grab attention stop viewer scroll",
    "block:name-tag": "name caption lower third person talking speaker guest role over footage",
    "block:subscribe": "subscribe button bell follow channel reminder click youtube creator",
    "block:big-word": "impact emphasis single word",
    "block:boxed-note": "idea takeaway conclusion handwritten hand drawn",
    "block:big-number": "statistic figure count up metric",
    "block:key-points": "bullets list agenda summary",
    "block:line-chart": "growth trend graph",
    "block:sign-off": "ending closing outro goodbye end",
    "element:text": "emoji words title caption heading paragraph subtitle label sentence",
    "element:math": "formula equation fraction",
    "element:image": "photo picture png jpg screenshot",
    "element:video": "play clip footage recording mp4",
    "element:shape": "rectangle circle box line arc triangle hexagon star background panel",
    "element:icon": "symbol pictogram",
    "element:kbd": "keyboard shortcut key press hotkey",
    "element:arrow": "point pointing at direct attention screenshot",
    "element:callout": "point pointing at screenshot label annotate explain part of the screen",
    "element:balloon": "speech bubble comic says character talks thinks thought dream"
    " shouts whispers phone voice",
    "element:highlight": "mark circle underline attention marker important",
    "element:badge": "new tag notification count",
    "element:footnote": "disclaimer source small print",
    "element:cursor": "mouse pointer click",
    "element:frame-window": "desktop app window",
    "element:frame-browser": "website web page url site",
    "element:frame-device": "phone mobile tablet laptop call",
    "element:frame-terminal": "command line shell console",
    "element:bubble": "chat message sms conversation comment",
    "element:button": "subscribe follow press click",
    "element:card": "panel box name caption lower third",
    "element:list": "bullet points items rows",
    "element:modal": "dialog window confirm",
    "element:toast": "notification alert message saved",
    "element:checklist": "to do tasks done tick",
    "element:table": "rows columns data compare plans pricing",
    "element:stepper": "progress steps chapters stages",
    "element:tooltip": "hint label",
    "element:diff": "code change lines added removed git",
    "element:file-tree": "folders files project structure",
    "element:counter": "count up number growing stars followers rolling",
    "element:bar": "progress loading percent",
    "element:qr": "scan code link phone",
    "element:sparkle": "celebrate magic stars success",
    "element:sticker": "label fun tag",
    "element:particles": "confetti snow snowflakes smoke fog fire sparks wind breeze weather"
    " bubbles winter celebrate party explosion fireworks magic dust falling",
    "element:shine": "light rays glow sunburst shining halo beams attention alarm around prize",
    "element:bang": "comic burst explosion boom pow crash hit cartoon starburst surprise",
    "element:countdown": "timer clock seconds left 3 2 1 go launch deadline stopwatch",
    "element:connector": "join link two boxes line arrow between",
    "element:group": "move several together",
    "field:mask": "picture photo video inside a word letters text star circle round shape crop"
    " cut out hole knockout reveal through see",
    "field:depth": "parallax layers near far foreground background landscape scenery 3d",
    "field:filter": "blur defocus out of focus brightness contrast saturation black and white"
    " grayscale sepia tint colour grade look dark dim photo",
    "field:shadow": "cast shadow ground floor sun moving light falls long evening silhouette",
    "field:volume": "round 3d shaded shading shine shiny glossy highlight relief light side bright",
    "field:border": "outline contour edge sticker cut-out line around stroke",
    "field:held_by": "holding holds carry carries hand hands hold object thing give offer grab",
    "field:above": "on top of stand stands stands on place next to beside under left right"
    " position put object made of other objects build compose parts assemble",
    "field:blend": "multiply screen overlay mix blending light leak texture",
    "element:flow": "process flowchart pipeline boxes arrows how it works steps",
    "element:waveform": "audio voice sound podcast speaking",
    "element:ripple": "pulse signal broadcast",
    "element:chart": "graph columns year plot data line bars trend growth statistics pie"
    " donut slices share percent scatter points stacked sales revenue prices hours values bar"
    " picked highlighted csv file figures",
    "element:relief": "landscape scenery land terrain nature horizon waves",
    "relief:sea": "ocean water waves beach coast seaside boat ship",
    "relief:storm": "stormy rough sea ocean big waves",
    "relief:lake": "calm water pond river still",
    "relief:dunes": "desert sand sahara",
    "relief:hills": "meadow countryside fields green grass valley",
    "relief:mountains": "mountain range peaks alps snowy rocky",
    "relief:canyon": "mesa rock desert steps stepped cliffs terraces",
    "relief:snow": "snowfield snowy winter arctic ice",
    "relief:clouds": "sky above banks of cloud fog",
    "element:light": "lighting illuminate bright shadow dark night",
    "light:sun": "sunny sunrise morning day sky rays rises",
    "light:sunset": "sun setting sets over the sea horizon dusk evening dawn golden sky",
    "light:moon": "night crescent moonlight full sky",
    "light:lamp": "lamp streetlight ceiling bulb spotlight cone room",
    "light:underwater": "under water sea rays from the surface ocean depths diving aquarium",
    "light:beam": "lighthouse torch flashlight searchlight headlights projector",
    "light:fire": "campfire bonfire candle fireplace flame flicker",
    "light:window": "sunlight through a window blinds on the wall floor",
    "light:glow": "halo shining soft aura",
    "animal:dog": "puppy pet walk the dog bark",
    "animal:cat": "kitten pet kitty",
    "animal:horse": "pony ride gallop farm",
    "animal:donkey": "mule burro farm",
    "animal:zebra": "safari africa stripes",
    "animal:cow": "cattle milk farm bull",
    "animal:pig": "hog piglet farm",
    "animal:sheep": "lamb wool flock farm",
    "animal:goat": "billy farm mountain",
    "animal:deer": "stag reindeer moose forest antlers",
    "animal:camel": "dromedary desert caravan",
    "animal:giraffe": "safari africa tall",
    "animal:elephant": "safari africa trunk",
    "animal:lion": "safari africa king roar",
    "animal:tiger": "jungle big cat",
    "animal:bear": "grizzly polar forest",
    "animal:wolf": "howl pack forest",
    "animal:fox": "forest sly",
    "animal:rabbit": "bunny hare hop easter",
    "animal:mouse": "rat mice cheese",
    "animal:turtle": "tortoise slow race",
    "animal:bird": "sparrow fly flying sing",
    "animal:eagle": "hawk falcon fly soar",
    "animal:duck": "goose pond swim",
    "animal:chicken": "hen rooster cock farm egg",
    "animal:penguin": "ice antarctica",
    "animal:fish": "goldfish aquarium swim swimming sea",
    "animal:shark": "ocean swim swimming danger",
    "animal:dolphin": "ocean swim swimming jump",
    "animal:whale": "ocean swim swimming big",
    "animal:butterfly": "insect fly flower garden",
    "animal:bee": "insect honey buzz wasp fly pollen",
    "weather:sun": "sunny clear hot summer",
    "weather:moon": "clear night",
    "weather:partly-cloudy": "sun and clouds sunny spells",
    "weather:cloudy": "overcast grey clouds",
    "weather:rain": "rainy raining shower wet umbrella",
    "weather:storm": "thunder lightning thunderstorm",
    "weather:snow": "snowy snowing cold winter",
    "weather:fog": "foggy mist",
    "weather:wind": "windy breeze gale",
    "solid:box": "cube 3d package parcel carton block volume",
    "solid:sphere": "ball 3d globe planet volume",
    "solid:cylinder": "can tube 3d barrel volume",
    "solid:cone": "3d funnel volume",
    "solid:prism": "3d triangular hexagonal toblerone tent volume",
    "solid:pyramid": "3d egypt tetrahedron volume",
    "vehicle:car": "automobile sedan drive driving road trip traffic",
    "vehicle:hatchback": "small car compact city",
    "vehicle:suv": "jeep off-road family car 4x4",
    "vehicle:sports-car": "race racing fast car",
    "vehicle:taxi": "cab ride",
    "vehicle:police-car": "cop patrol emergency siren",
    "vehicle:van": "delivery parcel courier camper",
    "vehicle:ambulance": "hospital emergency siren",
    "vehicle:bus": "coach school public transport passengers",
    "vehicle:truck": "lorry freight haul moving trailer logistics",
    "vehicle:fire-truck": "fire engine firefighters emergency siren",
    "vehicle:tractor": "farm field plough",
    "vehicle:motorbike": "motorcycle biker rider riding",
    "vehicle:scooter": "moped vespa delivery",
    "vehicle:bicycle": "bike cycling cyclist pedal ride rider riding",
    "vehicle:skateboard": "skate skater skating board",
    "vehicle:roller-skate": "skates skating rollerblade",
    "vehicle:train": "railway rail metro tram subway high speed commute",
    "vehicle:plane": "airplane aeroplane flight airline airport travel fly flying jet",
    "vehicle:propeller-plane": "small aircraft airplane biplane fly flying",
    "vehicle:helicopter": "chopper rescue fly flying",
    "vehicle:hot-air-balloon": "fly flying sky ride float",
    "vehicle:rocket": "space launch spaceship moon",
    "vehicle:paper-plane": "origami fold airplane fly flying school send",
    "vehicle:boat": "motorboat speedboat fishing lake",
    "vehicle:sailboat": "yacht sail sailing sea wind",
    "vehicle:ship": "cruise liner ocean voyage",
    "vehicle:cargo-ship": "freighter containers port shipping logistics",
    "vehicle:submarine": "underwater dive deep sea periscope",
    "figure:man": "guy father dad adult brother husband uncle neighbour character",
    "figure:woman": "lady mother mum mom adult sister wife aunt neighbour character",
    "figure:boy": "child kid son little pupil schoolboy",
    "figure:girl": "child kid daughter little pupil schoolgirl",
    "figure:baby": "newborn infant toddler",
    "figure:grandpa": "old elderly grandfather man senior cane",
    "figure:grandma": "old elderly grandmother woman senior lady cane",
    "figure:executive": "businessman business boss manager politician office suit tie lawyer",
    "figure:doctor": "nurse scientist physician coat hospital",
    "figure:chef": "cook baker kitchen waiter",
    "figure:builder": "construction worker engineer hard hat workman",
    "figure:farmer": "peasant gardener countryside overalls",
    "figure:police": "policeman policewoman officer cop guard",
    "figure:soldier": "army military general officer",
    "figure:king": "prince royal crown emperor",
    "figure:queen": "princess royal crown empress",
    "figure:wizard": "magician sorcerer merlin magic",
    "figure:witch": "sorceress halloween broom magic",
    "figure:pirate": "captain sailor buccaneer",
    "figure:hero": "superhero superheroine cape",
    "figure:astronaut": "spaceman cosmonaut space suit",
    "figure:clown": "circus jester",
    "figure:robot": "android machine droid cyborg",
    "figure:monster": "ogre troll creature beast cyclops",
    "figure:zombie": "undead mummy frankenstein",
    "figure:alien": "martian extraterrestrial ufo",
    "figure:cat": "kitten feline animal",
    "figure:bear": "teddy animal",
    "gait:old": "elderly aged senior grandfather grandmother bent man woman person walking walks",
    "gait:tired": "exhausted weary sad slow walking walks",
    "gait:limping": "limp hurt injured lame walking walks",
    "gait:robot": "machine stiff jerky mechanical walking walks",
    "gait:soldier": "march marching military parade walking walks",
    "gait:monster": "ogre giant creature frankenstein walking walks",
    "gait:zombie": "undead mummy walking walks",
    "gait:heavy": "fat big stomping elephant walking walks",
    "gait:hurried": "hurry rush late child quick fast walking walks",
    "texture:water": "ripples pool wet",
    "texture:sand": "grains beach glints",
    "texture:snow": "ice frost sparkle",
    "texture:grass": "lawn blades",
    "texture:wood": "wooden planks table floor grain",
    "texture:stone": "rock concrete marble wall",
    "texture:metal": "steel brushed aluminium metallic",
    "texture:paper": "card sheet",
    "texture:fabric": "cloth textile linen woven",
    "element:periods": "strip band 24 hour hours of the day schedule time ranges slots zones shifts"
    " tariff phases seasons coloured segments stretches periods",
    "element:clock": "wall watch time hands turn hours pass o'clock analogue late morning",
    "diagram:clock": "teach tell the time worksheet",
    "diagram:balloons": "comic strip dialogue speech thought bubbles",
    "diagram:tree": "organisation chart org company boss family of parts taxonomy",
    "diagram:familytree": "genealogy parents children grandparents marriage",
    "diagram:gantt": "schedule project plan calendar tasks weeks",
    "diagram:board": "kanban todo doing done",
    "diagram:venn": "overlap common sets circles",
    "diagram:journey": "customer experience emotions stages",
    "diagram:sankey": "money energy flows budget where it goes",
    "diagram:meter": "gauge thermometer dial speedometer level progress",
    "diagram:funnel": "sales conversion leads stages",
    "diagram:pyramid": "hierarchy maslow food levels",
    "diagram:matrix": "table grid comparison timetable class schedule",
    "diagram:gitgraph": "git branches commits merge",
    "diagram:entities": "database tables schema uml classes",
    "diagram:neuralnet": "deep learning ai layers neurons",
    "diagram:floorplan": "floor plan apartment",
    "diagram:waves": "sine wave signal frequency fourier",
    "diagram:vertices": "shortest dijkstra markov graph",
    "diagram:numberline": "maths numbers range inequality",
    "diagram:chat": "whatsapp messages phone conversation",
    "diagram:network": "router firewall lan",
    "element:person": "people speaker human character mascot robot animal cartoon"
    " talking conversation office phone call",
    "element:svg": "own drawing character animal scenery cartoon illustration vector",
    "element:run": "agent work progress branches",
    "element:row": "side by side columns",
    "element:split": "two halves side by side versus",
    "element:grid": "cards columns",
    "element:kpi": "big number statistic revenue metric growing count up show percent",
    "element:growth": "older chart year month growing trend line up",
    "element:timeline": "history roadmap dates milestones years",
    "element:quote": "testimonial review customer says",
    "element:team": "people members photos speakers",
    "element:logo-wall": "customers sponsors partners brands trusted by",
    "element:feature-grid": "benefits icons what it does",
    "element:before-after": "compare versus old new slider wipe difference",
    "element:cta": "call to action subscribe button ending link",
    "element:diagram": "architecture system schema sequence graph how it works draws itself",
    "element:solid": "3d three dimensions geometric body geometry volume cube turning",
    "element:room": "3d space interior indoors floor walls kitchen office bedroom perspective",
    "element:weather": "forecast meteorology climate",
    "element:map": "weather forecast world country countries continent europe geography place city"
    " location"
    " where travel trip route flight journey offices customers sunset night dark daylight sun"
    " dusk gets darkness falls",
    "element:diagram-piece": "one node box arrow part of a diagram colour move highlight step",
    "action:fade-in": "appear show softly one word or line at a time",
    "action:fade-out": "disappear hide leave",
    "action:slide-in": "appear enter from side bottom",
    "action:pop-in": "appear bounce",
    "action:typewriter": "type text letter by letter writing",
    "action:draw": "trace line handwriting sketch",
    "action:pulse": "attention beat",
    "action:spotlight": "focus attention dim everything else",
    "action:set": "change text state value update",
    "action:tick": "check done complete task",
    "action:stream": "ai answer text appears generate",
    "action:count": "number growing roll increase",
    "action:grow": "progress bar fill increase",
    "action:move": "mouse pointer goes to",
    "action:click": "press button mouse subscribe",
    "action:type": "write keyboard input fill form",
    "action:scroll": "page down long list",
    "action:zoom-to": "camera close up focus detail magnify",
    "action:pan": "camera travel move across",
    "action:follow": "camera track",
    "action:shake": "impact earthquake",
    "action:turn": "camera rotate tilt roll angle lean",
    "action:animate": "move resize change colour rotate tween position fall walk",
    "action:walk": "run go come enter leave steps stroll character person moves across",
    "action:jump": "leap hop character person bounce",
    "action:look": "eyes gaze watch turn head at character person",
    "action:talk": "speak say mouth lips conversation dialogue character person",
    "action:gesture": "nod wave clap shrug dance laugh cheer celebrate think character person",
    "action:along": "move on a path orbit curve trajectory follow route jump hop fly travel",
    "action:marquee": "ticker scrolling logos text news loop",
    "action:become": "diagram turns into another changes transform before after",
    "action:morph": "transform turn into become shape change",
    "action:scramble-in": "decode hacker matrix random letters",
    "action:explode-out": "destroy break",
    "action:dust-out": "disintegrate sand",
    "action:glitch": "digital error distortion",
    "action:boil": "hand drawn cartoon wobble alive",
    "action:flip": "card turn over replace word",
    "transition:cut": "instant no effect",
    "transition:fade": "crossfade dissolve soft",
    "transition:fade-through": "calm text heavy scenes",
    "transition:wave": "water sea liquid",
    "transition:zoom-blur": "fast energetic whip",
    "background:waves": "sea water ocean moving",
    "background:particles": "network dots floating tech",
    "background:grid": "technical blueprint lines",
    "background:aurora": "northern lights soft colour",
    "background:bokeh": "lights blur",
    "background:video": "footage clip behind",
    "background:image": "photo behind",
}
# What people call an icon beyond its own name.
ICON_USES: dict[str, str] = {
    "house": "home building", "zap": "lightning bolt energy", "bot": "robot",
    "server": "computer backend", "database": "storage", "trash-2": "delete bin",
    "refresh-cw": "reload sync", "settings": "gear options", "alert": "warning danger",
    "globe": "world internet earth", "map-pin": "place location", "mic": "microphone",
    "shield": "security safe", "shopping-cart": "buy shop", "tag": "price label",
    "message-circle": "speech bubble", "book-open": "read lesson", "x": "wrong no",
    "check": "right yes", "heart": "love like", "star": "favourite rating",
    "credit-card": "pay money", "key": "password", "lock": "private secure",
}  # fmt: skip
KINDS = ("template", "block", "element", "action", "transition", "background", "theme", "motion",
         "icon")  # fmt: skip
# Words that say nothing of which part is meant.
STOP_WORDS = """
a an and any are as ask at be by can do each effect for from get gets has have having how i in into
is it its let
like make me my need of on one or our out over per please scene screen show some something that the
their them then this to up us use using video want wants we when which with you your
"""
STOP = frozenset(STOP_WORDS.split())
SAME = {
    "colour": "color", "colours": "color", "grey": "gray", "photo": "picture",
    "image": "picture", "pic": "picture", "figure": "number", "stat": "statistic",
    "graph": "chart", "plot": "chart", "website": "web", "site": "web", "mouse": "cursor",
    "pointer": "cursor", "smartphone": "phone", "mobile": "phone", "appear": "enter",
    "disappear": "exit", "leave": "exit", "ocean": "sea", "vs": "versus", "animated": "animate",
}  # fmt: skip


def _stem(word: str) -> str:
    for end in ("ing", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) >= 3 and not word.endswith("ss"):
            word = word[: -len(end)]
            break
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "aeiousl":
        word = word[:-1]  # running, run
    return word.removesuffix("e") if len(word) > 3 else word


def words(text: str) -> list[str]:
    """The words of `text` that can tell parts apart, each in its plain form."""
    raw = re.findall(r"[^\W_]+", text.lower())
    telling = [w for w in raw if w not in STOP] or [w for w in raw if w == "video"]
    return [_stem(SAME.get(w, SAME.get(w.removesuffix("s"), w))) for w in telling]


@dataclass(frozen=True)
class Found:
    kind: str
    name: str
    doc: str
    example: str
    score: float

    def text(self) -> str:
        return f"{self.kind} {self.name}: {self.doc}\n    {self.example}"


def _flow(value: Any) -> str:
    dumped = yaml.safe_dump(
        value, default_flow_style=True, width=math.inf, sort_keys=False, allow_unicode=True
    )
    return dumped.removesuffix("\n").removesuffix("\n...")


def _short(doc: str) -> str:
    """The docs line up to a sentence's end within `DOC_CHARS`, else cut at a word."""
    if len(doc) <= DOC_CHARS:
        return doc
    ends = [m.end() for m in re.finditer(r"[.;](?= )", doc[: DOC_CHARS + 1])]
    return doc[: ends[-1]].rstrip(";") if ends else doc[:DOC_CHARS].rsplit(" ", 1)[0] + " ..."


def _pasted(kind: str, name: str, example: Any) -> str:
    """How `name` is written on a board; the command that prints it when it is long."""
    if kind in ("template", "block"):
        text = f"- {_flow({name: example})}"
        verb = "example " if kind == "template" else "describe block:"
        return text if len(text) <= EXAMPLE_CHARS else f"run `reelspec {verb}{name}`"
    if kind in ("element", "action", "field", "icon", "diagram", *BASES, *DRAWN):
        text = f"- {_flow(example)}"
        return text if len(text) <= EXAMPLE_CHARS else f"run `reelspec describe {kind}:{name}`"
    return {
        "transition": f"transition: {name}",
        "background": f"bg: {{type: {name}}}",
        "theme": f"theme: {{name: {name}}}",
        "motion": f"theme: {{motion: {{profile: {name}}}}}",
    }[kind]


def _parts(root: Path) -> Iterable[tuple[str, str, str, tuple[str, ...], Any]]:
    """Every part as (kind, name, doc, tags, example), the project's and plugins' own too."""
    coded: Mapping[str, Mapping[str, Any]] = {
        "template": TEMPLATES,
        "element": ELEMENTS,
        "action": ACTIONS,
    }
    listed = catalog.catalogue(root)
    for kind in KINDS:
        if kind == "icon":
            for name in icon_names():
                yield kind, name, "Line icon.", (), {"type": "icon", "name": name}
        elif kind == "block":
            for name, block in kits.shipped().items():
                yield kind, name, f"Ready-made: {block['use']}", (), kits.example(block)
        elif kind in coded:
            for name, part in coded[kind].items():
                if f"{kind}:{name}" in MADE:
                    continue
                yield kind, name, part.doc, (), part.example
        else:
            for entry in listed[kind].entries:
                yield kind, entry.name, entry.doc, entry.tags, None
    for name, (doc, example) in FIELDS.items():
        yield "field", name, doc, (), example
    for name in BASES["relief"]:
        yield "relief", name, "A `relief`, whose settings change it.", (), relief_example(name)
    for name in BASES["light"]:
        yield "light", name, "A `light`, whose settings change it.", (), light_example(name)
    for name in BASES["figure"]:
        yield (
            "figure",
            name,
            "A drawn `person`; settings change any of it.",
            (),
            figure_example(name),
        )
    for base, kinds in DRAWN.items():
        for name in kinds:
            doc = f"A drawn `{base}`; its colours and settings change."
            yield base, name, doc, (), {**ELEMENTS[base].example, "kind": name}
    for name in BASES["gait"]:
        yield "gait", name, "A way of walking of a `person`.", (), gait_example(name)
    for name in BASES["texture"]:
        yield "texture", name, "What a `shape` or a `relief` is made of.", (), texture_example(name)
    for name, (doc, example) in drawspec_kinds.kinds().items():
        yield "diagram", name, doc, (), example
    yield from _owned(root)


class _Own(tuple[str, ...]):
    """The tags of a style's own part, which are what it is for, as `USES` of a built-in one."""

    style = ""


def _owned(root: Path) -> Iterable[tuple[str, str, str, tuple[str, ...], Any]]:
    """The kinds and blocks of its own that each style of the project, or of home, has."""
    examples = {
        "figure": figure_example,
        "gait": gait_example,
        "texture": texture_example,
        "relief": relief_example,
        "light": light_example,
    }
    seen: set[str] = set()
    for style in kits.found(root):
        try:
            kit = kits.load(style, root)
        except kits.KitError:
            continue  # `check` and `kit show` say it
        own = [
            (base, name, said, examples[base](name))
            for base, named in kit.data.get("variants", {}).items()
            for name, said in named.items()
        ]
        own += [("block", name, said, kits.example(said)) for name, said in kit.blocks.items()]
        for base, name, said, example in own:
            plain = json.dumps([base, name, said], ensure_ascii=False, sort_keys=True)
            if plain in seen:  # a style has the parts of the one it extends
                continue
            seen.add(plain)
            doc = f"`kit: {style}`"
            if base == "block":
                doc += f", `type: {name}` on a canvas"
                doc += f", blanks {', '.join(said['params'])}" if said.get("params") else ""
            tags = _Own((said.get("use", ""),))
            tags.style = style
            doc = f"{doc}: {said['use']}" if said.get("use") else doc
            yield base, name, doc, tags, json.loads(json.dumps(example))


def _uses(kind: str, name: str) -> str:
    if kind == "icon":
        return f"{ICON_USES.get(name, '')} {icon_names()[name]}"
    return USES.get(f"{kind}:{name}", "")


def find(need: str, root: Path | None = None, top: int = TOP) -> list[Found]:
    """The parts that fit `need`, best first; none when nothing covers enough of its words."""
    wanted = list(dict.fromkeys(words(need)))
    wanted = [w for w in wanted if not w.isdigit()] or wanted  # "24 prices" is about prices
    rows = []
    for kind, name, doc, tags, example in _parts(root or Path.cwd()):
        fields = {
            "name": words(name.replace("-", " ")),
            "uses": words(" ".join(tags) if isinstance(tags, _Own) else _uses(kind, name)),
            "tags": words(" ".join((*tags, kind))),
            "doc": words(doc),
        }
        rows.append((kind, name, doc, example, fields, getattr(tags, "style", "")))
    # (that there are 2,200 icons, or 59 kinds of diagram, does not make a word common)
    parts = [row for row in rows if row[0] not in ("icon", "diagram")]
    holds = {w: sum(any(w in f for f in row[4].values()) for row in parts) for w in wanted}
    unknown = UNKNOWN if sum(map(bool, holds.values())) > 1 else 1
    # a word that no part has still counts, but less, as most of a whole sentence is such words
    rare = {w: math.log(1 + len(parts) / (1 + n)) * (1 if n else unknown) for w, n in holds.items()}
    whole = sum(rare.values()) * WEIGHTS["uses"]
    found = []
    for kind, name, doc, example, fields, own in rows:
        score = 0.0
        for w in wanted:
            best = max((WEIGHTS[f] for f, has in fields.items() if w in has), default=0.0)
            score += best * rare[w]
        if score:
            # of two parts that match alike, the one with less else to it fits better
            score /= 1 + 0.004 * sum(map(len, fields.values()))
            if kind == "icon":  # `lock` before `file-lock`
                score *= ICON / (1 + 0.05 * len(fields["name"]))
            if own:
                score *= OWN
            if kind == "diagram":  # what moves by itself goes first
                score *= STILL
            shown = _pasted(kind, name, example)
            if own and shown.startswith("run "):
                shown = f"run `reelspec kit show {own}`"
            found.append(Found(kind, name, _short(doc), shown, score))
    found.sort(key=lambda f: -f.score)
    if not found or found[0].score < LEAST * whole:
        return []
    icons = [f for f in found if f.kind == "icon"][ICONS_AT_MOST:]
    return [f for f in found if f not in icons and f.score >= CLOSE * found[0].score][:top]


def unknown_words(need: str, root: Path | None = None) -> list[str]:
    """The words of `need` that no part, icons aside, has to do with (`music`, `wind`)."""
    known = {
        w
        for kind, name, doc, tags, _ in _parts(root or Path.cwd())
        if kind != "icon" or name in ICON_USES
        for w in words(" ".join((name.replace("-", " "), kind, doc, *tags)))
        + words(_uses(kind, name))
    }
    return [w for w in re.findall(r"[^\W_]+", need) if (own := words(w)) and own[0] not in known]


def _more(part: Found) -> str:
    """The best part with what a board needs to use it: `describe` in three lines."""
    from reelspec.cli import COMMON_FIELDS, describe_any

    whole = {
        "relief": "element:relief",
        "light": "element:light",
        "gait": "action:walk",
        "figure": "element:person",
        "texture": "element:shape",
        "diagram": "element:diagram",
    }  # a preset's element
    info = describe_any(whole.get(part.kind, f"{part.kind}:{part.name}")) or {}
    if part.kind in whole:
        info = info | {"doc": part.doc}
    kind = whole.get(part.kind, "element" if part.kind == "icon" else part.kind).partition(":")[0]
    known = COMMON_FIELDS.get(kind, frozenset())
    fields, seen = [], set()
    for f in sorted(info.get("fields", []), key=lambda f: ("." in f["name"], not f["required"])):
        name = f["name"].partition(".")[0].partition("[")[0]
        inner = f["name"] != name
        if (
            f["name"] in known
            or f["name"] in seen
            or f["name"].endswith("[]")
            or (inner and not f["required"])
        ):
            continue
        seen.add(f["name"])
        name, kind = f["name"], f["type"]
        if len(kind) > TYPE_CHARS:
            kind = kind[:TYPE_CHARS].rsplit("|", 1)[0].rstrip() + "|..."
        parent = name.rpartition(".")[0].removesuffix("[]")
        must = (f" (required in `{parent}`)" if inner else " (required)") if f["required"] else ""
        fields.append(f"{name}: {kind}{must}")
    lines = [f"{part.kind} {part.name}: {info.get('doc', part.doc)}", f"    {part.example}"]
    if part.kind in ("action", "gait"):  # what it moves, when that is one element's own action
        own = {f["name"] for f in info.get("fields", [])}  # `text` that `type` types is its field
        told = re.findall(r"`([a-z-]+)`", lines[0])
        on = next((n for n in told if n in ELEMENTS and n not in own), "")
        if on:
            who = next((k for k, v in BASES["figure"].items() if v.get("gait") == part.name), "man")
            example = figure_example(who) if on == "person" else ELEMENTS[on].example
            lines.append(f"    on: {_pasted('element', on, example)}")
    if part.kind == "figure":  # what changes who it is, not what any person does
        lines.append(f"    any of it: figure: {{kind: {part.name}, {figures.SETTINGS_TEXT}}}")
    elif part.kind == "diagram":
        told = [f"{name}: {takes}" for name, takes in drawspec_kinds.fields(part.name)]
        lines.append(f"    fields of `spec`: {'; '.join(told)}")
    elif fields:
        lines.append(f"    fields: {'; '.join(fields)}")
    if guide := next(
        (g.guide for g in GROUPS.values() if _key(part) in g.parts()),
        {
            "gait": "characters",
            "figure": "characters",
            "diagram": "diagrams",
            **dict.fromkeys(DRAWN, "drawings"),
        }.get(part.kind, "places")
        if part.kind in (*BASES, *DRAWN, "diagram")
        else "",
    ):
        lines.append(f"    more: `reelspec guide {guide}`")
    return "\n".join(lines)


def _key(part: Found) -> str:
    return f"{part.kind}:{part.name}"


def group_text(name: str) -> str:
    """A group's parts: what each template and element is, and its actions by name."""
    group, lines = GROUPS[name], [f"# {name}: {GROUPS[name].use}"]
    for kind, registry in (("template", TEMPLATES), ("element", ELEMENTS)):
        lines += [f"{kind} {n}: {_first(registry[n].doc)}" for n in getattr(group, kind).split()]
    if group.action:
        lines.append(f"actions: {', '.join(group.action.split())}")
    return "\n".join([*lines, f"more: `reelspec guide {group.guide}`"])


def _first(doc: str) -> str:
    """The first clause of a docs line; what stands in backticks stays whole."""
    ends = re.finditer(r"`[^`]*`|[.;:](?= |$)|,? \(", doc)
    clause = doc[: next((m.start() for m in ends if m[0][0] != "`"), len(doc))]
    if len(clause) > CLAUSE_CHARS:
        clause = clause[:CLAUSE_CHARS].rsplit(" ", 1)[0]
        if clause.count("`") % 2:
            whole = doc.find("`", len(clause)) + 1
            clause = clause.rpartition("`")[0].rstrip() or doc[:whole]
    return clause


def text(needs: Iterable[str], root: Path | None = None, top: int = TOP) -> str:
    out = []
    for need in needs:
        if need.strip().lower() in GROUPS:
            out.append(group_text(need.strip().lower()))
            continue
        found = find(need, root, top)
        lines = [f"# {need}"] + [_more(f) if i == 0 else f.text() for i, f in enumerate(found)]
        if lost := unknown_words(need, root):
            lines.append(f"no part knows: {', '.join(lost)}")
        if found and all(f.kind == "icon" for f in found):
            lines.append(f"only line icons matched: try other words for a bigger part. {DRAW}")
        if not found:
            lines.append(f"nothing fits these words. {DRAW}")
        out.append("\n".join(lines))
    return (
        "\n\n".join(out)
        + "\n\nanother part's fields: `reelspec describe element:NAME` (or action:, "
        f"template:, bg:TYPE). All of a kind: `reelspec find {'|'.join(GROUPS)}`\n"
    )


def _json(need: str, top: int) -> list[dict[str, Any]]:
    group = GROUPS.get(need.strip().lower())
    if group is None:
        return [vars(f) for f in find(need, top=top)]
    registries: dict[str, Mapping[str, Any]]
    registries = {"template": TEMPLATES, "element": ELEMENTS, "action": ACTIONS}
    parts = [p.split(":") for p in group.parts()]
    return [{"kind": k, "name": n, "doc": _short(registries[k][n].doc)} for k, n in parts]


def _count(value: str) -> int:
    if (number := int(value)) < 1:
        raise argparse.ArgumentTypeError("1 or more")
    return number


def add_parser(sub: Any) -> None:
    p = sub.add_parser("find", help="the parts that fit a need, each ready to paste")
    p.add_argument("need", nargs="+", help='what a scene must do, e.g. "show a number growing"')
    p.add_argument("-n", type=_count, default=TOP, metavar="N", help=f"parts per need ({TOP})")
    p.add_argument("--json", action="store_true", help="machine-readable output")


def run(args: argparse.Namespace) -> int:
    if args.json:
        doc = {need: _json(need, args.n) for need in args.need}
        print(json.dumps(doc, indent=2))
    else:
        print(text(args.need, top=args.n), end="")
    return 0
