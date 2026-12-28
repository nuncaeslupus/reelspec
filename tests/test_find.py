"""`reelspec find`: a need in plain words gives the parts that do it."""

import functools
import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import catalog, kits
from reelspec.actions import ACTIONS
from reelspec.cli import GUIDES, describe_any, main
from reelspec.drawspec_kinds import kinds
from reelspec.elements import ELEMENTS
from reelspec.find import (
    DRAWN,
    FIELDS,
    ICON_USES,
    KINDS,
    TOP,
    USES,
    Found,
    _more,
    find,
    group_text,
    text,
)
from reelspec.groups import GROUPS, MADE
from reelspec.icons import lucide
from reelspec.icons import names as icon_names
from reelspec.model import validate
from reelspec.templates import TEMPLATES
from reelspec.textures import BASES

# What a person asks for: the parts of which one must be among the answers.
NEEDS = {
    "a dog running": {"animal:dog"},
    "a cube turning": {"solid:box", "element:solid"},
    "inside a room": {"element:room"},
    "it is raining": {"weather:rain"},
    "weather forecast on a map": {"element:map", "element:weather"},
    "a cow eating grass": {"animal:cow"},
    "birds flying": {"animal:bird"},
    "a whale swimming": {"animal:whale"},
    "a car driving down the road": {"vehicle:car"},
    "a plane taking off": {"vehicle:plane"},
    "a kid on a skateboard": {"vehicle:skateboard"},
    "a cruise ship at sea": {"vehicle:ship"},
    "a girl holding an apple": {"field:held_by", "figure:girl"},
    "shadows that move with the sun": {"field:shadow"},
    "a sticker outline round my logo": {"field:border"},
    "a round shiny apple": {"field:volume"},
    "put a lamp on top of the table": {"field:above"},
    "a calm ocean at dawn": {"relief:sea", "relief:lake"},
    "a boat on a stormy sea": {"relief:storm", "relief:sea"},
    "camels crossing the desert dunes": {"relief:dunes"},
    "snowy mountains behind a village": {"relief:mountains"},
    "a wooden table": {"texture:wood"},
    "a lighthouse at night": {"light:beam", "light:moon"},
    "the sun rises": {"light:sun"},
    "a campfire flickering": {"light:fire"},
    "an old man walking": {"gait:old"},
    "a robot that walks": {"gait:robot", "action:walk"},
    "a queen": {"figure:queen"},
    "a businessman with a tie": {"figure:executive"},
    "brushed steel plate": {"texture:metal"},
    "name and role of the person talking": {"block:name-tag"},
    "an opening line that grabs attention": {"block:hook"},
    "show a number growing": {"element:kpi", "element:counter", "action:count"},
    "big statistic with its change": {"element:kpi"},
    "revenue per year as columns": {"element:growth", "element:chart"},
    "pie with the share of each product": {"element:chart"},
    "compare before and after": {"template:compare", "element:before-after"},
    "a customer testimonial": {"element:quote", "template:quote"},
    "who is in the team": {"element:team"},
    "logos of our customers": {"element:logo-wall"},
    "roadmap with dates": {"element:timeline"},
    "explain the architecture of a system": {"element:diagram", "template:diagram"},
    "move one box of a diagram": {"element:diagram-piece", "element:diagram"},
    "a diagram turns into another": {"action:become"},
    "a video inside the letters of a word": {"field:mask"},
    "crop a photo to a circle": {"field:mask"},
    "a process with boxes and arrows": {"element:flow"},
    "type a command in a terminal": {"template:terminal", "element:frame-terminal"},
    "code changes with added and removed lines": {"element:diff"},
    "point at a button in a screenshot": {"element:callout", "element:arrow"},
    "circle the important word": {"element:highlight"},
    "zoom the camera into a detail": {"action:zoom-to"},
    "mouse clicks on a button": {"action:click", "element:cursor"},
    "text appears letter by letter": {"action:typewriter"},
    "chat with an assistant": {"template:chat", "element:agent-message"},
    "conversation in message bubbles": {"element:bubble"},
    "notification that something was saved": {"element:toast"},
    "phone showing my app": {"element:frame-device", "template:device"},
    "website in a browser": {"element:frame-browser"},
    "a list where tasks get ticked": {"element:checklist", "action:tick"},
    "ask people to subscribe": {"block:subscribe"},
    "closing card with the install command": {"template:outro"},
    "opening title": {"template:title"},
    "confetti when we reach the goal": {"element:particles"},
    "snow falling over the scene": {"element:particles"},
    "a clock on the wall showing the time": {"element:clock"},
    "hours pass on a clock": {"element:clock"},
    "comic thought bubble": {"element:balloon"},
    "he shouts in a comic": {"element:balloon"},
    "family tree with grandparents": {"diagram:familytree"},
    "what two sets have in common": {"diagram:venn"},
    "database tables and relations": {"diagram:entities"},
    "a thermometer going up": {"diagram:meter"},
    "ten seconds left clock": {"element:countdown"},
    "near things move faster than far ones": {"field:depth"},
    "parallax background": {"field:depth"},
    "a robot character walks across": {"action:walk", "element:person"},
    "two people having a conversation": {"action:talk", "element:person"},
    "a cartoon person jumps": {"action:jump"},
    "show a route between two cities": {"element:map"},
    "highlight a country on a world map": {"element:map"},
    "make a photo black and white": {"field:filter"},
    "blur the background": {"field:filter"},
    "mix two layers like ink": {"field:blend"},
    "rotate the camera": {"action:turn"},
    "a comic bang": {"element:bang"},
    "rays of light behind the prize": {"element:shine"},
    "sea with moving water": {"background:waves"},
    "calm change between scenes full of text": {"transition:fade-through"},
    "keyboard shortcut": {"element:kbd"},
    "code people can scan": {"element:qr"},
    "scrolling ticker of news": {"action:marquee"},
    "one shape turns into another": {"action:morph"},
    "ball follows a curved path": {"action:along"},
    "sound wave of a voice": {"element:waveform"},
    "percentage bar filling up": {"element:bar", "action:grow"},
    "folder structure of the project": {"element:file-tree"},
    "mathematical formula": {"element:math"},
    "play a clip I recorded": {"element:video", "background:video"},
    "hand drawn cartoon look": {"action:boil"},
    "dim everything but one thing": {"action:spotlight", "element:highlight"},
    "a house": {"icon:house"},
    "robot": {"icon:bot", "figure:robot"},
    "night falls over a map with sunset times": {"element:map"},
    "24 hour strip with coloured periods": {"element:periods"},
    "the opening hours of a day": {"element:periods"},
    "three columns of benefits with icons": {"element:feature-grid", "template:features"},
}


