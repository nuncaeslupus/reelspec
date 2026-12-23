"""Palettes (spec section 5, "v0.6 contracts", R37): a few source colours derive every theme
role, per tone, and ramps, in OKLCH, with ink, dim and accent checked for contrast.

A palette entry: `primary` (required), optional `secondary`, `neutral` (greys derive from it;
default: `primary`'s hue at low chroma), `accents: []`, `bg` (a brand-coloured ground: a
colour reference; the other roles are then derived to be read on it, see `_on_ground`, and
the ground decides light or dark text instead of `tone`), and `roles: {}` (v0.5 role names,
each a colour reference) that override the derived roles. A colour reference is a role
(`accent`), a source (`primary`), a ramp step (`primary.300`, `secondary.N`, `neutral.N`)
or a CSS colour.
`E-PALETTE`: a source colour that does not parse, or a role that cannot reach its contrast.
"""

from __future__ import annotations

import argparse
import math
import sys
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import tinycss2.color4
import yaml

from reelspec.model import Finding

Json = dict[str, Any]
TONES = ("light", "dark")
ROLES: tuple[str, ...] = ("bg", "panel", "ink", "dim", "accent", "accent2", "userBubble")
ROLES += ("line", "shadow", "k", "s", "n")
SOURCES: tuple[str, ...] = ("primary", "secondary", "neutral")
KEYS = {"doc", "tags", "accents", "roles", "bg", *SOURCES}
STEPS = (50, 100, 200, 300, 400, 500, 600, 700, 800, 900)
STEP_L = dict(zip(STEPS, (0.97, 0.93, 0.87, 0.79, 0.71, 0.62, 0.53, 0.45, 0.37, 0.29), strict=True))
# (bg, panel, ink, dim, line) lightness per tone, before the contrast fixes
TONE_L = {"light": (0.98, 1.0, 0.22, 0.45, 0.88), "dark": (0.16, 0.22, 0.95, 0.75, 0.32)}
TARGET = {"ink": 7.0, "dim": 4.5, "accent": 3.0, "accent2": 3.0, "k": 4.5, "s": 4.5, "n": 4.5}
GREY_C = 0.03  # chroma below this is a grey: `palette from` takes it as the neutral


