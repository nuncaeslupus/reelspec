"""An MP4 drawn and encoded inside the browser's pages: the same pictures, in their places."""

import io
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image, ImageChops

from reelspec import encode, film, frames, render, reuse
from reelspec.runtime import PageError, Session

FPS = 30
BOARD: dict[str, Any] = {
    "version": 1,
    "title": "Film",
    "defaults": {"pace": "hold", "transition": "cut"},
    "scenes": [
        {"id": "a", "dur": 1.2, "title": {"text": "One"}},
        {
            "id": "b",
            "dur": 2,
            "canvas": {
                "size": [1280, 720],
                "elements": [
                    {"id": "w", "type": "text", "text": "Dust", "size": 160, "at": [400, 200]},
                    {"id": "r", "type": "shape", "kind": "rect", "at": [100, 500, 300, 100]},
                    {
                        "id": "t",
                        "type": "shape",
                        "kind": "rect",
                        "at": [900, 100, 300, 300],
                        "fill": "#ffffff",
                    },
                ],
                "timeline": [
                    {"at": 0.2, "dur": 1.6, "target": "w", "action": "dust-out"},
                    {
                        "at": 0.5,
                        "dur": 1,
                        "target": "t",
                        "action": "animate",
                        "to": {"filter": {"tint": {"color": "#ff0000", "amount": 1}}},
                    },
                    {
                        "at": 0,
                        "dur": 2,
                        "target": "r",
                        "action": "animate",
                        "to": {"rotate": 90, "scale": 2},
                    },
                ],
            },
        },
        {"id": "c", "dur": 1.2, "title": {"text": "Three"}},
    ],
}


