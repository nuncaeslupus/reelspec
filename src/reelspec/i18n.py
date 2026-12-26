"""Locales: the `locales` header, `i18n/<locale>.yaml` strings, `{{t.key}}`, reading units.

The first `locales` entry is the default (`en` when there is no header). `apply` fills each
`{{t.key}}` from the locale's file beside the board (nested mappings give dotted keys) before
vars are filled, so a translation may hold `{{name}}`. A key named in the CLI's vars wins over
the file. A missing file or key is `E-I18N-KEY` at the field, with `locale` set; the field
keeps the key's name so the page still has text to measure.

In the page (`runtime/i18n.js`): RTL locales set `dir="rtl"` on text (layouts are not
mirrored); text that needs CJK, Arabic, Hebrew or emoji glyphs gets the pinned Noto family
(`fallback_fonts`); `fit: shrink` (defaults or scene) shrinks overflowing text.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from reelspec.fonts import FontError, FontMode, fallback
from reelspec.model import Finding, within
from reelspec.vars import PLACEHOLDER, Ptr, finding

DEFAULT = "en"
TAG = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")
CJK_LOCALES = ("ja", "zh", "ko")
RTL_LOCALES = ("ar", "he", "fa", "ur")
CJK = re.compile(
    "[\u1100-\u11ff\u2e80-\u2fdf\u3000-\u303f\u3040-\u30ff\u3130-\u318f\u3400-\u4dbf"
    "\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]"
)
# in colour by themselves (U+2705), or when the text asks for it (U+2764 U+FE0F)
EMOJI = re.compile(
    "[\U0001f000-\U0001faff\u231a\u231b\u23e9-\u23ec\u23f0\u23f3\u25fd\u25fe\u2614\u2615\u2648-\u2653"
    "\u267f\u2693\u26a1\u26aa\u26ab\u26bd\u26be\u26c4\u26c5\u26ce\u26d4\u26ea\u26f2\u26f3\u26f5\u26fa\u26fd"
    "\u2705\u270a\u270b\u2728\u274c\u274e\u2753-\u2755\u2757\u2795-\u2797\u27b0\u27bf\u2b1b\u2b1c\u2b50"
    "\u2b55]|[\u2194-\u2bff](?=\ufe0f)"
)
SCRIPTS = (  # (glyphs, Noto family per language, else the first)
    (CJK, {"ja": "Noto Sans JP", "zh": "Noto Sans SC", "ko": "Noto Sans KR"}),
    (
        re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]"),
        {"ar": "Noto Sans Arabic"},
    ),
    (re.compile("[\u0590-\u05ff\ufb1d-\ufb4f]"), {"he": "Noto Sans Hebrew"}),
    (EMOJI, {"emoji": "Noto Color Emoji"}),
)
WORD = re.compile(r"\S+")
LOCALE_SLOT = re.compile(r"\{\{\s*locale\s*\}\}")


def declared(raw: Any) -> list[str] | None:
    """The header's `locales` as written (strings only), or None without a header."""
    locales = raw.get("locales") if isinstance(raw, dict) else None
    if not isinstance(locales, list):
        return None
    return [loc for loc in locales if isinstance(loc, str)]


def valid(raw: Any) -> list[str]:
    """The declared locales that are language tags (safe as file names), else [`en`]."""
    return [loc for loc in declared(raw) or [] if TAG.fullmatch(loc)] or [DEFAULT]


def chosen(raw: Any, locale: str | None) -> list[str]:
    """`--locale`: None is the default locale, `all` every one; ValueError if not declared."""
    locales = valid(raw)
    if locale is None:
        return locales[:1]
    if locale == "all":
        return locales
    if locale not in locales:
        raise ValueError(f"unknown locale {locale!r}; the board has {', '.join(locales)}")
    return [locale]


def board_locale(board: Any) -> str:
    """The locale a resolved board was filled for."""
    loc = board.get("_locale") if isinstance(board, dict) else None
    return loc if isinstance(loc, str) else valid(board)[0]


def reading_units(text: str, locale: str) -> float:
    """Words for space-separated scripts; in `ja`, `zh`, `ko`, CJK characters / 2 plus the
    words of what is left."""
    if locale.split("-", 1)[0].lower() not in CJK_LOCALES:
        return len(WORD.findall(text))
    chars = len(CJK.findall(text))
    return chars / 2 + len(WORD.findall(CJK.sub(" ", text)))


def _texts(node: Any) -> Iterable[str]:
    if isinstance(node, str):
        if not node.startswith("data:"):
            yield node
    elif isinstance(node, list | dict):
        for v in node.values() if isinstance(node, dict) else node:
            yield from _texts(v)


def needs(texts: Iterable[str], locale: str) -> dict[str, set[int]]:
    """Noto family -> the code points of `texts` it is wanted for."""
    lang = locale.split("-", 1)[0].lower()
    out: dict[str, set[int]] = {}
    for text in texts:
        for pattern, families in SCRIPTS:
            if found := pattern.findall(text):
                family = families.get(lang) or next(iter(families.values()))
                out.setdefault(family, set()).update(map(ord, found))
    return out