@functools.cache
def _names(need: str) -> list[str]:
    return [f"{f.kind}:{f.name}" for f in find(need)]


def test_a_need_finds_its_part() -> None:
    missed = {n: _names(n) for n, parts in NEEDS.items() if not parts & set(_names(n))}
    first = sum(_names(n)[:1] != [] and _names(n)[0] in parts for n, parts in NEEDS.items())
    print(f"find_missed == {len(missed)}; first answer right in {first} of {len(NEEDS)}")
    assert missed == {}
    assert first >= 0.75 * len(NEEDS)


@pytest.mark.parametrize("need", ["qwerty zxcvb", "", "the of and", "bake sourdough bread"])
def test_a_need_that_nothing_fits_says_so(need: str) -> None:
    assert find(need) == []
    assert "nothing fits" in text([need])


def test_every_use_names_a_real_part() -> None:
    known = {f"template:{n}" for n in TEMPLATES} | {f"element:{n}" for n in ELEMENTS}
    known |= {f"{base}:{n}" for base, kinds in DRAWN.items() for n in kinds}
    known |= {f"action:{n}" for n in ACTIONS} | {f"field:{n}" for n in FIELDS}
    known |= {f"block:{n}" for n in kits.shipped()}
    known |= {f"diagram:{n}" for n in kinds()}
    known |= {f"{base}:{n}" for base, presets in BASES.items() for n in presets}
    parts = catalog.catalogue(Path.cwd())
    known |= {f"{k}:{e.name}" for k in KINDS[4:-1] for e in parts[k].entries}
    assert set(USES) - known == set()


def test_an_answer_is_short_and_its_example_is_yaml(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["find", *NEEDS]) == 0
    out = capsys.readouterr().out
    print(f"find_chars_per_need == {len(out) // len(NEEDS)}")
    assert len(out) / len(NEEDS) < 1600
    for need in list(NEEDS)[::4]:
        found = find(need)
        assert len(found) <= TOP
        for f in found:
            assert f.example.startswith("run `reelspec ") or yaml.safe_load(f.example)


def test_find_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["find", "keyboard shortcut", "-n", "1", "--json"]) == 0
    (found,) = json.loads(capsys.readouterr().out)["keyboard shortcut"]
    assert (found["kind"], found["name"]) == ("element", "kbd")


def test_a_word_no_part_knows_is_named() -> None:
    assert "no part knows: music" in text(["background music"])
    assert "no part knows" not in text(["a process with boxes and arrows"])


def test_an_icon_is_found_by_its_name_and_by_what_people_call_it() -> None:
    assert set(ICON_USES) - {*icon_names(), *lucide()["renamed"]} == set()
    assert _names("a cloud that rains")[0] == "icon:cloud-rain"
    assert sum(n.startswith("icon:") for n in _names("arrow")) <= 3
    (server, *_) = find("server")
    assert (server.kind, server.example) == ("icon", "- {type: icon, name: server}")
    assert _names("phone")[0] != "icon:phone"  # a phone frame says more than its symbol


