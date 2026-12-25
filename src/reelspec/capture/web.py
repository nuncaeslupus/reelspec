"""`reelspec capture web steps.yaml -o shots/`: Playwright steps -> PNGs plus box files.

    url: http://localhost:3000        # the user's URL (http, https or file)
    size: [1280, 800]
    scale: 2                          # PNG px per page px, 1 to 3 (default 1); boxes stay page px
    steps:
      - {goto: /}                     # relative to url, or an absolute URL on its origin
      - {click: "#new"}
      - {type: "#title", text: "{{env:REELSPEC_TITLE}}"}   # only REELSPEC_* env
      - {wait: 300}                   # ms, or a selector to wait for
      - {shot: home, boxes: {composer: "#composer"}}

Steps hold no secrets and reach no other host: `goto` stays on the user's origin (a `file:`
url stays in its folder), and no frame of the page can navigate anywhere else; a `file:`
page loads nothing from outside its folder.
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

import yaml
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Route, sync_playwright

from reelspec.runtime import BrowserMissing, launch

VERBS = ("goto", "click", "type", "wait", "shot")
DEFAULT_SIZE = (1280, 800)
TIMEOUT_MS = 30_000
_ENV = re.compile(r"\{\{\s*env:([A-Za-z0-9_]+)\s*\}\}")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


class StepsError(Exception):
    """steps.yaml is invalid, or a step failed in the page (exit 2)."""


@dataclass(frozen=True)
class Step:
    verb: str
    arg: str | int  # goto: absolute URL; click/type: selector; wait: ms or selector; shot: name
    text: str = ""  # type: the text, env already filled
    boxes: dict[str, str] = field(default_factory=dict)  # shot: name -> selector


@dataclass(frozen=True)
class Steps:
    url: str
    size: tuple[int, int]
    steps: list[Step]
    scale: int = 1

    def allowed(self, url: str) -> bool:
        """True for a URL on the user's origin (a `file:` url: inside its folder)."""
        base, other = urlsplit(self.url), urlsplit(url)
        if (other.scheme, other.netloc) != (base.scheme, base.netloc):
            return False
        if base.scheme != "file":
            return True
        folder = os.path.normpath(unquote(base.path.rsplit("/", 1)[0]))
        target = os.path.normpath(unquote(other.path))
        return target == folder or target.startswith(folder.rstrip("/") + "/")


def permits(steps: Steps, url: str, *, navigation: bool, top: bool) -> bool:
    """May the page load `url`? Navigations (any frame) stay on the steps' origin or folder,
    and a `file:` page loads nothing else but data:, about: and blob: resources."""
    scheme = urlsplit(url).scheme
    if scheme == "about":
        return True
    if scheme in ("data", "blob"):
        return not (navigation and top)
    if navigation or urlsplit(steps.url).scheme == "file":
        return steps.allowed(url)
    return True


def _fill_env(text: str, where: str) -> str:
    def value(m: re.Match[str]) -> str:
        name = m.group(1)
        if not name.startswith("REELSPEC_"):
            raise StepsError(f"{where}: {{{{env:{name}}}}} refused; only REELSPEC_* variables")
        if name not in os.environ:
            raise StepsError(f"{where}: environment variable {name} is not set")
        return os.environ[name]

    return _ENV.sub(value, text)