def fallback_fonts(board: dict[str, Any], base: Path, mode: FontMode, locale: str) -> list[Finding]:
    """Embed the pinned Noto faces the scenes' text needs: `_fonts` gains them and
    `_fallbacks` names their families. A family that cannot be had is `E-FONT`."""
    families: list[str] = []
    findings = []
    for family, cps in needs(_texts(board.get("scenes")), locale).items():
        try:
            faces = fallback(family, cps, base, mode)
        except FontError as exc:
            findings.append(Finding("/locales", "E-FONT", "error", str(exc), locale=locale))
            continue
        board["_fonts"] = [*board.get("_fonts", []), *faces]
        families += [faces[0]["family"]] if faces else []
    if families:
        board["_fallbacks"] = families
    return findings


def output_base(base: Path, locale: str, multi: bool) -> Path:
    """`{{locale}}` in `-o` is filled; otherwise `--locale all` adds `.<locale>`."""
    text = str(base)
    if LOCALE_SLOT.search(text):
        return Path(LOCALE_SLOT.sub(locale, text))
    return base.with_name(f"{base.name}.{locale}") if multi else base


def _flat(data: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in data.items():
        name = f"{prefix}{key}"
        out[name] = value
        if isinstance(value, dict):
            out.update(_flat(value, f"{name}."))
    return out


def strings(base: Path, locale: str) -> tuple[dict[str, Any] | None, str]:
    """The locale file's keys (dotted for nested groups), or None and why."""
    path = base / "i18n" / f"{locale}.yaml"
    if not within(base, path):
        return None, f"i18n/{locale}.yaml links outside the storyboard directory"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, f"i18n/{locale}.yaml not found"
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        return None, f"cannot read i18n/{locale}.yaml: {exc}"
    if not isinstance(data, dict):
        return None, f"i18n/{locale}.yaml must hold a mapping of keys to text"
    return _flat({str(k): v for k, v in data.items()}), ""


def _header_findings(raw: Any) -> list[Finding]:
    locales = raw.get("locales") if isinstance(raw, dict) else None
    if not isinstance(locales, list):
        return []
    return [
        finding("E-I18N-KEY", ["locales", i], f"{loc!r} is not a language tag such as en or pt-BR")
        for i, loc in enumerate(locales)
        if isinstance(loc, str) and not TAG.fullmatch(loc)
    ]


def apply(raw: Any, base: Path, locale: str, skip: Iterable[str] = ()) -> tuple[Any, list[Finding]]:
    """Fill every `{{t.key}}` outside the `vars` header for `locale`; names in `skip` (given
    as vars) are left for vars to fill."""
    findings = _header_findings(raw)
    skipped = set(skip)
    table: dict[str, Any] | None = None
    why = ""
    loaded = False

    def lookup(key: str, path: Ptr) -> str | None:
        nonlocal table, why, loaded
        if not loaded:
            table, why = strings(base, locale)
            loaded = True
        if table is None:
            reason = why
        elif key not in table:
            reason = f"no key {key!r} in i18n/{locale}.yaml"
        elif isinstance(table[key], dict | list) or table[key] is None:
            reason = f"{key!r} in i18n/{locale}.yaml is not text"
        else:
            return str(table[key])
        findings.append(replace(finding("E-I18N-KEY", path, reason), locale=locale))
        return None

    def text(s: str, path: Ptr) -> str:
        def fill(m: re.Match[str]) -> str:
            name = m.group(1)
            if not name.startswith("t.") or name in skipped:
                return m.group(0)
            value = lookup(name[2:], path)
            return name if value is None else value

        return PLACEHOLDER.sub(fill, s)

    def walk(node: Any, path: Ptr) -> Any:
        if isinstance(node, str):
            return text(node, path)
        if isinstance(node, list):
            return [walk(v, [*path, i]) for i, v in enumerate(node)]
        if isinstance(node, dict):
            if path[-1:] == ["words"]:  # a text's words, which its keys name
                node = {
                    text(k, [*path, k]) if isinstance(k, str) else k: v for k, v in node.items()
                }
            return {
                k: v if path == [] and k == "vars" else walk(v, [*path, k]) for k, v in node.items()
            }
        return node

    return walk(raw, []), findings


def stamp(findings: list[Finding], locale: str) -> list[Finding]:
    """Set `locale` on findings that have none, except those on the `locales` header."""
    return [
        f if f.locale or f.pointer.startswith("/locales") else replace(f, locale=locale)
        for f in findings
    ]


def merge(per_locale: Iterable[list[Finding]]) -> list[Finding]:
    """One list over several locales: a problem every locale shares is kept once, under the
    first locale that has it."""
    seen: dict[tuple[str, str, str], Finding] = {}
    for found in per_locale:
        for f in found:
            seen.setdefault((f.pointer, f.code, f.message), f)
    return list(seen.values())
