"""`pictures`: a storyboard as store pictures, one PNG per scene and store size.

Each store (`stores.yaml`) lists the pictures its listing takes; each picture is a preset, a
kind and a count. A scene goes to the pictures its `for` names, by kind or preset; by
default a `promo` scene is every tile and banner, any other scene a screenshot. Where a store
takes one picture, a scene that names its preset wins over one that names its kind.

Every size is laid out and checked for itself: the scenes it takes are resolved under its
preset (`_draw`), checked, and drawn once everything they show is in. Findings about a video
(timing, motion, length) do not apply and are left out. Checked here besides:

- `E-PICTURE-STORE`: a store or `for` name that does not exist.
- `E-PICTURE-COUNT`: more scenes than the store takes, or none for any chosen store;
  `W-PICTURE-COUNT`: fewer than it wants.
- `W-PICTURE-UNUSED`: a scene none of the chosen stores takes.
- `W-TEXT-SMALL`: a text `fit: shrink` made smaller than `SMALL` of its size.
- `E-SIZE-BUDGET`: a picture over the store's file limit even as a JPEG.
- `W-BLURRY`: a screenshot drawn at more than `BLUR` times its own pixels.
- `E-PICTURE-SHAPE`: a whole page's capture framed as one screen, too narrow to read;
  `W-PICTURE-SHAPE`: a wide screenshot, small in a phone's picture.

A file is an opaque PNG, or a JPEG where the PNG would be over the store's file limit
(`I-PICTURE-JPEG`). Files are written only when every picture passed (or with `force`), as
`<out>/<store>/<picture>[-<n>].png`, under `<out>/<locale>/` when several locales are drawn.
Each says it is reelspec's (`MADE`), so a later run removes its own files and no others.
"""

import datetime as dt
import io
import math
import re
from collections import Counter
from collections.abc import Sequence
from contextlib import ExitStack
from dataclasses import dataclass, replace
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError
from PIL.PngImagePlugin import PngInfo

from reelspec import i18n, kits, resolvers
from reelspec.canvas_presets.build import Space
from reelspec.elements import elements_of
from reelspec.fonts import FontMode
from reelspec.model import Finding, parse, validate
from reelspec.presets import Preset, load_presets, preset
from reelspec.render import FATAL, Outcome, Session, UsageError, _blocked, _start, locales
from reelspec.resolve import coerce, resolve
from reelspec.runtime import PageError
from reelspec.sheet import BG, FG, tile_times
from reelspec.timeline import SceneTime
from reelspec.vars import numbers_locale, resolve_vars

Json = dict[str, Any]
KINDS = ("screenshot", "tile", "banner")
BLUR = 1.3
JPEG_QUALITY = (95, 90, 85, 80, 70, 60)
SMALL = 0.6  # a text shrunk below this share of its size no longer reads as laid out
STILL = 1.0  # seconds a scene that ends with its motion is held, to be drawn before the next
# Findings about a video's timing: a picture has none.
VIDEO = frozenset({"W-READING-TIME", "W-STATIC-HOLD", "W-MOTION-FAST", "W-MOTION-CUTS",
                   "W-MEDIA-SIZE", "E-LENGTH", "E-SIZE-BUDGET"})  # fmt: skip
MADE = "reelspec pictures"  # the note in every file written: PNG `Software`, JPEG comment
SHAPES = {
    "tall": (
        "E-PICTURE-SHAPE",
        "a whole page's capture, too narrow to read when drawn whole; capture one screen, or"
        " use `layout: bleed` to show its top",
    ),
    "wide": (
        "W-PICTURE-SHAPE",
        "a wide screenshot is small in a phone's picture; capture the app at a phone's size, or"
        " name another store in a board of its own",
    ),
}
SHEET_H = 220  # px, a picture's height on the contact sheet
SHEET_W = 1600


@dataclass(frozen=True)
class Picture:
    """One entry of a store's listing."""

    store: str
    name: str
    preset: str
    kind: str
    min: int = 0
    max: int | None = None
    limit: int | None = None  # bytes, where the preset's is a video's

    @property
    def budget(self) -> int:
        return self.limit or preset(self.preset).budget_bytes