# --- colour maths: sRGB <-> OKLab <-> OKLCH (Ottosson 2020) ----------------------------------


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _rgb(hex_: str) -> tuple[float, float, float]:
    r, g, b = (int(hex_[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return r, g, b


def to_oklch(hex_: str) -> tuple[float, float, float]:
    """(L 0-1, C, hue in degrees) of `#rrggbb`."""
    r, g, b = (_lin(c) for c in _rgb(hex_))
    lc = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    mc = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    sc = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    lum = 0.2104542553 * lc + 0.7936177850 * mc - 0.0040720468 * sc
    a = 1.9779984951 * lc - 2.4285922050 * mc + 0.4505937099 * sc
    bb = 0.0259040371 * lc + 0.7827717662 * mc - 0.8086757660 * sc
    return lum, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360


def _srgb(lum: float, chroma: float, hue: float) -> tuple[float, float, float]:
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    lc = (lum + 0.3963377774 * a + 0.2158037573 * b) ** 3
    mc = (lum - 0.1055613458 * a - 0.0638541728 * b) ** 3
    sc = (lum - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * lc - 3.3077115913 * mc + 0.2309699292 * sc,
        -1.2684380046 * lc + 2.6097574011 * mc - 0.3413193965 * sc,
        -0.0041960863 * lc - 0.7034186147 * mc + 1.7076147010 * sc,
    )


def from_oklch(lum: float, chroma: float, hue: float) -> str:
    """`#rrggbb`; out-of-gamut colours keep L and hue and lose chroma until they fit."""
    lum = min(max(lum, 0.0), 1.0)
    lo, hi = 0.0, chroma
    rgb = _srgb(lum, chroma, hue)
    if any(c < -1e-4 or c > 1 + 1e-4 for c in rgb):
        for _ in range(24):  # binary search on chroma
            mid = (lo + hi) / 2
            inside = all(-1e-4 <= c <= 1 + 1e-4 for c in _srgb(lum, mid, hue))
            lo, hi = (mid, hi) if inside else (lo, mid)
        rgb = _srgb(lum, lo, hue)
    return "#" + "".join(f"{round(min(max(_gam(max(c, 0.0)), 0), 1) * 255):02x}" for c in rgb)


def contrast(a: str, b: str) -> float:
    """WCAG 2 contrast ratio of two `#rrggbb` colours."""

    def lum(hex_: str) -> float:
        r, g, b_ = (_lin(c) for c in _rgb(hex_))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def parse_css(value: Any) -> str | None:
    """`#rrggbb` for an opaque CSS colour, the text itself for a translucent one, else None."""
    if not isinstance(value, str):
        return None
    color = tinycss2.color4.parse_color(value.strip())
    if not isinstance(color, tinycss2.color4.Color):
        return None
    if color.alpha < 1:
        return value
    try:
        rgb = color.to("srgb").coordinates
    except NotImplementedError:
        return None
    return "#" + "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in rgb)


def _opaque(value: Any) -> str | None:
    hex_ = parse_css(value)
    return hex_ if hex_ and hex_.startswith("#") else None


# --- built-ins -------------------------------------------------------------------------------


@cache
def _builtins() -> dict[str, Json]:
    out: dict[str, Json] = {}
    for item in sorted(resources.files("reelspec").joinpath("palettes").iterdir(), key=str):
        if item.name.endswith(".yaml"):
            out.update(yaml.safe_load(item.read_text(encoding="utf-8")))
    return out


def builtin_names() -> list[str]:
    return sorted(_builtins())


def builtin(name: str) -> Json:
    return dict(_builtins()[name])


# --- derivation ------------------------------------------------------------------------------


def check_palette(entry: Json, pointer: str) -> list[Finding]:
    """`E-PALETTE` for a missing `primary`, an unknown key, or a source colour that does not
    parse."""

    def bad(where: str, msg: str) -> Finding:
        return Finding(f"{pointer}/{where}", "E-PALETTE", "error", msg)

    found = [bad(k, f"unknown palette key {k!r}; keys: {sorted(KEYS)}") for k in entry
             if k not in KEYS]  # fmt: skip
    if "primary" not in entry:
        found.append(bad("primary", "a palette needs `primary`, a CSS colour"))
    for key in SOURCES:
        if key in entry and _opaque(entry[key]) is None:
            found.append(bad(key, f"{entry[key]!r} is not an opaque CSS colour"))
    if (
        "bg" in entry
        and not found
        and not (_ref(entry["bg"], entry, TONES[0]) or "").startswith("#")
    ):
        known = "primary, secondary, neutral, a ramp step (primary.300) or an opaque CSS colour"
        found.append(bad("bg", f"{entry['bg']!r} is not {known}"))
    for i, value in enumerate(entry.get("accents") or []):
        if _opaque(value) is None:
            found.append(bad(f"accents/{i}", f"{value!r} is not an opaque CSS colour"))
    return found


def _sources(entry: Json) -> dict[str, tuple[float, float, float]]:
    primary = to_oklch(_opaque(entry.get("primary")) or "#0b5fff")
    lch = {"primary": primary}
    second = _opaque(entry.get("secondary"))
    lch["secondary"] = to_oklch(second) if second else (primary[0], primary[1], primary[2] + 150)
    grey = _opaque(entry.get("neutral"))
    lch["neutral"] = to_oklch(grey) if grey else (0.5, min(primary[1], 0.02), primary[2])
    return lch


def ramp(lch: tuple[float, float, float]) -> dict[int, str]:
    """Steps 50 (lightest) to 900 (darkest), chroma eased off at both ends."""
    _, chroma, hue = lch
    return {
        s: from_oklch(lum, chroma * (1 - abs(lum - 0.6) * 0.8), hue) for s, lum in STEP_L.items()
    }


def _ramps(entry: Json) -> dict[str, dict[int, str]]:
    return {name: ramp(lch) for name, lch in _sources(entry).items()}


def _fix(lch: tuple[float, float, float], bg: str, target: float) -> str | None:
    """The colour moved in L, away from `bg`, until its contrast on `bg` reaches `target`."""
    lum, chroma, hue = lch
    step = -0.01 if to_oklch(bg)[0] > 0.5 else 0.01
    while 0 <= lum <= 1:
        hex_ = from_oklch(lum, chroma, hue)
        if contrast(hex_, bg) >= target:
            return hex_
        lum += step
    return None


def resolve_color(ref: Any, entry: Json, tone: str) -> str | None:
    """A role, a ramp step (`primary.300`) or a CSS colour, as a colour; None if unknown."""
    if not isinstance(ref, str):
        return None
    name, _, step = ref.partition(".")
    if name in SOURCES and step:  # exact text: "²" or "٣" is no step
        return {str(s): c for s, c in _ramps(entry)[name].items()}.get(step)
    if name in SOURCES:
        return from_oklch(*_sources(entry)[name])
    if ref in ROLES:
        return derive(entry, tone)[0][ref]
    return parse_css(ref)


def derive(entry: Json, tone: str) -> tuple[dict[str, str], list[Finding]]:
    """Every v0.5 role for `tone`, and `E-PALETTE` for a role that cannot reach its contrast.
    `roles` overrides come first, so derived roles are fixed against the final `bg`."""
    given = {k: v for k, v in (entry.get("roles") or {}).items() if k in ROLES}
    over = {k: c for k, v in given.items() if (c := _ref(v, entry, tone)) is not None}
    if "bg" in entry and (ground := _ref(entry["bg"], entry, tone)) and ground.startswith("#"):
        if not over.get("bg", ground).startswith("#"):
            del over["bg"]  # a translucent role cannot be read on; the ground stays
        return {**_on_ground(entry, over.get("bg", ground)), **over}, []
    lch = _sources(entry)
    nl, nc, nh = lch["neutral"]
    tint = min(nc, 0.02)
    bg_l, panel_l, ink_l, dim_l, line_l = TONE_L[tone]
    roles = {"bg": over.get("bg") or from_oklch(bg_l, tint, nh)}
    roles["panel"] = over.get("panel") or from_oklch(panel_l, tint, nh)
    bg = roles["bg"] if roles["bg"].startswith("#") else from_oklch(bg_l, tint, nh)
    found: list[Finding] = []
    wanted = {
        "ink": (ink_l, tint, nh),
        "dim": (dim_l, min(nc, 0.04), nh),
        "accent": lch["primary"],
        "accent2": lch["secondary"],
        "k": (dim_l, 0.12, lch["primary"][2]),
        "s": (dim_l, 0.12, 145.0),
        "n": (dim_l, 0.12, 60.0),
    }
    for role, start in wanted.items():
        if role in over:
            roles[role] = over[role]
            continue
        fixed = _fix(start, bg, TARGET[role])
        if fixed is None:
            found.append(
                Finding("/palette", "E-PALETTE", "error",
                        f"{role} cannot reach contrast {TARGET[role]} on bg {bg} ({tone})")
            )  # fmt: skip
            fixed = from_oklch(*start)
        roles[role] = fixed
    pl, pc, ph = lch["primary"]
    bubble = _fix((min(pl, 0.5), pc, ph), "#ffffff", 4.5)  # white text on it
    roles["userBubble"] = over.get("userBubble") or bubble or "#000000"
    roles["line"] = over.get("line") or from_oklch(line_l, tint, nh)
    if "shadow" in over:
        roles["shadow"] = over["shadow"]
    else:
        r, g, b = _rgb(from_oklch(0.2, tint, nh))
        alpha = ".14" if tone == "light" else ".35"
        roles["shadow"] = f"rgba({round(r * 255)}, {round(g * 255)}, {round(b * 255)}, {alpha})"
    return {k: roles[k] for k in ROLES}, found


def _mix(a: str, b: str, k: float) -> str:
    """`a` and `b` mixed in sRGB, `k` of `a`."""
    pairs = zip(_rgb(a), _rgb(b), strict=True)
    return "#" + "".join(f"{round((x * k + y * (1 - k)) * 255):02x}" for x, y in pairs)


def _on_ground(entry: Json, bg: str) -> dict[str, str]:
    """Every role on the brand-coloured ground `bg`, which stays exactly as given. Text is
    white or black, whichever reaches 4.5 there (one always does: on a mid-tone ground the 7
    of a neutral one is out of reach); `panel` is the ground moved away from the text; an
    accent is the brand's next colour that shows on both, else the text colour."""
    lch = _sources(entry)
    ink = "#ffffff" if contrast("#ffffff", bg) >= TARGET["dim"] else "#000000"
    lum, chroma, hue = to_oklch(bg)
    # a dark ground has room for a lighter panel, as in the dark tone
    panel = from_oklch(lum + (-0.06 if ink == "#ffffff" and lum > 0.35 else 0.06), chroma, hue)

    def shows(colour: str, target: float) -> bool:
        return min(contrast(colour, bg), contrast(colour, panel)) >= target

    # the text colour with as much of the ground mixed in as stays readable
    dim = next((c for k in (0.75, 0.8, 0.85, 0.9, 0.95) if shows(c := _mix(ink, bg, k), 4.5)), ink)
    brand = [entry.get("primary"), entry.get("secondary"), *(entry.get("accents") or [])]
    accents = [a for v in brand if (a := _opaque(v)) and shows(a, TARGET["accent"])]
    other = "#000000" if ink == "#ffffff" else "#ffffff"
    # a second colour the first can be told from (chart series), where the ground allows one
    accents += [ink, *([other] if shows(other, TARGET["accent"]) else []), dim]
    roles = {"bg": bg, "panel": panel, "ink": ink, "dim": dim}
    roles |= {"accent": accents[0], "accent2": accents[1]}
    code_l = 0.92 if ink == "#ffffff" else 0.3
    for role, code_hue in (("k", lch["primary"][2]), ("s", 145.0), ("n", 60.0)):
        tinted = from_oklch(code_l, 0.12, code_hue)
        roles[role] = tinted if shows(tinted, TARGET[role]) else ink
    # white text sits on a bubble, which must also show on the ground
    pl, pc, ph = lch["primary"]
    bubbles = [from_oklch(at, pc, ph) for at in (min(pl, 0.5), 0.4, 0.3, 0.2)]
    readable = [c for c in bubbles if contrast("#ffffff", c) >= 4.5] or ["#000000"]
    roles["userBubble"] = next(
        (c for c in readable if contrast(c, bg) >= 1.5),
        max(readable, key=lambda c: contrast(c, bg)),
    )
    roles["line"] = _mix(ink, bg, 0.25)
    r, g, b = _rgb(from_oklch(0.2, min(chroma, 0.04), hue))
    roles["shadow"] = f"rgba({round(r * 255)}, {round(g * 255)}, {round(b * 255)}, .25)"
    return {k: roles[k] for k in ROLES}


def _ref(value: Any, entry: Json, tone: str) -> str | None:
    """A `roles` override or `bg`: a source, a ramp step or a CSS colour (roles may not name
    roles here)."""
    if isinstance(value, str) and value.partition(".")[0] in SOURCES:
        return resolve_color(value, entry, tone)
    return parse_css(value)


def contrast_failures() -> list[str]:
    """`palette/tone/role` for every built-in palette and tone that misses a contrast floor."""
    out = []
    for name in builtin_names():
        for tone in TONES:
            roles, found = derive(builtin(name), tone)
            out += [f"{name}/{tone}: {f.message}" for f in found]
            out += [f"{name}/{tone}/{role}" for role in ("ink", "dim", "accent")
                    if contrast(roles[role], roles["bg"]) < TARGET[role]]  # fmt: skip
    return out


# --- `reelspec palette from` -----------------------------------------------------------------


def palette_from(
    colours: list[str], doc: str = "", bg: str | None = None
) -> tuple[Json, list[Finding]]:
    """In order: the first is `primary`, then `secondary`, then `accents`; a grey (chroma
    under 0.03) is the `neutral` instead. `bg` is the palette's brand-coloured ground."""
    entry: Json = {"doc": doc or "Made by `reelspec palette from`.", "tags": ["custom"]}
    found: list[Finding] = []
    for i, text in enumerate(colours):
        hex_ = _opaque(text)
        if hex_ is None:
            msg = f"{text!r} is not an opaque CSS colour"
            found.append(Finding(f"/{i}", "E-PALETTE", "error", msg))
            continue
        if to_oklch(hex_)[1] < GREY_C and "primary" in entry and "neutral" not in entry:
            entry["neutral"] = hex_
        elif "primary" not in entry:
            entry["primary"] = hex_
        elif "secondary" not in entry:
            entry["secondary"] = hex_
        else:
            entry.setdefault("accents", []).append(hex_)
    if bg is not None and "primary" in entry and not found:
        entry["bg"] = bg
        found = check_palette(entry, "")
    return entry, found


def _use(path: Path) -> str:
    """How a board names the palette file just written."""
    from reelspec.parts import SUFFIXES, load_project

    folder = path.resolve().parent
    project = load_project(folder)
    root = project.config.parent if project.config else folder
    names = [n for n, p in project.parts.get("palette", {}).items()
             if (root / p.source.removeprefix("project ")).resolve() == path.resolve()]  # fmt: skip
    if names:
        return f"`palette: {names[0]}` in any board of the project"
    if folder.name == "palettes" and path.suffix in SUFFIXES:
        return f"`palette: {path.stem}` in a board in {folder.parent}"
    return f"`palette: {path.name}` in a board in {folder}"


def add_parser(sub: Any) -> None:
    """The `palette` verb: `palette from`."""
    palette = sub.add_parser("palette", help="palettes: derive one from your colours")
    verbs = palette.add_subparsers(dest="palette_verb", required=True)
    frm = verbs.add_parser(
        "from", help="source colours -> palette file; prints the derived roles per tone"
    )
    frm.add_argument("colours", help='comma list, e.g. "#0b5fff,#ff8a00" (primary first)')
    frm.add_argument(
        "--bg", metavar="COLOUR", help="brand-coloured ground: primary, secondary or a colour"
    )
    frm.add_argument("-o", type=Path, metavar="palettes/NAME.yaml", help="default: stdout")
    frm.add_argument("--name", help="palette name (default: the -o file stem, else custom)")


def run(args: argparse.Namespace) -> int:
    """Exit 0 when written; 2 for a colour that does not parse."""
    entry, found = palette_from([c for c in args.colours.split(",") if c.strip()], bg=args.bg)
    if found or "primary" not in entry:
        for f in found or [Finding("/0", "E-PALETTE", "error", "no colour given")]:
            print(f"{f.code} {f.pointer}: {f.message}", file=sys.stderr)
        return 2
    name = args.name or (args.o.stem if args.o else "custom")
    text = yaml.safe_dump({name: entry}, sort_keys=False)
    table = []
    for tone in TONES:
        roles, _ = derive(entry, tone)
        table.append(f"{tone}: " + " ".join(f"{k}={v}" for k, v in roles.items() if k != "shadow"))
    if args.o is None:
        sys.stdout.write(text)
        print("\n".join(table), file=sys.stderr)
        return 0
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(f"# Made by `reelspec palette from`.\n{text}", encoding="utf-8")
    print("\n".join(table))
    print(f"wrote {args.o}", file=sys.stderr)
    print(f"use it: {_use(args.o)}", file=sys.stderr)
    return 0
