"""What a board holds cannot leave the runtime page, nor run script in it."""

import socket
from pathlib import Path
from typing import cast

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Playwright

from reelspec import runtime
from reelspec.resolve import resolve
from reelspec.runtime import PageError, Session

ESCAPES = """([udp, tcp]) => {
  const pc = new RTCPeerConnection({ iceServers: [
    { urls: `stun:127.0.0.1:${udp}` },
    { urls: `turn:127.0.0.1:${tcp}?transport=tcp`, username: 'a', credential: 'b' },
  ] });
  pc.createDataChannel('a');
  pc.createOffer().then((o) => pc.setLocalDescription(o));
}"""


def test_the_page_has_no_way_out_over_webrtc() -> None:
    """Run as the page's own code: the browser itself sends nothing."""
    with (
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp,
        socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp,
        Session((320, 180)) as page,
    ):
        for s in (udp, tcp):
            s.bind(("127.0.0.1", 0))
            s.settimeout(0.2)
        tcp.listen()
        page.page.evaluate(ESCAPES, [udp.getsockname()[1], tcp.getsockname()[1]])
        page.page.wait_for_timeout(1500)
        with pytest.raises(TimeoutError):
            udp.recv(99)
        with pytest.raises(TimeoutError):
            tcp.accept()


@pytest.mark.parametrize("inline", [False, True])
def test_script_in_a_board_never_runs(inline: bool) -> None:
    html = (
        "<img src=x onerror=\"window.ran = 'img'\"><svg onload=\"window.ran = 'svg'\"></svg>"
        "<iframe srcdoc=\"<script>parent.ran = 'frame'</script>\"></iframe>"
        "<iframe src=\"javascript:parent.ran = 'url'\"></iframe><p>drawn</p>"
    )
    board = {
        "version": 1,
        "title": "t",
        "scenes": [{"window": {"items": [{"result": {"html": html}}]}}],
    }
    with Session((320, 180), inline=inline) as page:
        for _ in range(2):  # a fresh page is locked too
            page.load(resolve(board, Path()).board)
            page.seek(1)
            page.page.wait_for_timeout(300)
            assert page.page.evaluate("() => [window.ran ?? null, reelspec.boxes != null]") == [
                None,
                True,
            ]
            assert "drawn" in page.page.inner_text("body")
            page.reset((320, 180))


class _Chromium:
    """Stands in for Playwright: `refuses` is why it does not start with a sandbox."""

    def __init__(self, refuses: str = "") -> None:
        self.refuses, self.asked = refuses, list[bool]()
        self.chromium = self

    def launch(self, chromium_sandbox: bool, **_: object) -> str:
        self.asked.append(chromium_sandbox)
        if chromium_sandbox and self.refuses:
            raise PlaywrightError(self.refuses)
        return "browser"


def test_the_browser_runs_in_its_sandbox_where_it_can(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runtime, "_sandbox", True)
    able, unlucky = _Chromium(), _Chromium("Timeout 30000ms exceeded")
    unable = _Chromium("Chromium sandboxing failed!")
    for pw in (able, able, unlucky, unlucky, unable, unable):
        assert runtime.launch(cast(Playwright, pw)) == cast(object, "browser")
    assert able.asked == [True, True]
    assert unlucky.asked == [True, False, True, False]
    assert unable.asked == [True, False, False]  # refused once, not tried again


def test_a_board_cannot_load_a_page_that_is_not_locked() -> None:
    """A refresh would bring the runtime back without its rule against script."""

    def show(page: Session, html: str) -> None:
        scene = {"window": {"items": [{"result": {"html": html}}]}}
        page.load(resolve({"version": 1, "title": "t", "scenes": [scene]}, Path()).board)
        page.page.wait_for_timeout(300)

    own = runtime.RUNTIME_PREFIX + "index.html"
    with Session((320, 180)) as page:
        for url in ("", f";url={own}", ";url=http://example.com", ";url=file:///etc/hostname"):
            show(page, f"<meta http-equiv=refresh content='0{url}'><p>drawn</p>")
            assert "drawn" in page.page.inner_text("body"), url  # still the same page
            show(page, "<img src=x onerror=\"window.ran = 'img'\">")
            assert page.page.evaluate("() => window.ran ?? null") is None, url
        # an empty page is no request to refuse; the runtime is not in it, so nothing draws
        with pytest.raises(PageError):
            show(page, "<meta http-equiv=refresh content='0;url=about:blank'>")
            show(page, "<p>next</p>")