@dataclass(frozen=True)
class Store:
    name: str
    doc: str
    source: str
    verified: dt.date
    pictures: tuple[Picture, ...]


@cache
def _raw_stores() -> Json:
    text = files("reelspec").joinpath("stores.yaml").read_text(encoding="utf-8")
    data: Json = yaml.safe_load(text)
    return data


def load_groups() -> dict[str, list[str]]:
    """Names that stand for several stores."""
    return {name: raw["group"] for name, raw in _raw_stores().items() if "group" in raw}


@cache
def load_stores() -> dict[str, Store]:
    out = {}
    for name, raw in _raw_stores().items():
        if "group" in raw:
            continue
        pics = tuple(Picture(name, key, **entry) for key, entry in raw["pictures"].items())
        out[name] = Store(name, raw["doc"], raw["source"], raw["verified"], pics)
    return out


def listing() -> str:
    """The stores, one line each: name, what it is, its pictures."""
    out = []
    for s in load_stores().values():
        pics = []
        for p in s.pictures:
            w, h = preset(p.preset).size
            count = "" if p.max == 1 else f", up to {p.max}" if p.max else ""
            pics.append(f"{p.name} {w}x{h} ({p.kind}{count})")
        out.append(f"{s.name:<19} {s.doc}: {', '.join(pics)}\n")
    for name, group in load_groups().items():
        out.append(f"{name:<19} {_raw_stores()[name]['doc']}: {', '.join(group)}\n")
    return "".join(out)


def takes(scene: Json) -> list[str]:
    """The kinds and presets a scene is for."""
    given = scene.get("for")
    if given is None:
        return ["tile", "banner"] if "promo" in scene else ["screenshot"]
    return [given] if isinstance(given, str) else list(given)


def _err(pointer: str, code: str, message: str, scene: int | None = None) -> Finding:
    severity: Any = "error" if code.startswith("E") else "warning"
    return Finding(pointer, code, severity, message, scene=scene)


def plan(
    board: Json, names: Sequence[str], at: str = "/stores"
) -> tuple[list[tuple[Picture, list[int]]], list[Finding]]:
    """Which scenes fill each picture of the stores `names`, and what is wrong with that."""
    found: list[Finding] = []
    stores, groups = load_stores(), load_groups()
    for i, name in enumerate(names):
        if name not in stores and name not in groups:
            msg = f"unknown store {name!r}; stores: {', '.join([*stores, *groups])}"
            found.append(_err(f"{at}/{i}" if at else "", "E-PICTURE-STORE", msg))
    known = {*KINDS, *load_presets()}
    wants = [takes(s) for s in board["scenes"]]
    for i, want in enumerate(wants):
        for name in want:
            if name not in known:
                msg = f"`for: {name}` is neither a kind ({', '.join(KINDS)}) nor a preset"
                found.append(_err(f"/scenes/{i}/for", "E-PICTURE-STORE", msg, i))
    if found:
        return [], found
    out: list[tuple[Picture, list[int]]] = []
    used: set[int] = set()
    for name in dict.fromkeys(s for n in names for s in groups.get(n, [n])):
        for pic in stores[name].pictures:
            chosen = [i for i, w in enumerate(wants) if pic.kind in w or pic.preset in w]
            used |= set(chosen)
            if pic.max == 1:
                chosen = [i for i in chosen if pic.preset in wants[i]] or chosen
            what = f"{name} {pic.name}"
            if pic.max is not None and len(chosen) > pic.max:
                i = chosen[pic.max]
                msg = f"{what} takes {pic.max}, and {len(chosen)} scenes are for it; give the"
                msg += " others another `for`, or make a board per store"
                found.append(_err(f"/scenes/{i}", "E-PICTURE-COUNT", msg, i))
            if len(chosen) < pic.min:
                msg = f"{what} wants at least {pic.min}, and {len(chosen)} scenes are for it"
                found.append(_err("/scenes", "W-PICTURE-COUNT", msg))
            if chosen:
                out.append((pic, chosen))
    for i in range(len(wants)):
        if i not in used:
            msg = f"no chosen store takes this scene (for: {', '.join(wants[i])})"
            found.append(_err(f"/scenes/{i}", "W-PICTURE-UNUSED", msg, i))
    if not out:
        msg = f"nothing to draw: no scene is for {', '.join(names)}"
        found.append(_err("/scenes", "E-PICTURE-COUNT", msg))
    return out, found


