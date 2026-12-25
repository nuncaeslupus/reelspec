"""Theme fonts as embedded @font-face data: local files, `google:` and `system:` fonts.

- Local file (`fonts/Inter.woff2`): read from the storyboard's directory, as in v0.1.
- `google:Family[:400,700]`: the CSS2 API is asked once (woff2 user agent) and every face
  file it lists is downloaded into `~/.cache/reelspec/fonts/` (`$XDG_CACHE_HOME` honoured),
  stored by sha256. Each face's URL and sha256 are pinned in `reelspec.fonts.lock` beside the
  board; a later download whose hash differs is `E-FONT` unless `--update-fonts` re-pins.
  `--offline` uses only the lock, the cache index and cached files.
- `system:Family`: located with `fc-match` (Linux) or by file name in the OS font dirs.
- A bare family name stays a CSS family (v0.1): `W-FONT-UNEMBEDDED`, severity `info`.
- Script fallbacks (`fallback`): a pinned Noto family for a locale's CJK, Arabic, Hebrew or
  emoji text. The lock pins, under `fallback:Family`, only the faces whose unicode-range
  covers the text (url and sha256); those are downloaded once and embedded.

`REELSPEC_GOOGLE_FONTS_URL` points the CSS2 API elsewhere (tests use a local server).
"""

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from reelspec.model import Finding, within

Json = dict[str, Any]
FontMode = Literal["online", "offline", "update"]
LocalFile = Callable[[str, list[str | int]], Path | None]

LOCK_NAME = "reelspec.fonts.lock"
PACKAGE_LOCK = Path(__file__).with_name(LOCK_NAME)  # the type sets' pins (`typesets`)
GOOGLE_CSS = "https://fonts.googleapis.com/css2"
GOOGLE_FILES = "https://fonts.gstatic.com"
# A browser user agent, so the CSS2 API answers with woff2 files.
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
)
MAX_BYTES = 20_000_000
TIMEOUT_S = 30
FONT_TYPES = {
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".ttc": "font/collection",
}
OS_FONT_DIRS = {
    "darwin": ["/System/Library/Fonts", "/Library/Fonts", "~/Library/Fonts"],
    "win32": ["C:/Windows/Fonts", "~/AppData/Local/Microsoft/Windows/Fonts"],
}
FACE = re.compile(r"@font-face\s*\{([^}]*)\}")
# What a face may carry into the page's CSS (and the lock); anything else drops the face.
VALID = {
    "url": re.compile(r"https?://[^\s'\"()]+"),
    "sha256": re.compile(r"[0-9a-f]{64}"),
    "weight": re.compile(r"\d{1,4}( \d{1,4})?"),
    "style": re.compile(r"normal|italic|oblique"),
    "range": re.compile(
        r"[Uu]\+[0-9A-Fa-f?]+(-[0-9A-Fa-f]+)?(,\s*[Uu]\+[0-9A-Fa-f?]+(-[0-9A-Fa-f]+)?)*"
    ),
}


class FontError(Exception):
    """A `google:` or `system:` font that cannot be had."""