@pytest.fixture(autouse=True)
def on(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("REELSPEC_FILM", "1")
    monkeypatch.setenv("REELSPEC_REUSE", "1")
    monkeypatch.setattr(reuse, "cache_dir", lambda: tmp_path / "cache" / "fonts")


@pytest.fixture(scope="module", autouse=True)
def able() -> None:
    with Session((640, 360)) as page:
        if int(page.browser_version.split(".")[0]) < 157:
            pytest.skip("this browser can't draw a page in a canvas")


def shoot(tmp_path: Path, board: dict[str, Any], **options: Any) -> render.Outcome:
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    out = render.render(path, tmp_path / "out", ["mp4"], "x", fps=FPS, **options)
    assert out.outputs, out.findings
    return out


def decoded(video: Path, at: Sequence[int], size: tuple[int, int]) -> list[Image.Image]:
    """The frames `at` (in order) of `video`, found by their number."""
    pick = "+".join(f"eq(n\\,{i})" for i in at)
    args = [encode.ffmpeg(), "-v", "error", "-i", str(video), "-vf", f"select='{pick}'"]
    args += ["-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    raw = subprocess.run(args, capture_output=True, check=True).stdout
    n = size[0] * size[1] * 3
    assert len(raw) == n * len(at)
    return [Image.frombytes("RGB", size, raw[k * n : (k + 1) * n]) for k in range(len(at))]


def off(a: Image.Image, b: Image.Image) -> float:
    """The share of pixels that differ clearly, edges and compression aside."""
    small = [im.convert("RGB").resize((im.width // 4, im.height // 4)) for im in (a, b)]
    diff = ImageChops.difference(*small).convert("L").histogram()
    return sum(diff[40:]) / (small[0].width * small[0].height)


@pytest.mark.parametrize("jobs", [1, 3])
def test_the_film_shows_the_same_as_screenshots(tmp_path: Path, jobs: int) -> None:
    out = shoot(tmp_path, BOARD, jobs=jobs)
    seconds, size = encode.probe(out.outputs["mp4"])
    assert seconds == pytest.approx(len(out.frame_hashes) / FPS, abs=0.02)
    at = [10, 35, 40, 55, 70, 90, 110, 131]
    got = decoded(out.outputs["mp4"], at, size)
    resolved, preset, page = render._open(tmp_path / "board.yaml", "x", None)
    with Session(preset.size) as session:
        assert render._start(session, resolved, preset, page)
        for i, image in zip(at, got, strict=True):
            session.seek(min(i / FPS, page.total))
            want = Image.open(io.BytesIO(session.screenshot("png")))
            assert off(want, image) < 0.002, f"frame {i}"


def test_a_canvas_above_its_parent_stays_where_it_is(tmp_path: Path) -> None:
    """One that lives across frames, as a plugin's may."""
    with Session((640, 360)) as page:
        page.load({"version": 1, "title": "t", "scenes": [{"id": "a", "title": {"text": "x"}}]})
        page.page.evaluate("""() => {
          const c = document.createElement('canvas');
          c.width = c.height = 40;
          c.style.cssText = 'position:absolute;left:-10px;top:-10px;z-index:9';
          c.getContext('2d').fillRect(0, 0, 40, 40);
          const box = document.createElement('div');
          box.style.cssText = 'position:absolute;left:100px;top:100px;z-index:9';
          box.append(c);
          document.body.append(box);
        }""")
        settings = film._settings(page, FPS)
        assert settings
        page.film_start()
        dark = """() => {
          const g = document.querySelector('canvas[content]').getContext('2d');
          const at = (x, y) => Math.max(...g.getImageData(x, y, 1, 1).data.slice(0, 3)) === 0;
          return [at(92, 92), at(128, 128), at(88, 88), at(132, 132)];
        }"""
        for _ in range(3):
            page.film([0.5], settings)
            assert page.page.evaluate(dark) == [True, True, False, False]
        page.film_stop()


def test_a_filter_made_while_filming_goes_on_changing(tmp_path: Path) -> None:
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(BOARD))
    resolved, preset, out = render._open(path, "x", None)
    with Session(preset.size) as page:
        assert render._start(page, resolved, preset, out)
        page.reset(preset.size)  # a page that has shown nothing yet, as a helper's
        page.load(out.page)
        settings = film._settings(page, FPS)
        assert settings
        page.film_start()
        page.film([1.7 + i / 10 for i in range(14)], settings)
        colour = """() => [...document.querySelector('canvas[content]').getContext('2d')
          .getImageData(1050, 250, 1, 1).data]"""
        red, green, *_ = page.page.evaluate(colour)
        assert red > 200 and green < 60


def test_a_paint_that_never_comes_is_an_error_and_the_page_can_film_again() -> None:
    with Session((640, 360)) as page:
        page.load({"version": 1, "title": "t", "scenes": [{"id": "a", "title": {"text": "x"}}]})
        settings = film._settings(page, FPS)
        assert settings
        page.film_start(patience=0.3)
        page.page.evaluate("""() => {
          const c = document.querySelector('canvas[content]');
          // the paint comes, and tells nobody; what gives up on it sets null, which ends this
          Object.defineProperty(c, 'onpaint', { configurable: true,
            set(f) { if (f === null) delete c.onpaint; } });
        }""")
        with pytest.raises(PageError, match="not painted in time"):
            page.film([0.5], settings)
        assert page.film([0.5], settings)


def filmed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, board: dict[str, Any]) -> list[int]:
    """Render it; how many frames each piece that was filmed has."""
    made: list[int] = []
    shot = Session.film

    def noted(self: Session, times: Sequence[float], settings: Any) -> bytes:
        made.append(len(times))
        return shot(self, times, settings)

    with monkeypatch.context() as m:
        m.setattr(Session, "film", noted)
        shoot(tmp_path, board, jobs=1)
    return made


def test_only_the_changed_scene_is_filmed_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert sum(filmed(monkeypatch, tmp_path, BOARD)) == 133
    first = (tmp_path / "out.mp4").read_bytes()
    assert filmed(monkeypatch, tmp_path, BOARD) == []
    assert (tmp_path / "out.mp4").read_bytes() == first
    a, b, c = BOARD["scenes"]
    changed = {**BOARD, "scenes": [a, b, {**c, "title": {"text": "Other"}}]}
    assert filmed(monkeypatch, tmp_path, changed) == [37]
    assert (tmp_path / "out.mp4").read_bytes() != first


def test_a_browser_that_cannot_film_takes_screenshots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(film, "LEVELS", ())
    small = {**BOARD, "scenes": BOARD["scenes"][:1]}
    assert filmed(monkeypatch, tmp_path, small) == []
    assert encode.probe(tmp_path / "out.mp4")[1] == (1280, 720)


@pytest.mark.parametrize(
    ("options", "able"), [("-ts <string>", False), ("-ts <string>\n  -duration <string>", True)]
)
def test_an_ffmpeg_that_cannot_join_is_known(tmp_path: Path, options: str, able: bool) -> None:
    exe = tmp_path / "ffmpeg"
    exe.write_text(f"#!/bin/sh\ncat <<'E'\n{options}\nE\n")
    exe.chmod(0o755)
    assert encode._joins(str(exe)) == able


def test_an_odd_size_is_cut_to_an_even_one(tmp_path: Path) -> None:
    small = {**BOARD, "scenes": BOARD["scenes"][:1]}
    out = shoot(tmp_path, small, scale=0.4375)  # 560 x 315
    assert encode.probe(out.outputs["mp4"])[1] == (560, 314)


def test_a_page_error_stops_the_film_and_the_page_is_put_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with Session((640, 360)) as page:
        page.load({"version": 1, "title": "t", "scenes": [{"id": "a", "title": {"text": "x"}}]})
        settings = film._settings(page, FPS)
        assert settings and film.can(page, FPS)
        page.seek(0.5)
        before = page.screenshot("png")
        monkeypatch.setattr(film, "LEVELS", ((10**9, 10**9, "no codec"),))
        with pytest.raises(PageError):
            film.shoot(
                page,
                {},
                [0.5],
                ["k"],
                [(0, 1)],
                FPS,
                tmp_path / "gone",
                None,
            )
        assert page.page.evaluate("() => !document.querySelector('canvas[content]')")
        page.seek(0.5)
        assert page.screenshot("png") == before


def test_a_helper_without_a_browser_leaves_its_pieces_to_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken(Session):
        def open(self) -> None:
            raise RuntimeError("no memory")

    monkeypatch.setattr(film, "Session", Broken)
    monkeypatch.setattr(frames, "MIN_FRAMES", 1)
    assert len(shoot(tmp_path, BOARD, jobs=3).frame_hashes) == 133


def test_the_level_follows_the_size_and_the_rate() -> None:
    def codec(w: int, h: int, fps: int, scale: float = 1) -> str | None:
        found = film._settings(Session((w, h), scale=scale), fps)
        return found and found[1]

    assert codec(1920, 1080, 30) == "avc1.640028"
    assert codec(1920, 1080, 60) == "avc1.64002A"
    assert codec(1920, 1080, 30, 2) == "avc1.640033"
    assert codec(1920, 1080, 60, 2) == "avc1.640034"
    assert codec(1920, 1080, 60, 4) is None
