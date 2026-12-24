"""Brand kits: a theme with a `brand` block, its locks, and the `brand-logo` element.

```yaml
brand:
  logo: assets/acme.svg                           # board-relative, like every asset
  lock: [palette, fonts, logo]                    # a board may not override these
  allow: [bg, transition, pace, layout, motion]   # what `style: auto` may vary
```

- `E-BRAND-LOCK` (error), at the override: a board's inline theme that `extends` a kit (or
  names it, in a look) and
  sets a locked colour (flat or under `palette`), font or logo, or the kit's `lock`/`allow`
  themselves; with `palette` locked, a `bg` string (defaults, scene or canvas, or one of a
  background's `colors`) that is no theme token, no picture and no colour of the theme.
- `style: auto` under a brand keeps the kit as the theme and picks only what `allow` names
  (`bg`, `transition`, `layout`); see `autostyle`.
- `brand-logo` draws the kit's logo; without one it is `E-ASSET`.
"""

import re
from pathlib import Path
from typing import Any

from reelspec.backgrounds import slots
from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.look import resolve_theme, selector
from reelspec.model import Finding
from reelspec.templates import DRAWSPEC_COLORS, THEME_COLORS, obj
from reelspec.theme import FileOf

Json = dict[str, Any]
CODE = "E-BRAND-LOCK"
COLORS = (*THEME_COLORS, *DRAWSPEC_COLORS)

BRAND_ELEMENTS: list[Element] = [
    Element(
        "brand-logo",
        "The theme's brand logo (`brand.logo`), fitted inside its box.",
        obj([]),
        COMMON,
        (240, 64),
        {"type": "brand-logo"},
    ),
]


def _brand(board: Json) -> Json:
    theme = board.get("theme")
    brand = theme.get("brand") if isinstance(theme, dict) else None
    return brand if isinstance(brand, dict) else {}


def allowed(board: Json, base: Path, file_of: FileOf) -> tuple[str, ...] | None:
    """What `style: auto` may vary: the brand's `allow`, or None without a brand."""
    if board.get("style") != "auto" or "theme" not in board:
        return None
    resolved, _ = resolve_theme(board, base, file_of)
    brand = _brand(resolved)
    return tuple(brand.get("allow", ())) if brand else None


def _overrides(raw: Json, locks: list[str]) -> list[str]:
    """Pointers of the locked fields an inline board theme sets over its kit."""
    out: list[str] = []
    if "palette" in locks:
        out += [f"/theme/{k}" for k in raw if k in COLORS]
        palette = raw.get("palette", {})  # a v0.6 palette name or file replaces them all
        out += (
            [f"/theme/palette/{k}" for k in palette]
            if isinstance(palette, dict)
            else ["/theme/palette"]
        )
    if "fonts" in locks:
        out += [f"/theme/fonts/{k}" for k in raw.get("fonts", {})]
        type_part = raw.get("type", {})  # a v0.6 type set or a role's font replaces them too
        out += [
            f"/theme/type/{k}" for k in type_part if k in ("set", "heading", "body", "ui", "code")
        ]
    for key in raw.get("brand", {}):
        if key != "logo" or "logo" in locks:
            out.append(f"/theme/brand/{key}")
    return out


def _norm(colour: str) -> str:
    c = colour.strip().lower().replace(" ", "")
    return "#" + "".join(ch * 2 for ch in c[1:]) if re.fullmatch(r"#[0-9a-f]{3}", c) else c


def _off_palette(board: Json) -> list[str]:
    """Pointers of `bg` strings that are no theme token, no picture (`data:`) and no colour
    of the theme: a named colour, `transparent`, any CSS function or gradient is off-palette."""
    theme = board["theme"]
    palette = {_norm(theme[k]) for k in COLORS if isinstance(theme.get(k), str)}

    def off(value: Any) -> bool:
        if not isinstance(value, str) or value in (*COLORS, "plain") or value.startswith("data:"):
            return False
        return _norm(value) not in palette

    out: list[str] = []
    for parts, bg in slots(board):
        at = "/" + "/".join(map(str, parts))
        if off(bg):
            out.append(at)
        elif isinstance(bg, dict) and isinstance(bg.get("colors"), list):
            out += [f"{at}/colors/{j}" for j, c in enumerate(bg["colors"]) if off(c)]
    return out


def lock_checks(
    raw: Any,
    board: Json,
    base: Path,
    file_of: FileOf,
    over_kit: Any = None,
    kit_theme: Any = None,
) -> list[Finding]:
    """`E-BRAND-LOCK` for `board` (its theme resolved) whose own theme was `raw`; `over_kit`:
    what a board with a style (`kit:`) sets itself over `kit_theme`, the style's."""
    pointers: list[str] = []
    key = selector(raw) if isinstance(raw, dict) else None
    if key and isinstance(raw[key], str):
        kit, _ = resolve_theme({"theme": raw[key], "scenes": []}, base, file_of)
        pointers += _overrides(raw, _brand(kit).get("lock", []))
    if over_kit is not None:
        under, _ = resolve_theme({"theme": kit_theme, "scenes": []}, base, file_of)
        locks = _brand(under).get("lock", [])
        pointers += (
            _overrides(over_kit, locks) if isinstance(over_kit, dict) else ["/theme"] * bool(locks)
        )
    if "palette" in _brand(board).get("lock", []):
        pointers += _off_palette(board)
    if not pointers:
        return []
    name = board["theme"].get("name", "the brand kit")
    msg = f"locked by {name}'s brand block (brand.lock); a board may not override it"
    return [Finding(p, CODE, "error", msg) for p in dict.fromkeys(pointers)]


def fill_logos(board: Json) -> list[Finding]:
    """Give each `brand-logo` element the kit's logo as its `src` (inlined with the other
    assets); `E-ASSET` where the theme has none."""
    logo = _brand(board).get("logo")
    found: list[Finding] = []
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            if isinstance(el, dict) and el.get("type") == "brand-logo":
                if logo:
                    el["src"] = logo
                else:
                    at = "/" + "/".join(map(str, ["scenes", i, *parts]))
                    found.append(Finding(at, "E-ASSET", "error", "no brand.logo in the theme"))
    return found