def cache_dir() -> Path:
    root = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(root) / "reelspec" / "fonts"


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _data_url(data: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def _fetch(url: str) -> bytes:
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        raise FontError(f"not an http(s) URL: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # scheme checked above
            data: bytes = resp.read(MAX_BYTES + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise FontError(f"download failed: {url}: {exc}") from exc
    if len(data) > MAX_BYTES:
        raise FontError(f"larger than {MAX_BYTES} bytes: {url}")
    return data


def _parse_google(spec: str) -> tuple[str, list[str]]:
    family, _, weights = spec.removeprefix("google:").partition(":")
    ws = [w.strip() for w in weights.split(",")] if weights else []
    if not family.strip() or not all(re.fullmatch(r"\d+(\.\.\d+)?", w) for w in ws):
        raise FontError(
            f"expected google:Family, google:Family:400,700 or google:Family:100..900, got {spec!r}"
        )
    return family.strip(), ws


def _valid(face: Any, pinned: bool) -> bool:
    """A face (from the CSS2 API, or a lock / cache-index record when `pinned`) safe to use:
    known keys with valid values, its URL on the font host, and a sha256 when pinned."""
    if not isinstance(face, dict) or (pinned and "sha256" not in face):
        return False
    if not all(
        k in VALID and isinstance(v, str) and VALID[k].fullmatch(v) for k, v in face.items()
    ):
        return False
    host = urllib.parse.urlsplit(os.environ.get("REELSPEC_GOOGLE_FONTS_URL") or GOOGLE_FILES)
    url = urllib.parse.urlsplit(face.get("url", ""))
    return (url.scheme, url.netloc) == (host.scheme, host.netloc)


def _faces_from_css(css: str) -> list[Json]:
    faces = []
    for block in FACE.findall(css):
        url = re.search(r"url\(\s*['\"]?([^'\")\s]+)", block)
        face: Json = {"url": url.group(1) if url else ""}
        for key, prop in (
            ("weight", "font-weight"),
            ("style", "font-style"),
            ("range", "unicode-range"),
        ):
            m = re.search(rf"{prop}\s*:\s*([^;]+);", block)
            if m:
                face[key] = m.group(1).strip()
        if _valid(face, pinned=False):
            faces.append(face)
    return faces


def _cached(sha: str | None) -> bytes | None:
    if sha is None or not VALID["sha256"].fullmatch(sha):
        return None
    path = cache_dir() / f"{sha}.woff2"
    if not path.is_file():
        return None
    data = path.read_bytes()
    return data if hashlib.sha256(data).hexdigest() == sha else None


def _package_pins(spec: str) -> list[Json] | None:
    """The package lock's faces of `spec` (a type set's font), when they are on the font host."""
    try:
        faces = json.loads(PACKAGE_LOCK.read_text()).get(spec)
    except (OSError, json.JSONDecodeError):
        return None
    ok = isinstance(faces, list) and faces and all(_valid(f, pinned=True) for f in faces)
    return faces if ok else None


def google(spec: str, lock: Json, mode: FontMode) -> list[tuple[Json, bytes]]:
    """Every face of `spec` with its bytes; pins them in `lock` (changed in place). A spec the
    board's lock lacks takes the package lock's pins (the type sets') before asking the API.
    A weight range (`100..900`) asks for the variable font."""
    family, weights = _parse_google(spec)
    index = cache_dir() / f"{hashlib.sha256(spec.encode()).hexdigest()[:32]}.json"
    faces: list[Json] | None = None
    if mode != "update":
        faces = (
            lock.get(spec)
            or _package_pins(spec)
            or (json.loads(index.read_text()) if index.is_file() else None)
        )
        if faces is not None and not (
            isinstance(faces, list) and faces and all(_valid(f, pinned=True) for f in faces)
        ):
            raise FontError(f"{spec}: a bad record in the font lock or cache; run --update-fonts")
    if faces is None:
        if mode == "offline":
            raise FontError(f"{spec} is not in the font cache ({cache_dir()}); run once online")
        query = f"{family}:wght@{';'.join(weights)}" if weights else family
        url = os.environ.get("REELSPEC_GOOGLE_FONTS_URL") or GOOGLE_CSS
        css = _fetch(f"{url}?family={urllib.parse.quote(query, safe=':@')}&display=block")
        faces = _faces_from_css(css.decode("utf-8", "replace"))
        if not faces:
            raise FontError(f"Google Fonts lists no font files for {spec}")
    out = []
    for face in faces:
        pinned = face.get("sha256")
        data = _cached(pinned)
        if data is None:
            if mode == "offline":
                raise FontError(f"{spec}: {face['url']} is not in the font cache")
            data = _fetch(face["url"])
            got = hashlib.sha256(data).hexdigest()
            if pinned and got != pinned:
                raise FontError(
                    f"{spec}: {face['url']} has sha256 {got}, the lock pins {pinned}; "
                    "run with --update-fonts to re-pin"
                )
            cache_dir().mkdir(parents=True, exist_ok=True)
            (cache_dir() / f"{got}.woff2").write_bytes(data)
        out.append(({**face, "sha256": hashlib.sha256(data).hexdigest()}, data))
    records = [rec for rec, _ in out]
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(json.dumps(records, indent=1) + "\n")
    lock[spec] = records
    return out


def _ranges(spec: str) -> list[tuple[int, int]]:
    """`U+0600-06FF, U+30??` as inclusive code point intervals."""
    out = []
    for part in spec.replace("u+", "U+").split(","):
        lo, _, hi = part.strip().removeprefix("U+").partition("-")
        if "?" in lo:
            lo, hi = lo.replace("?", "0"), lo.replace("?", "F")
        out.append((int(lo, 16), int(hi or lo, 16)))
    return out


def _covered(face: Json, cps: set[int]) -> set[int]:
    rng = _ranges(face["range"]) if "range" in face else [(0, 0x10FFFF)]
    return {cp for cp in cps if any(lo <= cp <= hi for lo, hi in rng)}


def _refuse_link(base: Path, lock_path: Path) -> None:
    if not within(base, lock_path):
        raise FontError(f"{LOCK_NAME} links outside the storyboard directory")


def fallback(family: str, needed: set[int], base: Path, mode: FontMode) -> list[Json]:
    """@font-face entries (family `reelspec-fallback-<slug>`) of the Google font `family`
    whose unicode-range holds any of `needed`. The lock beside the board keeps every face it
    has pinned, for any text; the CSS2 API is asked again only for code points no pinned
    face covers. FontError when they cannot be had."""
    spec = f"fallback:{family}"
    lock_path = base / LOCK_NAME
    _refuse_link(base, lock_path)
    try:
        lock: Json = json.loads(lock_path.read_text()) if lock_path.is_file() else {}
    except (OSError, json.JSONDecodeError) as exc:
        raise FontError(f"cannot read {LOCK_NAME}: {exc}") from exc
    faces = [] if mode == "update" else lock.get(spec, [])
    if not (isinstance(faces, list) and all(_valid(f, pinned=True) for f in faces)):
        raise FontError(f"{spec}: a bad record in {LOCK_NAME}; run --update-fonts")
    left = needed - set().union(*(_covered(f, needed) for f in faces))
    if left and mode != "offline":
        url = os.environ.get("REELSPEC_GOOGLE_FONTS_URL") or GOOGLE_CSS
        css = _fetch(f"{url}?family={urllib.parse.quote(family)}&display=block")
        known = {f["url"] for f in faces}
        listed = _faces_from_css(css.decode("utf-8", "replace"))
        faces = faces + [f for f in listed if f["url"] not in known and _covered(f, left)]
    pins = faces
    faces = [f for f in pins if _covered(f, needed)]
    if not faces:
        raise FontError(f"{spec} is not in {LOCK_NAME} and lists no face for this text")
    name = f"reelspec-fallback-{_slug(family)}"
    out = []
    for face in faces:
        pinned = face.get("sha256")
        data = _cached(pinned)
        if data is None:
            if mode == "offline":
                raise FontError(f"{spec}: {face['url']} is not in the font cache")
            data = _fetch(face["url"])
            got = hashlib.sha256(data).hexdigest()
            if pinned and got != pinned:
                raise FontError(
                    f"{spec}: {face['url']} has sha256 {got}, the lock pins {pinned}; "
                    "run with --update-fonts to re-pin"
                )
            cache_dir().mkdir(parents=True, exist_ok=True)
            (cache_dir() / f"{got}.woff2").write_bytes(data)
            face["sha256"] = got
        extra = {k: face[k] for k in ("weight", "style", "range") if k in face}
        out.append({"family": name, "src": _data_url(data, "font/woff2"), **extra})
    lock[spec] = pins
    text = json.dumps(lock, indent=2, sort_keys=True) + "\n"
    if not lock_path.is_file() or lock_path.read_text() != text:
        lock_path.write_text(text)
    return out


def system(family: str) -> Path:
    """The font file of an installed family."""
    if fc := shutil.which("fc-match"):
        res = subprocess.run(  # fixed program; family after `--`
            [fc, "-f", "%{family}\n%{file}", "--", family],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_S,
            check=False,
        )
        names, _, file = res.stdout.partition("\n")
        if family.casefold() in {n.strip().casefold() for n in names.split(",")}:
            return Path(file)
        raise FontError(f"system font not found: {family!r} (fc-match gives {names!r})")
    key = re.sub(r"[^a-z0-9]", "", family.lower())
    for d in OS_FONT_DIRS.get(sys.platform, []):
        root = Path(d).expanduser()
        for p in sorted(root.rglob("*")) if root.is_dir() else []:
            if p.suffix.lower() in FONT_TYPES and re.sub(
                r"[^a-z0-9]", "", p.stem.lower()
            ).startswith(key):
                return p
    raise FontError(f"system font not found: {family!r}")


def embed(
    fonts: Json, base: Path, local: LocalFile, mode: FontMode
) -> tuple[list[Json], list[Finding]]:
    """@font-face entries for `theme.fonts`; each embedded role's value becomes its family.

    `local` resolves a local file (and reports `E-ASSET` itself).
    """
    faces: list[Json] = []
    findings: list[Finding] = []
    lock_path = base / LOCK_NAME
    lock: Json | None = None
    for role, ref in fonts.items():
        ptr: list[str | int] = ["theme", "fonts", role]
        pointer = f"/theme/fonts/{role}"
        try:
            if ref.startswith("google:"):
                if lock is None:
                    _refuse_link(base, lock_path)
                    lock = json.loads(lock_path.read_text()) if lock_path.is_file() else {}
                got = google(ref, lock, mode)
                family = f"reelspec-{role}-{_slug(_parse_google(ref)[0])}"
                mimes = ["font/woff2"] * len(got)
            elif ref.startswith("system:"):
                name = ref.removeprefix("system:").strip()
                path = system(name)
                mime = FONT_TYPES.get(path.suffix.lower())
                if mime is None or not path.is_file():
                    raise FontError(f"system font {name!r} is {path}, not an embeddable font")
                got, family, mimes = (
                    [({}, path.read_bytes())],
                    f"reelspec-{role}-{_slug(name)}",
                    [mime],
                )
            elif Path(ref).suffix.lower() in FONT_TYPES:
                p = local(ref, ptr)
                if p is None:
                    continue
                got, family = [({}, p.read_bytes())], f"reelspec-{role}-{p.stem}"
                mimes = [FONT_TYPES[p.suffix.lower()]]
            else:
                msg = f"font {ref!r} is a family name, not embedded: output depends on the machine"
                findings.append(Finding(pointer, "W-FONT-UNEMBEDDED", "info", msg))
                continue
        except (FontError, json.JSONDecodeError, OSError) as exc:
            findings.append(Finding(pointer, "E-FONT", "error", str(exc)))
            continue
        for (rec, data), mime in zip(got, mimes, strict=True):
            extra: Json = {k: rec[k] for k in ("weight", "style", "range") if k in rec}
            faces.append({"family": family, "src": _data_url(data, mime), **extra})
        fonts[role] = family
    if lock is not None:
        text = json.dumps(lock, indent=2, sort_keys=True) + "\n"
        if not lock_path.is_file() or lock_path.read_text() != text:
            lock_path.write_text(text)
    return faces, findings
