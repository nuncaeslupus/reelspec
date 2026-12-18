"""`reelspec brand import` and `reelspec brand template`: a brand kit theme from a file.

`brand import FILE [-o themes/NAME.yaml] [--json]` reads one of:

- CSS: custom properties (`var()` followed), `font-family` rules by selector (`h1`..`h6`
  heading, `body`/`html`/`p` body, `code`/`pre` code, `button`/`input` ui) and `@font-face`
- design-token JSON: W3C DTCG (`$value`, `$type`, inherited group `$type`) or Tokens Studio
  (`value`, `type`), with `{group.token}` aliases
- a Tailwind theme as JSON (`colors`, `fontFamily`, at the top, under `theme` or `extend`)
- a CSV with `name,value` rows (header optional)

Colours map to the roles bg, ink, accent, panel and muted (theme key `dim`) by keyword in the
token's name, then by contrast for what is left; fonts map to `heading`, `body`, `ui`, `code`
by keyword (`@font-face` families fill heading and body last). Each mapping and each role
left unset is an `I-BRAND-MAP` finding (info). The theme written `extends: default`, so an
unset role keeps the default theme's value, and locks `palette` and `fonts`.

`brand template [-o FILE]` writes a commented theme skeleton for the calling agent to fill
from prose guidelines (PDF, DOCX); reelspec itself reads none.
"""

import argparse
import colorsys
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

import tinycss2
import tinycss2.color4
import yaml

from reelspec.model import Finding
from reelspec.templates import BRAND_ALLOWS

Json = dict[str, Any]
Token = tuple[str, str, bool | None]  # name, value, is a font (None: tell by the value)
CODE = "I-BRAND-MAP"
ROLES = {"bg": "bg", "ink": "ink", "accent": "accent", "panel": "panel", "muted": "dim"}
# keyword lists in priority order: a name with `text` and `muted` is muted, not ink
COLOR_WORDS = {
    "dim": ("muted", "subtle", "dim", "faint", "tertiary", "placeholder"),
    "panel": ("panel", "surface", "card", "elevated", "container", "raised"),
    "bg": ("background", "bg", "canvas", "page", "backdrop"),
    "ink": ("foreground", "fg", "text", "ink", "copy", "content"),
    "accent": ("primary", "accent", "brand", "highlight", "cta"),
}
FONT_WORDS = {
    "code": ("mono", "monospace", "code"),
    "heading": ("heading", "headline", "display", "title", "serif"),
    "ui": ("ui", "label", "button", "interface", "control"),
    "body": ("body", "text", "sans", "base", "paragraph", "copy", "default"),
}
FONT_NAME = {"font", "fonts", "family", "families", "typeface", "typography"}
SKIP = {"on", "hover", "active", "focus", "pressed", "disabled", "inverse", "inverted", "border"}
SKIP |= {"shadow", "outline", "ring", "divider", "selected", "visited"}
NOISE = {"color", "colors", "colour", "default", "token", "tokens", "var", "theme", "sys", "ref"}
NOISE |= {"palette", "value", "global", "semantic", "base"}
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "emoji"}
GENERIC |= {"math", "inherit", "initial", "unset", "-apple-system", "blinkmacsystemfont"}
SELECTORS: dict[str, tuple[str, ...]] = {
    "code": ("code", "pre", "kbd", "samp"),
    "heading": ("h1", "h2", "h3", "h4", "h5", "h6"),
    "ui": ("button", "input", "label", "nav"),
    "body": ("body", "html", "p"),
}
TEMPLATE = """\
# A brand kit (`reelspec brand template`). Fill it from the brand guidelines, save it as
# themes/NAME.yaml, then run `reelspec check` on a board with `theme: themes/NAME.yaml`:
# check validates it (text contrast, fonts, minimum sizes).
name: my-brand              # the kit's name, shown in findings
extends: default            # any key left out keeps this theme's value
palette:
  bg: "#0f1222"             # page background, the colour most of a frame shows
  panel: "#171b30"          # cards and panels on bg, close to it
  ink: "#e8eaf6"            # body text; needs 4.5:1 against bg (3:1 at 24 px and up)
  dim: "#9aa3c7"            # muted text: captions, secondary labels
  accent: "#7c9cff"         # the brand colour: buttons, highlights, the cursor
# fonts:                    # google:Family:400,700 (embedded), system:Family, or a font file
#   heading: "google:Poppins:700"
#   body: "google:Inter:400,600"
#   ui: "google:Inter:400,600"
#   code: "google:JetBrains Mono:400"
brand:
  # logo: assets/logo.svg   # drawn by the brand-logo element; add logo to lock with it
  lock: [palette, fonts]    # what a board may not override (E-BRAND-LOCK)
  allow: [bg, transition, pace, layout, motion]   # what style: auto may vary
"""