def _selector(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise StepsError(f"{where}: needs a CSS selector string")
    return value


def _step(raw: Any, i: int, steps: Steps) -> Step:
    where = f"steps[{i}]"
    verbs = [k for k in raw if k in VERBS] if isinstance(raw, dict) else []
    if len(verbs) != 1:
        raise StepsError(f"{where}: needs exactly one of {', '.join(VERBS)}")
    verb = verbs[0]
    extra = set(raw) - {
        verb,
        *({"text"} if verb == "type" else {"boxes"} if verb == "shot" else ()),
    }
    if extra:
        raise StepsError(f"{where}: unknown keys {sorted(extra)}")
    value = raw[verb]
    if verb == "goto":
        url = urljoin(steps.url, str(value))
        if not steps.allowed(url):
            raise StepsError(f"{where}: goto {value!r} leaves {steps.url}; refused")
        return Step(verb, url)
    if verb in ("click", "type"):
        text = _fill_env(str(raw.get("text", "")), where) if verb == "type" else ""
        return Step(verb, _selector(value, where), text)
    if verb == "wait":
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return Step(verb, value)
        return Step(verb, _selector(value, where))
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise StepsError(f"{where}: shot name must match {_NAME.pattern}")
    boxes = raw.get("boxes") or {}
    if not isinstance(boxes, dict) or not all(isinstance(k, str) for k in boxes):
        raise StepsError(f"{where}: boxes must map names to selectors")
    return Step(
        verb, value, boxes={k: _selector(v, f"{where}.boxes.{k}") for k, v in boxes.items()}
    )


def load_steps(path: Path) -> Steps:
    """Parse and validate steps.yaml; `env` is filled here, so a refused name fails early."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise StepsError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise StepsError(f"{path}: expected a mapping with url and steps")
    url = data.get("url")
    if not isinstance(url, str) or urlsplit(url).scheme not in ("http", "https", "file"):
        raise StepsError(f"{path}: url must be an http, https or file URL")
    size = data.get("size", list(DEFAULT_SIZE))
    if not (isinstance(size, list) and len(size) == 2 and all(isinstance(n, int) for n in size)):
        raise StepsError(f"{path}: size must be [width, height]")
    if min(size) < 1:
        raise StepsError(f"{path}: size must be positive")
    scale = data.get("scale", 1)
    if scale not in (1, 2, 3) or isinstance(scale, bool):
        raise StepsError(f"{path}: scale must be 1, 2 or 3")
    raw = data.get("steps")
    if not isinstance(raw, list) or not raw:
        raise StepsError(f"{path}: steps must be a non-empty list")
    steps = Steps(url, (size[0], size[1]), [], int(scale))
    steps.steps.extend(_step(r, i, steps) for i, r in enumerate(raw))
    return steps


def capture_web(steps: Steps, out: Path, *, timeout_ms: int = TIMEOUT_MS) -> list[Path]:
    """Run the steps in Chromium; each `shot` writes `<name>.png` and `<name>.boxes.json`."""

    def guard(route: Route) -> None:
        req = route.request
        nav, top = req.is_navigation_request(), req.frame.parent_frame is None
        if permits(steps, req.url, navigation=nav, top=top):
            route.continue_()
        else:
            route.abort("blockedbyclient")

    written: list[Path] = []
    width, height = steps.size
    with sync_playwright() as pw:
        try:
            browser = launch(pw)
        except (PlaywrightError, BrowserMissing) as exc:
            raise StepsError(f"browser launch: {str(exc).splitlines()[0]}") from exc
        try:
            context = browser.new_context(
                viewport={"width": width, "height": height}, device_scale_factor=steps.scale
            )
            context.route("**/*", guard)
            page = context.new_page()
            page.set_default_timeout(timeout_ms)
            try:
                page.goto(steps.url)
            except PlaywrightError as exc:
                raise StepsError(f"url {steps.url}: {str(exc).splitlines()[0]}") from exc
            for i, step in enumerate(steps.steps):
                try:
                    written += _run(page, step, out, steps.size)
                except PlaywrightError as exc:
                    first = str(exc).splitlines()[0]
                    raise StepsError(f"steps[{i}] {step.verb} {step.arg}: {first}") from exc
        finally:
            browser.close()
    return written


def _run(page: Page, step: Step, out: Path, size: tuple[int, int]) -> list[Path]:
    if isinstance(step.arg, int):  # wait: ms
        page.wait_for_timeout(step.arg)
    elif step.verb == "goto":
        page.goto(step.arg)
    elif step.verb == "click":
        page.click(step.arg)
    elif step.verb == "type":
        page.fill(step.arg, step.text)
    elif step.verb == "wait":
        page.wait_for_selector(step.arg, state="visible")
    else:
        boxes: dict[str, list[int]] = {}
        for name, selector in step.boxes.items():
            found = page.locator(selector).first
            try:
                found.wait_for(state="visible")
                box = found.bounding_box()
            except PlaywrightError as exc:
                raise StepsError(f"shot {step.arg}: box {name}: {selector} not found") from exc
            if box is None:
                raise StepsError(f"shot {step.arg}: {selector} has no box")
            boxes[name] = [round(box[k]) for k in ("x", "y", "width", "height")]
        out.mkdir(parents=True, exist_ok=True)
        png = out / f"{step.arg}.png"
        page.screenshot(path=str(png))
        doc = {"size": list(size), "boxes": boxes}
        (out / f"{step.arg}.boxes.json").write_text(json.dumps(doc, indent=2) + "\n")
        return [png]
    return []
