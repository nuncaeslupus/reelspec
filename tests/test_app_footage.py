"""The creator's own video behind the graphics: seen in the window, and nowhere else."""

import io
import subprocess
from pathlib import Path

from PIL import Image
from playwright.sync_api import Page, Request
from test_app_live import has, wait, window  # noqa: F401

from reelspec import encode
from reelspec.app import server


def purple(page: Page) -> bool:
    """The clip's colour, as near as its compression leaves it."""
    shot = Image.open(io.BytesIO(page.locator(".picture").screenshot())).convert("RGB")
    colors = shot.getcolors(1 << 24) or []
    near = [
        n
        for n, c in colors
        if isinstance(c, tuple) and max(abs(c[0] - 192), c[1], abs(c[2] - 192)) < 9
    ]
    return sum(near) > 1000


NOW = "document.querySelector('.picture video').currentTime"


def test_footage_follows_time_and_is_not_exported(
    window: tuple[Page, server.Server, Path],  # noqa: F811
    tmp_path: Path,
) -> None:
    page, _, path = window
    clip = tmp_path / "mine.webm"  # the test's browser has no H.264
    color = ["-f", "lavfi", "-i", "color=c=0xc000c0:s=320x180:r=30:d=8"]
    subprocess.run(
        [encode.ffmpeg(), "-v", "error", *color, "-c:v", "libvpx-vp9", str(clip)], check=True
    )
    before = path.read_bytes()
    sent: list[Request] = []
    page.on("request", lambda r: sent.append(r) if r.method != "GET" else None)
    assert not purple(page)
    with page.expect_file_chooser() as chooser:  # one click, and the file
        page.click("#footage")
    chooser.value.set_files(clip)
    wait(page, lambda: purple(page))
    wait(page, lambda: has(page, (255, 0, 0)))  # the graphics stay on it
    page.click("#strip", position={"x": 300, "y": 40})
    at = float(page.get_attribute("#strip", "aria-valuenow") or 0)
    wait(page, lambda: abs(page.evaluate(NOW) - at) < 0.05)
    page.fill("#shift-at", "0:02")
    page.press("#shift-at", "Enter")
    wait(page, lambda: abs(page.evaluate(NOW) - at - 2) < 0.05)
    page.click("#play")
    page.wait_for_timeout(1200)
    away = page.evaluate(
        f"{NOW} - 2 - Number(document.querySelector('#strip').getAttribute('aria-valuenow'))"
    )
    assert abs(away) < 0.25
    page.click("#play")
    assert page.evaluate("document.querySelector('.picture video').paused")
    bodies = sum(len(r.post_data_buffer or b"") for r in sent)
    print(f"footage_bytes_sent_to_server == {bodies}")
    assert bodies == 0
    assert path.read_bytes() == before
    page.click("#footage")
    wait(page, lambda: not purple(page))
    assert page.locator(".picture video").count() == 0


def test_a_file_the_browser_cannot_show_says_so(
    window: tuple[Page, server.Server, Path],  # noqa: F811
    tmp_path: Path,
) -> None:
    page, _, _ = window
    (tmp_path / "mine.mov").write_bytes(b"not a video")
    page.set_input_files("#footage-file", tmp_path / "mine.mov")
    page.wait_for_selector("#notice:has-text('mine.mov')")
    assert page.locator(".picture video").count() == 0
    assert page.get_attribute("#footage", "aria-pressed") == "false"
