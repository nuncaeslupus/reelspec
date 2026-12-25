"""`build`: render only the boards whose input hash changed since the manifest was written.

Per board: `input_hash` (board bytes, each locale's i18n file and fully resolved board, so
assets, fonts and resolved vars, plus preset, formats, the reelspec version and, under
`style: auto`, the seed) -> same hash as
the manifest and every recorded output still there: skipped; else `render.render` on one
shared browser session, and the manifest entry is rewritten. Paths in the manifest are
relative to the working directory (the repo root, in the Action).
"""

import hashlib
import json
import os
from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import reelspec
from reelspec import encode, kits, plugins, render
from reelspec.autostyle import seed_of
from reelspec.fonts import FontMode
from reelspec.model import BoardError, Finding, parse
from reelspec.resolve import load_board
from reelspec.runtime import Session

MANIFEST = Path(".reelspec/manifest.json")
MANIFEST_VERSION = 1


@dataclass
class BoardResult:
    board: str  # manifest key: the board's path, relative to the working directory
    hash: str
    rendered: bool
    ok: bool
    outputs: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "board": self.board,
            "hash": self.hash,
            "rendered": self.rendered,
            "ok": self.ok,
            "outputs": self.outputs,
            "findings": [f.to_dict() for f in self.findings],
        }


def key(path: Path) -> str:
    """`path` relative to the working directory when it is inside it, with `/` separators."""
    rel = os.path.relpath(path)
    return Path(path if rel.startswith("..") else rel).as_posix()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def input_hash(
    path: Path,
    preset_name: str | None = None,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = "all",
    formats: Sequence[str] | None = None,
) -> str:
    """sha256 of everything a render of `path` depends on (see the module docstring)."""
    per_locale: dict[str, Any] = {}
    for loc in render.locales(path, locale):
        resolved = load_board(path, variables, font_mode, loc)
        strings = path.parent / "i18n" / f"{loc}.yaml"
        per_locale[loc] = {
            "preset": render.pick_preset(resolved.board, preset_name, path.parent).name,
            "i18n": _sha(strings.read_bytes()) if strings.is_file() else None,
            # a style counts by what it gave the board, not by where it is
            "board": {k: v for k, v in resolved.board.items() if k != kits.KEY},
        }
    payload: dict[str, Any] = {
        "reelspec": reelspec.__version__,
        "board": _sha(path.read_bytes()),
        "formats": list(formats or ()),
        "locales": per_locale,
    }
    if plugins.SCRIPTS:  # page code the resolved board does not show; only then, as `seed`
        payload["plugins"] = plugins.SCRIPTS
    seed = seed_of(parse(path))
    if seed is not None:  # only then, so other boards keep their manifest hashes
        payload["seed"] = seed
    return _sha(json.dumps(payload, sort_keys=True, default=str).encode())


def load_manifest(path: Path) -> dict[str, Any]:
    """The manifest's `boards` (board -> {hash, outputs}); empty when there is none yet."""
    if path.is_symlink() or path.parent.is_symlink():  # it would be written there
        raise render.UsageError(f"manifest {path} is a link to somewhere else; name the file")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise render.UsageError(f"cannot read manifest {path}: {exc}") from exc
    boards = data.get("boards") if isinstance(data, dict) else None
    return boards if isinstance(boards, dict) else {}


def save_manifest(path: Path, boards: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"version": MANIFEST_VERSION, "boards": dict(sorted(boards.items()))}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _fresh(entry: Any, digest: str) -> bool:
    if not isinstance(entry, dict) or entry.get("hash") != digest:
        return False
    outputs = entry.get("outputs")
    return isinstance(outputs, list) and bool(outputs) and all(Path(o).is_file() for o in outputs)


def _error(message: str) -> Finding:
    return Finding("", "E-RUNTIME", "error", message)


def build(
    boards: Sequence[Path],
    manifest: Path = MANIFEST,
    formats: Sequence[str] | None = None,
    preset_name: str | None = None,
    force: bool = False,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = "all",
    on_board: Callable[[BoardResult], None] | None = None,
) -> list[BoardResult]:
    """Render each board whose input hash or outputs changed, beside the board; the manifest
    is rewritten after each render, so an interrupted build keeps what it finished."""
    entries = load_manifest(manifest)
    results: list[BoardResult] = []
    opts: dict[str, Any] = {"preset_name": preset_name, "variables": variables}
    opts |= {"font_mode": font_mode, "locale": locale}
    with ExitStack() as stack:
        session: Session | None = None
        for path in boards:
            name = key(path)
            try:
                digest = input_hash(path, formats=formats, **opts)
            except BoardError as exc:
                result = BoardResult(name, "", False, False, findings=exc.findings)
            else:
                if _fresh(entries.get(name), digest):
                    result = BoardResult(name, digest, False, True, list(entries[name]["outputs"]))
                else:
                    session = session or stack.enter_context(Session())
                    result = _render(path, name, digest, session, formats, force, opts)
                    if result.ok:
                        entries[name] = {"hash": digest, "outputs": result.outputs}
                        save_manifest(manifest, entries)
            results.append(result)
            if on_board:
                on_board(result)
    return results


def _render(
    path: Path,
    name: str,
    digest: str,
    session: Session,
    formats: Sequence[str] | None,
    force: bool,
    opts: dict[str, Any],
) -> BoardResult:
    try:
        out = render.render(path, formats=formats, force=force, session=session, **opts)
    except BoardError as exc:
        return BoardResult(name, digest, True, False, findings=exc.findings)
    except (render.PageError, encode.FfmpegFailed, OSError, ValueError) as exc:
        return BoardResult(name, digest, True, False, findings=[_error(str(exc))])
    findings = [f for f in out.findings if f.severity != "info"]
    outputs = [key(p) for p in out.outputs.values()]
    return BoardResult(name, digest, True, bool(outputs), outputs, findings)
