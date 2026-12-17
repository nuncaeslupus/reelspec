"""Registry anim seconds stay in step with the page: >= its `anims`, at most 0.5 s above."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image

from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.templates import TEMPLATES

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120">'
    '<rect width="200" height="120"/></svg>'
)
BOARD = (
    '{"columns": ["todo", "done"], "steps": ["start", "ship"],'
    ' "cards": [{"id": "T1", "title": "Write spec", "stages": ["todo", "done"]}]}'
)


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("anim-assets")
    for name in ("out.svg", "a.svg"):
        (d / name).write_text(SVG)
    for name in ("b.png", "shot.png", "before.png", "after.png"):
        Image.new("RGB", (160, 100), "#2255cc").save(d / name)
    (d / "board.json").write_text(BOARD)
    return d


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_registry_anim_matches_page_anims(name: str, session: Session, base: Path) -> None:
    raw = {"version": 1, "title": name, "scenes": [{name: TEMPLATES[name].example}]}
    res = resolve(raw, base)
    assert res.ok, res.findings
    (page_anim,) = session.anims(res.board)
    registry = TEMPLATES[name].anim
    assert page_anim <= registry <= page_anim + 0.5, (
        f"{name}: page {page_anim}, registry {registry}"
    )
