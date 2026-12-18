"""`reelspec capture web`: steps.yaml -> screenshots plus element boxes (spec section 5, R11)."""

import json
from pathlib import Path

import pytest
from PIL import Image

from reelspec.capture.web import StepsError, capture_web, load_steps
from reelspec.cli import main

FIXTURE = Path(__file__).parent / "fixtures" / "capture"
# The fixture page's element rectangles, [x, y, w, h] in CSS px (see page.html).
KNOWN = {
    "new": [40, 30, 120, 40],
    "title": [200, 30, 300, 40],
    "composer": [100, 150, 400, 120],
    "send": [520, 300, 80, 32],
}
COLOURS = {
    "new": (255, 0, 0),
    "title": (0, 255, 0),
    "composer": (0, 0, 255),
    "send": (255, 0, 255),
}


def _rgb(image: Image.Image, x: int, y: int) -> tuple[int, int, int]:
    pixel = image.getpixel((x, y))
    assert isinstance(pixel, tuple)
    return (pixel[0], pixel[1], pixel[2])


def _steps(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "steps.yaml"
    path.write_text(f"url: {FIXTURE.as_uri()}/\nsize: [800, 500]\n{body}", encoding="utf-8")
    return path


def test_capture_web_fixture_boxes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REELSPEC_TITLE", "Hello")
    steps = _steps(
        tmp_path,
        "steps:\n"
        "  - {goto: page.html}\n"
        "  - {shot: before, boxes: {new: '#new', title: '#title'}}\n"
        "  - {click: '#new'}\n"
        "  - {type: '#title', text: '{{env:REELSPEC_TITLE}} there'}\n"
        "  - {wait: 50}\n"
        "  - {wait: '#composer.open'}\n"
        "  - {wait: '#echo'}\n"
        "  - {shot: home, boxes: {new: '#new', title: '#title', composer: '#composer',"
        " send: 'button[type=submit]'}}\n",
    )
    assert load_steps(steps).steps[3].text == "Hello there"
    out = tmp_path / "shots"
    assert main(["capture", "web", str(steps), "-o", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "before.boxes.json",
        "before.png",
        "home.boxes.json",
        "home.png",
    ]
    error = 0.0
    for shot in ("before", "home"):
        data = json.loads((out / f"{shot}.boxes.json").read_text())
        image = Image.open(out / f"{shot}.png").convert("RGB")
        assert data["size"] == [800, 500] == list(image.size)
        for name, box in data["boxes"].items():
            error = max(error, *(abs(a - b) for a, b in zip(box, KNOWN[name], strict=True)))
            x, y, w, h = box
            assert _rgb(image, x + w // 2, y + h // 2) == COLOURS[name], (shot, name)
    print(f"capture_box_error_px == {error}")
    assert error <= 1
    assert set(json.loads((out / "before.boxes.json").read_text())["boxes"]) == {"new", "title"}
    # the click opened the composer (and `wait: '#echo'` passed: the typed text reached the page)
    home = Image.open(out / "home.png").convert("RGB")
    assert _rgb(home, 300, 210) == COLOURS["composer"]
    assert _rgb(Image.open(out / "before.png").convert("RGB"), 300, 210) == (255,) * 3


def test_steps_refuse_other_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    steps = _steps(tmp_path, "steps:\n  - {type: '#title', text: '{{env:GITHUB_TOKEN}}'}\n")
    with pytest.raises(StepsError, match="REELSPEC_"):
        load_steps(steps)
    assert main(["capture", "web", str(steps), "-o", str(tmp_path / "o")]) == 2
    assert not (tmp_path / "o").exists()


def test_steps_unset_reelspec_env_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("REELSPEC_NOPE", raising=False)
    steps = _steps(tmp_path, "steps:\n  - {type: '#title', text: '{{env:REELSPEC_NOPE}}'}\n")
    with pytest.raises(StepsError, match="REELSPEC_NOPE"):
        load_steps(steps)


@pytest.mark.parametrize(
    "body",
    [
        "steps:\n  - {goto: 'https://example.com/'}\n",
        "steps:\n  - {goto: '//example.com/x'}\n",
        "steps:\n  - {goto: 'file:///etc/passwd'}\n",
        "steps:\n  - {goto: '../../secret.html'}\n",
        "steps:\n  - {fly: '#x'}\n",
        "steps:\n  - {shot: '../escape'}\n",
        "steps:\n  - {click: '#a', type: '#b'}\n",
        "steps: []\n",
    ],
)
def test_steps_refuse_bad_steps(tmp_path: Path, body: str) -> None:
    with pytest.raises(StepsError):
        load_steps(_steps(tmp_path, body))


def test_steps_url_must_be_http_or_file(tmp_path: Path) -> None:
    path = tmp_path / "steps.yaml"
    path.write_text("url: javascript:alert(1)\nsteps:\n  - {shot: a}\n", encoding="utf-8")
    with pytest.raises(StepsError, match="url"):
        load_steps(path)


def test_same_origin_goto_is_allowed(tmp_path: Path) -> None:
    path = tmp_path / "steps.yaml"
    path.write_text(
        "url: http://localhost:3000/app/\n"
        "steps:\n  - {goto: /}\n  - {goto: 'http://localhost:3000/x?y=1'}\n  - {shot: a}\n",
        encoding="utf-8",
    )
    steps = load_steps(path)
    assert [s.arg for s in steps.steps[:2]] == [
        "http://localhost:3000/",
        "http://localhost:3000/x?y=1",
    ]
    assert steps.size == (1280, 800)


def test_missing_selector_exits_2(tmp_path: Path) -> None:
    steps = _steps(
        tmp_path, "steps:\n  - {goto: page.html}\n  - {shot: a, boxes: {x: '#missing'}}\n"
    )
    with pytest.raises(StepsError, match="#missing"):
        capture_web(load_steps(steps), tmp_path / "o", timeout_ms=1000)