def test_what_must_be_drawn_points_at_the_guide() -> None:
    assert "reelspec guide drawings" in text(["a sleepy dragon"])
    alone = text(["a castle"])  # an icon is no drawing
    assert "only line icons matched" in alone and "reelspec guide drawings" in alone


def test_the_kinds_for_maths_are_found_in_plain_words() -> None:
    pytest.importorskip("drawspec", minversion="0.10.0")
    said = {"sine wave": "waves", "shortest path in a graph": "vertices", "random walk": "walk"}
    said |= {"normal distribution": "distribution", "gradient descent": "contour"}
    for words, kind in said.items():
        assert f"diagram:{kind}" in _names(words)[:3], words


def test_a_floor_plan_is_found_however_it_is_written() -> None:
    pytest.importorskip("drawspec", minversion="0.9.0")
    for said in ("a floor plan", "a floorplan", "the floor plan of a flat"):
        assert _names(said)[0] == "diagram:floorplan", said
    for other in ("a project plan", "flat colors", "layout", "from above"):  # its words are few
        assert _names(other)[:1] != ["diagram:floorplan"], other


def test_describe_knows_every_field_that_find_suggests() -> None:
    for name in FIELDS:
        told = describe_any(f"field:{name}")
        assert told is not None
        assert told["takes"]["description"]


def test_every_part_is_in_one_group() -> None:
    grouped = [p for g in GROUPS.values() for p in g.parts()]
    known = {f"template:{n}" for n in TEMPLATES} | {f"element:{n}" for n in ELEMENTS}
    known |= {f"action:{n}" for n in ACTIONS}
    assert sorted([*grouped, *MADE]) == sorted(known)
    assert {g.guide for g in GROUPS.values()} <= set(GUIDES)


def test_a_group_s_name_lists_its_parts() -> None:
    for name, group in GROUPS.items():
        told = text([name])
        assert all(re.search(rf"\b{p.partition(':')[2]}\b", told) for p in group.parts())
        assert len(told) < 3000


def test_a_group_line_keeps_its_code_whole() -> None:
    for name in GROUPS:
        for line in group_text(name).splitlines():
            assert line.count("`") % 2 == 0, line


def test_the_word_video_alone_finds_it() -> None:
    assert "video" in [f.name for f in find("video")]


def test_the_best_part_comes_ready_to_use() -> None:
    told = text(["an old man walking"])
    for needed in ("action: walk", "type: person", "gait: old", "guide characters"):
        assert needed in told
    assert "data: list[number]" in text(["sales as a donut"])
    for name in ("type", "stream", "flip", "show-tooltip"):  # `text` is a field of theirs
        assert "    on: " not in _more(Found("action", name, "", "", 1.0))
    (part,) = find("steps", top=1)
    inside = [
        f["name"]
        for f in (describe_any(f"{part.kind}:{part.name}") or {})["fields"]
        if f["required"] and "[]." in f["name"]
    ]
    assert inside and all(f"{name}: " in text(["steps"]) for name in inside)


def test_a_group_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["find", "people", "--json"]) == 0
    parts = json.loads(capsys.readouterr().out)["people"]
    assert [f"{p['kind']}:{p['name']}" for p in parts] == GROUPS["people"].parts()


def test_a_whole_sentence_finds_its_part() -> None:
    needs = ["chart of 24 hourly prices with one bar picked out", "map gets dark from east to west"]
    assert [_names(n)[0] for n in needs] == ["element:chart", "element:map"]


def test_a_field_that_a_part_lacks_is_told_with_those_it_takes() -> None:
    def said(**fields: Any) -> list[str]:
        canvas = {"elements": [{"type": "callout", "text": "a", "target": "b", **fields}]}
        return [f.message for f in validate({"version": 1, "scenes": [{"canvas": canvas}]})]

    assert any("'to'; callout takes" in m and "side" in m for m in said(to="c"))
    assert any("quote" in m for m in said(**{"world again": None}))


def test_a_preset_is_described_with_what_takes_it() -> None:
    for name, takes in (("relief:sea", "relief"), ("gait:old", "walk"), ("texture:wood", "shape")):
        info = describe_any(name)
        assert info and info["settings"] and takes in str(info["of"]), name
    assert describe_any("relief:moon") is None


def test_every_kind_of_diagram_is_told_with_its_fields() -> None:
    assert len(kinds()) >= 50
    for name in kinds():
        told = describe_any(f"diagram:{name}")
        assert told and told["spec"] and told["example"]["spec"]["kind"] == name
    assert "fields of `spec`: " in text(["family tree with grandparents and marriage"])