def encode_picture(png: bytes, limit: int) -> tuple[bytes, str]:
    """(file, suffix): an opaque PNG, or the best JPEG within `limit` when the PNG is over."""
    with Image.open(io.BytesIO(png)) as opened:
        image = opened.convert("RGB")
    buf, note = io.BytesIO(), PngInfo()
    note.add_text("Software", MADE)
    image.save(buf, "PNG", optimize=True, pnginfo=note)
    if buf.tell() <= limit:
        return buf.getvalue(), ".png"
    for quality in JPEG_QUALITY:
        buf = io.BytesIO()
        image.save(buf, "JPEG", quality=quality, subsampling=0, comment=MADE)
        if buf.tell() <= limit:
            break
    return buf.getvalue(), ".jpg"


def _subset(raw: Json, name: str, scenes: Sequence[int]) -> Json:
    """The board as `name`'s pictures: its scenes, nothing revealed or overlapping."""
    held = {"pace": "hold", "transition": "cut", "loop": False}
    timing = ("dur", "transition", "pace")
    return {
        **raw,
        "preset": name,
        "defaults": {**raw.get("defaults", {}), **held},
        "scenes": [{k: v for k, v in raw["scenes"][i].items() if k not in timing} for i in scenes],
    }


def _back(f: Finding, scenes: Sequence[int], size: str) -> Finding | None:
    """A finding on a subset, pointed at the board's own scene and naming the size; None for
    one about video timing."""
    if f.code in VIDEO:
        return None
    sizes = re.search(r"from ([\d.]+)px to ([\d.]+)px", f.message) if f.code == "I-SHRUNK" else None
    if sizes and float(sizes[2]) < SMALL * float(sizes[1]):
        f = replace(f, severity="warning", code="W-TEXT-SMALL")  # info on a video
    parts = f.pointer.split("/")
    if len(parts) > 2 and parts[1] == "scenes" and parts[2].isdigit():
        i = scenes[int(parts[2])]
        pointer = "/".join(["", "scenes", str(i), *parts[3:]])
        return replace(f, pointer=pointer, scene=i, message=f"{f.message} [{size}]")
    return f


def _screenshots(board: Json) -> list[Finding]:
    """The screenshots drawn blurry, or in a shape that leaves them unreadable."""
    out = []
    for i, scene in enumerate(board["scenes"]):
        for _, el in elements_of(scene):
            have, drawn, field = el.get("_shown", (1, 0, "image"))
            at = f"/scenes/{i}/{scene.get('_from', {}).get('template')}/{field}"
            if "_shape" in el:
                out.append(_err(at, *SHAPES[el["_shape"]], i))
            if drawn > BLUR * have:
                msg = f"the picture is {have:g} px wide and is drawn {drawn:g} px wide, so it"
                msg += " looks blurry; use a larger one (a screenshot at 2x, a logo as SVG)"
                out.append(_err(at, "W-BLURRY", msg, i))
    return out


def _hold(board: Json, scenes: Sequence[SceneTime]) -> bool:
    """Keep each scene up after its motion, and whether any needed it: a canvas has no reading
    time, so without this it is over, and the next scene drawn, when it is photographed."""
    short = [i for i, s in enumerate(scenes) if s.dur <= s.motion]
    for i in short:
        board["scenes"][i]["dur"] = scenes[i].dur + STILL
    return bool(short)