class ImportError_(Exception):
    """A file that is missing, unreadable, or holds no colours or fonts."""


def _words(name: str) -> list[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return [w for w in re.split(r"[^a-z0-9]+", spaced.lower()) if w]


def _hex(value: Any) -> str | None:
    """`#rrggbb` for a CSS colour (hex, rgb(), hsl(), a name) or a DTCG colour object."""
    if isinstance(value, dict):
        value = value.get("hex")
    if not isinstance(value, str):
        return None
    color = tinycss2.color4.parse_color(value.strip())
    if not isinstance(color, tinycss2.color4.Color) or color.alpha < 1:
        return None
    try:
        rgb = color.to("srgb").coordinates
    except NotImplementedError:  # oklch and the like: not convertible here
        return None
    return "#" + "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in rgb)


def _family(value: Any) -> str | None:
    """The first non-generic family of a font stack (a CSS string or a list)."""
    parts = value if isinstance(value, list) else str(value).split(",")
    for part in parts:
        name = str(part).strip().strip("'\"").strip()
        if name and name.lower() not in GENERIC and not name.lower().startswith(("ui-", "var(")):
            return name
    return None


# --- readers: each gives (name, value, is_font) tokens --------------------------------------


def _decls(content: Any) -> list[tuple[str, str]]:
    rules = tinycss2.parse_blocks_contents(content, skip_whitespace=True, skip_comments=True)
    return [(d.name, tinycss2.serialize(d.value).strip()) for d in rules if d.type == "declaration"]


def _read_css(text: str) -> list[Token]:
    custom: dict[str, str] = {}
    fonts: list[Token] = []
    faces: list[Token] = []
    for rule in tinycss2.parse_stylesheet(text, skip_whitespace=True, skip_comments=True):
        if rule.type == "at-rule" and rule.lower_at_keyword == "font-face" and rule.content:
            faces += [("font-face", v, True) for k, v in _decls(rule.content) if k == "font-family"]
        elif rule.type == "qualified-rule":
            selectors = set(re.split(r"[^a-z0-9]+", tinycss2.serialize(rule.prelude).lower()))
            role = next((r for r, tags in SELECTORS.items() if selectors & set(tags)), None)
            for name, value in _decls(rule.content):
                if name.startswith("--"):
                    custom[name] = value
                elif name == "font-family" and role:
                    fonts.append((f"font-{role}", value, True))

    def deref(value: str, depth: int = 0) -> str:
        m = re.fullmatch(r"var\(\s*(--[\w-]+)\s*(?:,(.*))?\)", value, re.S)
        if not m or depth > 8:
            return value
        return deref(custom.get(m.group(1), m.group(2) or "").strip(), depth + 1)

    props: list[Token] = [(k, deref(v), None) for k, v in custom.items()]
    return [*props, *fonts, *faces]


def _has_tokens(node: Any) -> bool:
    if not isinstance(node, dict):
        return False
    if "$value" in node or ("value" in node and "type" in node):
        return True
    return any(_has_tokens(child) for child in node.values())


def _read_tokens(data: Json) -> list[Token]:
    """DTCG or Tokens Studio: leaves with `$value` (or `value` beside `type`)."""
    flat: dict[str, tuple[Any, str | None]] = {}

    def walk(node: Json, path: list[str], kind: str | None) -> None:
        kind = node.get("$type", kind)
        if "$value" in node or ("value" in node and "type" in node):
            flat[".".join(path)] = (node.get("$value", node.get("value")), node.get("type", kind))
            return
        for key, child in node.items():
            if isinstance(child, dict) and not key.startswith("$"):
                walk(child, [*path, key], kind)

    walk(data, [], None)

    def deref(value: Any, depth: int = 0) -> Any:
        m = re.fullmatch(r"\{([^}]+)\}", value.strip()) if isinstance(value, str) else None
        if not m or m.group(1) not in flat or depth > 8:
            return value
        return deref(flat[m.group(1)][0], depth + 1)

    out: list[Token] = []
    for name, (value, kind) in flat.items():
        value = deref(value)
        if kind == "typography" and isinstance(value, dict):
            out.append((name, _family(deref(value.get("fontFamily", ""))) or "", True))
        elif kind in ("fontFamily", "fontFamilies"):
            out.append((name, _family(value) or "", True))
        elif kind in ("color", None):
            out.append((name, value, None))
    return out


def _read_tailwind(data: Json) -> list[Token]:
    theme = data.get("theme", data)
    extend = theme.get("extend", {})
    out: list[Token] = []

    def colors(node: Any, path: list[str]) -> None:
        if isinstance(node, dict):
            for key, child in node.items():
                colors(child, [*path, key])
        else:
            out.append(("-".join(path), node, False))

    colors({**theme.get("colors", {}), **extend.get("colors", {})}, [])
    for key, stack in {**theme.get("fontFamily", {}), **extend.get("fontFamily", {})}.items():
        if isinstance(stack, list) and stack and isinstance(stack[0], list):
            stack = stack[0]  # [families, {fontFeatureSettings}]
        out.append((f"font-{key}", _family(stack) or "", True))
    return out


def _read_csv(text: str) -> list[Token]:
    rows = [r for r in csv.reader(text.splitlines()) if len(r) >= 2]
    if rows and [c.strip().lower() for c in rows[0][:2]] == ["name", "value"]:
        rows = rows[1:]
    return [(r[0].strip(), r[1].strip(), None) for r in rows]


def _read(path: Path) -> list[Token]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ImportError_(f"{path}: {exc}") from exc
    suffix = path.suffix.lower()
    if suffix == ".css":
        return _read_css(text)
    if suffix == ".csv":
        return _read_csv(text)
    if suffix != ".json":
        raise ImportError_(f"{path}: not .css, .json or .csv")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImportError_(f"{path}: not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ImportError_(f"{path}: not a token or Tailwind object")
    theme = data.get("theme", data)
    try:
        if _has_tokens(data):
            return _read_tokens(data)
        if isinstance(theme, dict) and {"colors", "fontFamily", "extend"} & set(theme):
            return _read_tailwind(data)
    except (AttributeError, TypeError) as exc:  # a group or a stack of an unexpected shape
        raise ImportError_(f"{path}: unexpected token shape: {exc}") from exc
    raise ImportError_(f"{path}: neither design tokens (DTCG, Tokens Studio) nor a Tailwind theme")


# --- mapping ---------------------------------------------------------------------------------


def _luminance(hex_: str) -> float:
    lin = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in (int(hex_[i : i + 2], 16) / 255 for i in (1, 3, 5))
    ]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _saturation(hex_: str) -> float:
    return colorsys.rgb_to_hls(*(int(hex_[i : i + 2], 16) / 255 for i in (1, 3, 5)))[2]


def _by_keyword(
    tokens: list[tuple[str, str]], table: dict[str, tuple[str, ...]]
) -> dict[str, tuple[str, str]]:
    """role -> (name, value): per role, the matching token with the fewest other words (a
    scale step nearest 500 next), then the first in the file."""
    best: dict[str, tuple[tuple[int, int, int], str, str]] = {}
    for order, (name, value) in enumerate(tokens):
        words = _words(name)
        if SKIP & set(words):
            continue
        role = next((r for r, keys in table.items() if set(keys) & set(words)), None)
        if role is None:
            continue
        nums = [int(w) for w in words if w.isdigit()]
        extra = [w for w in words if w not in NOISE | FONT_NAME and not w.isdigit()]
        extra = [w for w in extra if w not in table[role]]
        rank = (len(extra), min((abs(n - 500) for n in nums), default=0), order)
        if role not in best or rank < best[role][0]:
            best[role] = (rank, name, value)
    return {role: (name, value) for role, (_, name, value) in best.items()}


def _by_contrast(picked: dict[str, tuple[str, str]], colors: list[tuple[str, str]]) -> list[str]:
    """Fill unset colour roles from the unused colours; the roles so filled, in order."""
    used = {v for _, v in picked.values()}
    left: dict[str, str] = {}
    for name, value in colors:
        if value not in used:
            left.setdefault(value, name)

    def take(role: str, value: str) -> None:
        picked[role] = (left.pop(value), value)
        filled.append(role)

    filled: list[str] = []
    if "bg" not in picked and left:
        if "ink" in picked:
            take("bg", max(left, key=lambda v: _contrast(v, picked["ink"][1])))
        else:  # the most contrasting pair; bg is the one listed first
            pairs = [(a, b) for a in left for b in left if a != b]
            if pairs:
                take("bg", max(pairs, key=lambda p: _contrast(*p))[0])
    if "bg" not in picked:
        return filled
    bg = picked["bg"][1]
    readable = [v for v in left if _contrast(v, bg) >= 4.5]
    if "ink" not in picked and readable:
        take("ink", max(readable, key=lambda v: _contrast(v, bg)))
    vivid = [v for v in left if _contrast(v, bg) >= 3 and _saturation(v) >= 0.3]
    if "accent" not in picked and vivid:
        take("accent", max(vivid, key=_saturation))
    near = [v for v in left if _contrast(v, bg) < 1.5]
    if "panel" not in picked and near:
        take("panel", min(near, key=lambda v: _contrast(v, bg)))
    quiet = [v for v in left if _contrast(v, bg) >= 3 and _saturation(v) < 0.3]
    if "dim" not in picked and quiet:
        take("dim", min(quiet, key=_saturation))
    return filled


def _split(tokens: list[Token]) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    colors: list[tuple[str, str]] = []
    fonts: list[tuple[str, str]] = []
    for name, value, is_font in tokens:
        if is_font is None:
            is_font = bool(FONT_NAME & set(_words(name)))
        if is_font:
            if family := _family(value):
                fonts.append((name, family))
        elif hex_ := _hex(value):
            colors.append((name, hex_))
    return colors, fonts


def import_file(path: Path) -> tuple[Json, list[Finding]]:
    """The theme for the kit in `path` (without its name) and its `I-BRAND-MAP` findings.
    Raises `ImportError_` for a file that cannot be read or holds no colour or font."""
    colors, fonts = _split(_read(path))
    if not colors and not fonts:
        raise ImportError_(f"{path}: no colours or fonts found")
    palette = _by_keyword(colors, COLOR_WORDS)
    filled = _by_contrast(palette, colors)
    typefaces = _by_keyword(fonts, FONT_WORDS)
    spare = [f for f in fonts if f[1] not in {v for _, v in typefaces.values()}]
    for role in ("heading", "body"):
        if role not in typefaces and spare:
            typefaces[role] = spare.pop(0)

    found: list[Finding] = []
    for role, key in ROLES.items():
        at = f"/palette/{key}"
        label = role if role == key else f"{role} ({key})"
        if key in palette:
            name, value = palette[key]
            how = "by name" if key not in filled else "by contrast"
            if key in filled and key != "bg":
                how += f" ({_contrast(value, palette['bg'][1]):.1f}:1 on bg)"
            found.append(Finding(at, CODE, "info", f"{label} <- {name!r} {value}, {how}"))
        else:
            found.append(Finding(at, CODE, "info", f"{label} left unset; default's applies"))
    for role in ("heading", "body", "ui", "code"):
        at = f"/fonts/{role}"
        if role in typefaces:
            name, family = typefaces[role]
            msg = f"{role} <- {name!r} {family} (prefix google: or system: to embed it)"
            found.append(Finding(at, CODE, "info", msg))
        elif role in ("heading", "body"):
            found.append(Finding(at, CODE, "info", f"{role} font left unset; default's applies"))
    found.sort(key=lambda f: ("unset" in f.message, f.pointer.startswith("/fonts")))

    theme: Json = {"extends": "default"}
    theme["palette"] = {key: palette[key][1] for key in ROLES.values() if key in palette}
    if typefaces:
        order = ("heading", "body", "ui", "code")
        theme["fonts"] = {r: typefaces[r][1] for r in order if r in typefaces}
    theme["brand"] = {"lock": ["palette", "fonts"], "allow": list(BRAND_ALLOWS)}
    return theme, found


# --- CLI -------------------------------------------------------------------------------------


def add_parser(sub: Any) -> None:
    """The `brand` verb: `brand import` and `brand template`."""
    brand = sub.add_parser("brand", help="brand kits: import a theme from tokens, or a template")
    verbs = brand.add_subparsers(dest="brand_verb", required=True)
    imp = verbs.add_parser("import", help="CSS, design-token JSON, Tailwind JSON or CSV -> theme")
    imp.add_argument("file", type=Path, help="tokens.css, tokens.json, tailwind.json, kit.csv")
    imp.add_argument("-o", type=Path, metavar="FILE.yaml", help="default: themes/<file stem>.yaml")
    imp.add_argument("--json", action="store_true", help="the mapping as JSON findings on stdout")
    tpl = verbs.add_parser("template", help="a commented theme skeleton to fill from guidelines")
    tpl.add_argument("-o", type=Path, metavar="FILE.yaml", help="default: stdout")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    """Exit 0 when written; 2 for a file that cannot be read or holds no colours or fonts."""
    from reelspec.cli import print_findings

    if args.brand_verb == "template":
        if args.o is None:
            sys.stdout.write(TEMPLATE)
        else:
            _write(args.o, TEMPLATE)
        return 0
    try:
        theme, found = import_file(args.file)
    except ImportError_ as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    out: Path = args.o or Path("themes") / f"{args.file.stem}.yaml"
    head = f"# Imported by `reelspec brand import` from {args.file.name}; check it with a board.\n"
    _write(out, head + yaml.safe_dump({"name": out.stem, **theme}, sort_keys=False))
    print_findings(found, args.json, info=True)
    if not args.json:
        print(f"wrote {out}", file=sys.stderr)
    return 0
