"""i18n in the browser: every locale measured, `fit: shrink` (`I-SHRUNK`), RTL `dir`, pinned
Noto fallbacks and `W-GLYPH-MISSING`.

Gate: `locale_fit_misclassified == 0`: each board of `examples/defects/i18n-fit/`, checked
in `es`, `de`, `ja` and `ar`, gives exactly its expected code and pointer in that locale
(first line `# expect: CODE POINTER`, or `# expect: -` for none). A local fixture server
stands in for Google Fonts: it serves subsets of Noto Sans JP and Noto Sans Arabic that
cover the corpus text, so no test touches the network.
"""

import re
import shutil
import threading
from collections import Counter
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from reelspec import render, timeline
from reelspec.checks.browser import FONT_MIN_PX
from reelspec.presets import output_width
from reelspec.resolve import load_board
from reelspec.runtime import Session

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "examples" / "defects" / "i18n-fit"
FONTS = Path(__file__).parent / "fixtures" / "fonts"
LOCALES = ("es", "de", "ja", "ar")
FACES = {  # family -> (fixture file, unicode-range)
    "Noto Sans JP": ("noto-sans-jp-subset.woff2", "U+3000-30FF, U+4E00-9FFF, U+FF00-FFEF"),
    "Noto Sans Arabic": ("noto-sans-arabic-subset.woff2", "U+0600-06FF, U+FB50-FDFF, U+FE70-FEFF"),
}

Found = tuple[str, str]


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The corpus copied out of the repo (the lock is written beside the board), with the
    fixture font server and an empty font cache."""
    hits: Counter[str] = Counter()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path, _, query = self.path.partition("?")
            hits[path] += 1
            family = re.search(r"family=([^&:]+)", query)
            name = family.group(1).replace("+", " ").replace("%20", " ") if family else ""
            if path == "/css2" and name in FACES:
                file, rng = FACES[name]
                body = (
                    f"@font-face {{\n  font-family: '{name}';\n  font-style: normal;\n"
                    f"  font-weight: 400;\n  src: url({base}/files/{file}) format('woff2');\n"
                    f"  unicode-range: {rng};\n}}\n"
                ).encode()
                kind = "text/css"
            elif path.startswith("/files/") and (FONTS / path[7:]).is_file():
                body, kind = (FONTS / path[7:]).read_bytes(), "font/woff2"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    tmp = tmp_path_factory.mktemp("i18n-fit")
    shutil.copytree(CORPUS, tmp / "corpus")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("REELSPEC_GOOGLE_FONTS_URL", f"{base}/css2")
        mp.setenv("XDG_CACHE_HOME", str(tmp / "cache"))
        yield tmp / "corpus"
    httpd.shutdown()


def _expected(path: Path) -> list[Found]:
    match = re.match(r"# expect: (\S+) ?(\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return [] if match.group(1) == "-" else [(match.group(1), match.group(2))]


def _boards(root: Path) -> list[Path]:
    return sorted(root.glob("*.yaml"))


def _found(path: Path, locale: str) -> list[Found]:
    findings = render.check(path, locale=locale).findings
    assert all(f.locale == locale for f in findings), findings
    return [(f.code, f.pointer) for f in findings]


def test_locale_fit_corpus(corpus: Path) -> None:
    pairs = [(p, loc) for p in _boards(corpus) for loc in LOCALES]
    wrong = [(p.name, loc, got) for p, loc in pairs if (got := _found(p, loc)) != _expected(p)]
    print(f"locale_fit_misclassified={len(wrong)} of {len(pairs)} board-locale pairs")
    codes = {c for p in _boards(corpus) for c, _ in _expected(p)}
    assert codes == {"E-OVERFLOW", "I-SHRUNK", "W-GLYPH-MISSING"}
    assert len(pairs) >= 20 and wrong == []


def test_fallback_fonts_pinned_in_the_lock(corpus: Path) -> None:
    render.check(corpus / "clean.yaml", locale="ja")
    render.check(corpus / "clean.yaml", locale="ar")
    lock = (corpus / "reelspec.fonts.lock").read_text()
    assert "fallback:Noto Sans JP" in lock and "fallback:Noto Sans Arabic" in lock
    assert re.search(r'"sha256": "[0-9a-f]{64}"', lock)
    board = load_board(corpus / "clean.yaml", locale="es").board
    assert "_fallbacks" not in board  # Latin text needs no fallback


def _page(path: Path, locale: str, script: str) -> Any:
    resolved = load_board(path, locale=locale)
    preset = render.pick_preset(resolved.board, None)
    with Session(preset.size) as session:
        timeline.load(session, render.page_board(resolved.board, preset))
        return session.page.evaluate(script)


DIRS = """() => ({
  text: [...document.querySelectorAll('[data-pointer]')].map((e) => e.dir),
  layout: [document.documentElement, ...document.querySelectorAll('.scene')].map((e) => e.dir),
})"""
SIZES = """() => [...document.querySelectorAll('[data-pointer]')]
  .map((e) => parseFloat(getComputedStyle(e).fontSize))"""


def test_rtl_text_direction(corpus: Path) -> None:
    ar = _page(corpus / "clean.yaml", "ar", DIRS)
    assert ar["text"] and set(ar["text"]) == {"rtl"}
    assert set(ar["layout"]) == {""}  # layouts are not mirrored
    es = _page(corpus / "clean.yaml", "es", DIRS)
    assert set(es["text"]) == {""}


def test_shrink_never_below_min_size(corpus: Path) -> None:
    path = corpus / "shrink-too-long.yaml"
    preset = render.pick_preset(load_board(path).board, None)
    floor = FONT_MIN_PX * preset.size[0] / output_width(preset)
    for loc in LOCALES:
        px = _page(path, loc, SIZES)
        assert px and min(px) >= floor, (loc, px, floor)
        assert min(px) < floor + 1  # shrunk as far as allowed
        found = _found(path, loc)
        assert ("E-FONT-MIN", "/scenes/0/title/text") not in found
        shrunk = _page(corpus / "shrink.yaml", loc, SIZES)
        assert floor <= min(shrunk) < 62, (loc, shrunk)