def _draw(
    session: Session, raw: Json, path: Path, target: Preset, scenes: Sequence[int], force: bool,
    variables: Json | None, font_mode: FontMode, locale: str | None, draw: bool,
) -> tuple[list[bytes], list[Finding]]:  # fmt: skip
    """The scenes drawn at `target`'s size (none when checking, or when blocked)."""
    resolved = resolve(_subset(raw, target.name, scenes), path.parent, variables, font_mode, locale)
    out = Outcome(findings=list(resolved.findings))
    shots: list[bytes] = []
    if not any(f.code in FATAL for f in out.findings):
        session.reset(target.size)
        ready = _start(session, resolved, target, out)
        if ready and draw and _hold(resolved.board, out.scenes):
            ready = _start(session, resolved, target, out := Outcome(list(resolved.findings)))
        out.findings += _screenshots(resolved.board)
        out.findings = [f for f in out.findings if f.code not in VIDEO]
        if ready and draw and not _blocked(out.findings, force):
            try:
                for t in tile_times(out.scenes, resolved.board["scenes"]):
                    session.seek(min(t, out.total))
                    shots.append(session.screenshot("png"))
            except PageError as exc:
                out.findings.append(exc.finding)
                shots = []
    size = f"{target.size[0]}x{target.size[1]}"
    back = (_back(f, scenes, size) for f in out.findings)
    return shots, [f for f in back if f is not None]


def _once(found: list[Finding]) -> list[Finding]:
    """Each problem once: one that every size shares (the same place, code and text) keeps
    the first size's."""
    seen: dict[tuple[Any, ...], Finding] = {}
    for f in found:
        seen.setdefault((f.pointer, f.code, f.message.rsplit(" [", 1)[0], f.locale), f)
    return list(seen.values())


def pictures(
    path: Path,
    dest: Path | None = None,
    stores: Sequence[str] | None = None,
    force: bool = False,
    variables: Json | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
    sheet: Path | None = None,
    draw: bool = True,
) -> Outcome:
    """Write the pictures of `path` for `stores` (default: the board's `stores`) under `dest`
    (default: `<board>-pictures/`); with `draw` off, only check them. `outputs` is keyed by
    the path under `dest` and stays empty when an error stopped any picture."""
    raw = parse(path)
    out = Outcome()
    chosen = locales(path, locale)
    if not isinstance(raw, dict) or not isinstance(raw.get("scenes"), list):
        out.findings = validate(raw)
        return out
    names = list(stores) if stores else raw.get("stores")
    if not names:
        known = ", ".join([*load_stores(), *load_groups()])
        raise UsageError(f"no store: pass --store or set `stores:`; {known}")

    def wrong(board: Any) -> list[Finding]:  # what the schema says, a style's blocks expanded
        plain, notes, found = kits.expand(board, path.parent)
        return found or [kits.source(notes, f) for f in validate(plain)]

    invalid = wrong(raw)
    shape = [f for f in invalid if f.pointer.startswith("/stores") or "/for" in f.pointer]
    if shape or not all(isinstance(s, dict) for s in raw["scenes"]):
        out.findings = shape or invalid
        return out
    jobs, out.findings = plan(raw, names, "" if stores else "/stores")
    if any(f.code == "E-PICTURE-STORE" for f in out.findings):
        return out
    drawn_scenes = {i for _, scenes in jobs for i in scenes}  # the rest are only validated
    with resolvers.session(path.parent, font_mode == "offline", resolvers.ttl_of(raw)):
        filled, _, whole = resolve_vars(raw, variables)
    filled = coerce(filled, whole, numbers_locale(raw))
    for f in wrong(filled):
        parts = f.pointer.split("/")
        if parts[1:2] == ["scenes"] and parts[2:] and int(parts[2]) not in drawn_scenes:
            out.findings.append(f)
    made: list[tuple[str, Picture, int, int, bytes, str]] = []
    per_locale: list[list[Finding]] = []
    with ExitStack() as stack:
        session: Session | None = None
        for loc in chosen:
            found: list[Finding] = []
            drawn: dict[tuple[Any, ...], list[bytes]] = {}  # stores share sizes: draw once
            for pic, scenes in jobs:
                target = preset(pic.preset)
                key = (target.size, target.safe_area, Space.of(target, None).phone, tuple(scenes))
                if key not in drawn:
                    session = session or stack.enter_context(Session(target.size))
                    drawn[key], more = _draw(
                        session, raw, path, target, scenes, force, variables, font_mode, loc, draw
                    )
                    found += more
                sub = f"{loc}/" if len(chosen) > 1 else ""
                for n, png in enumerate(drawn[key], 1):
                    data, suffix = encode_picture(png, pic.budget)
                    if suffix == ".jpg":
                        msg = f"{pic.store} {pic.name}: the PNG is over"
                        msg += f" {pic.budget / 1e6:g} MB, so it is a JPEG"
                        i = scenes[n - 1]
                        found.append(
                            Finding(f"/scenes/{i}", "I-PICTURE-JPEG", "info", msg, scene=i)
                        )
                    if len(data) > pic.budget:
                        msg = f"{pic.store} {pic.name}: {len(data) / 1e6:.1f} MB as a JPEG, over"
                        msg += f" the {pic.budget / 1e6:g} MB limit; use a plainer background"
                        i = scenes[n - 1]
                        found.append(_err(f"/scenes/{i}", "E-SIZE-BUDGET", msg, i))
                    made.append((sub, pic, n, scenes[n - 1], data, suffix))
            per_locale.append(_once(found))
    out.findings += i18n.merge(per_locale)
    if not draw or _blocked(out.findings, force):
        return out
    root = dest or path.with_name(f"{path.stem}-pictures")
    _clear(root, chosen, {pic.store for pic, _ in jobs})
    for sub, pic, n, _, data, suffix in made:
        number = "" if pic.max == 1 else f"-{n}"
        file = root / f"{sub}{pic.store}" / f"{pic.name}{number}{suffix}"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        out.outputs[file.relative_to(root).as_posix()] = file
    if sheet is not None and out.outputs:
        sheet.parent.mkdir(parents=True, exist_ok=True)
        contact(list(out.outputs.items())).save(sheet, "PNG", optimize=True)
        out.outputs["sheet"] = sheet
    return out


def _clear(root: Path, chosen: Sequence[str], names: set[str]) -> None:
    """Remove an earlier run's pictures of these stores, so a scene since dropped does not stay
    beside the new ones. Only files this command wrote (`_ours`)."""
    for loc in chosen if len(chosen) > 1 else [""]:
        for name in names:
            for pic in load_stores()[name].pictures:
                own = re.compile(re.escape(pic.name) + (r"" if pic.max == 1 else r"-\d+"))
                for file in (root / loc / name).glob(f"{pic.name}*"):
                    if file.suffix in (".png", ".jpg") and own.fullmatch(file.stem) and _ours(file):
                        file.unlink()


def _ours(file: Path) -> bool:
    try:
        with Image.open(file) as image:
            note = image.info.get("Software") or image.info.get("comment")
    except (OSError, UnidentifiedImageError):
        return False
    return note in (MADE, MADE.encode())


def contact(shown: Sequence[tuple[str, Path]]) -> Image.Image:
    """The pictures at one height in rows, each with its name and size under it."""
    font = ImageFont.load_default(size=14)
    gap, label = 12, 26
    tiles: list[tuple[int, int, Image.Image, str]] = []
    x, y, store = gap, gap, ""
    many = Counter(name.rsplit("/", 1)[0] for name, _ in shown)
    for name, path in shown:
        with Image.open(path) as im:
            text = f"{name}  {im.width}x{im.height}"
            tile = im.convert("RGB")
            tile.thumbnail((SHEET_W - 2 * gap, SHEET_H), Image.Resampling.LANCZOS)
        wide = max(tile.width, math.ceil(font.getlength(text)))
        last, store = store, name.rsplit("/", 1)[0]
        starts = store != last and max(many[store], many[last]) > 1  # a store of several
        if x > gap and (x + wide + gap > SHEET_W or starts):
            x, y = gap, y + SHEET_H + label + gap
        tiles.append((x, y, tile, text))
        x += wide + gap
    out = Image.new("RGB", (SHEET_W, y + SHEET_H + label + gap), BG)
    pen = ImageDraw.Draw(out)
    for x, y, tile, text in tiles:
        out.paste(tile, (x, y))
        pen.text((x, y + SHEET_H + 5), text, fill=FG, font=font)
    return out
