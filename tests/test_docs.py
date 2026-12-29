import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

import reelspec
from reelspec import brand_import, render
from reelspec.backgrounds import BACKGROUNDS
from reelspec.canvas import registry_names
from reelspec.cli import GUIDES, build_parser, describe_any, main
from reelspec.fonts import FontMode
from reelspec.layouts import LAYOUTS
from reelspec.presets import load_presets
from reelspec.styles import MOTION_PROFILES, SURFACES
from reelspec.templates import TEMPLATES, TRANSITIONS

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "reelspec" / "SKILL.md"
LLMS = ROOT / "llms.txt"
REFERENCES = SKILL.parent / "references"
AGENTS = ROOT / "AGENTS.md"
README = ROOT / "README.md"
CODES = [
    "E-SCHEMA",
    "E-VERSION",
    "E-ASSET",
    "E-VAR",
    "E-TARGET",
    "E-OVERFLOW",
    "E-FONT-MIN",
    "E-SAFE-AREA",
    "E-LENGTH",
    "E-SIZE-BUDGET",
    "E-RUNTIME",
    "W-READING-TIME",
]
V02_CODES = [
    "E-ELEMENT",
    "E-DUP-ID",
    "E-ACTION",
    "E-TIMELINE",
    "E-SKIN",
    "E-THEME",
    "E-FONT",
    "W-FONT-UNEMBEDDED",
    "W-MOTION-FAST",
    "W-MOTION-CUTS",
    "W-CONTRAST",
    "E-QR-OVERFLOW",
    "E-MASK",
]
CANVAS_PRESETS = ["steps", "features", "device", "quote"]
# v0.4 (spec section 5, "v0.4 contracts"): verbs, options and board keys an agent writes
V04_NAMES = [
    "reelspec capture web",
    "reelspec capture android",
    "reelspec capture ios",
    "reelspec capture desktop",
    "--window",
    "reelspec frame",
    "--skin",
    "trim: auto",
    "box:",
    "reelspec brand import",
    "reelspec brand template",
    "brand-logo",
    "E-BRAND-LOCK",
    "I-BRAND-MAP",
    "`width`",
    "`height`",
    "`scale`",
]
V04_EXAMPLES = ["examples/brand/board.yaml", "examples/capture/board.yaml"]
# v0.5 (spec section 5, "v0.5 contracts"): names and options an agent writes for explainers
V05_NAMES = [
    "`connector`", "`along`", "`stagger`", "`flow`", "`reveal: grow`", "`chart`",
    "`reveal: sweep", "`animate`", "`wipe-in`", "`group`", "`marquee`", "`person`",
    "`waveform`", "`ripple`", "`morph`", "`table`", "`stepper`", "`search`", "`E-LAYOUT`",
    "`fill: shimmer`", "`fill: none`", "`dash",
]  # fmt: skip
V05_EXAMPLES = [
    "examples/explainers/flow.yaml",
    "examples/explainers/chart.yaml",
    "examples/explainers/market.yaml",
    "examples/explainers/traffic.yaml",
    "examples/explainers/farm.yaml",
    "examples/explainers/forecast.yaml",
    "examples/explainers/solids.yaml",
    "examples/explainers/call.yaml",
    "examples/explainers/formula.yaml",
    "examples/explainers/text-effects.yaml",
    "examples/explainers/timing.yaml",
    "examples/explainers/charts.yaml",
    "examples/explainers/diagram-pieces.yaml",
    "examples/explainers/line-width.yaml",
    "examples/explainers/directions.yaml",
    "examples/explainers/text-settings.yaml",
    "examples/explainers/shapes.yaml",
    "examples/explainers/masks.yaml",
    "examples/explainers/effects.yaml",
    "examples/explainers/depth.yaml",
    "examples/explainers/colours.yaml",
    "examples/explainers/maps.yaml",
    "examples/explainers/characters.yaml",
    "examples/explainers/figures.yaml",
    "examples/explainers/text-units.yaml",
    "examples/explainers/creator-blocks.yaml",
]
# What an agent reads before it starts, and per topic after that. Lines alone let it grow: at 400
# lines the skill went from 37 to 42 KB. A part that needs more room moves to a reference.
SKILL_MAX_BYTES = 9_000
REFERENCE_MAX_BYTES = 10_000
README_BOARD = ROOT / "examples" / "readme" / "board.yaml"
README_MANIFEST = ROOT / "examples" / "readme" / "manifest.json"
README_SOURCES = ROOT / "examples" / "readme" / "sources.sha256"


def _text(doc: Path) -> str:
    """`doc`, and for the skill its references too: what an agent can reach from it."""
    if doc != SKILL:
        return doc.read_text()
    return "\n".join(p.read_text() for p in [SKILL, *sorted(REFERENCES.glob("*.md"))])


def _strings(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for v in node.values():
            yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)
    elif isinstance(node, str):
        yield node


def readme_sources_hash(board: Path) -> str:
    """sha256 of `board` and every file in its folder that it names (a `box:` target adds the
    image and its `.boxes.json`), without reelspec's version: what the README GIF shows."""
    base = board.parent
    files = {board}
    for s in _strings(yaml.safe_load(board.read_text())):
        ref = s.removeprefix("box:").split("#")[0]
        if ref and (base / ref).is_file():
            files.add(base / ref)
            if s.startswith("box:"):
                files.add((base / ref).with_suffix(".boxes.json"))
    digest = hashlib.sha256()
    for f in sorted(files):
        digest.update(f.relative_to(base).as_posix().encode() + b"\0" + f.read_bytes())
    return digest.hexdigest()


def _style_names() -> list[str]:
    """v0.3 style names an agent writes: bg types, transitions, motion profiles, surfaces,
    layout variants."""
    layouts = sorted({v for variants in LAYOUTS.values() for v in variants})
    return [*BACKGROUNDS, *TRANSITIONS, *MOTION_PROFILES, *SURFACES, *layouts]


def _finding_codes() -> list[str]:
    """Every finding code the Python source can emit."""
    src = ROOT / "src" / "reelspec"
    code = "\n".join(p.read_text() for p in src.glob("**/*.py"))
    return sorted(set(re.findall(r'"([EWI]-[A-Z0-9-]+)"', code)))


def _describes(name: str) -> bool:
    """`reelspec describe <name>` answers with a doc line, without raising."""
    info = describe_any(name)
    return info is not None and ("doc" in info or "data" in info)


def _verbs() -> list[str]:
    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return list(sub.choices)


def test_skill_mentions_every_cli_verb() -> None:
    verbs = _verbs()
    assert len(verbs) >= 8
    for doc in (SKILL, LLMS):
        text = _text(doc)
        missing = [v for v in verbs if f"reelspec {v}" not in text]
        assert missing == [], f"{doc.name} lacks {missing}"


def test_skill_frontmatter_templates_and_codes() -> None:
    text = _text(SKILL)
    front = re.match(r"---\nname: reelspec\ndescription: (.+)\n---\n", text)
    assert front and len(front.group(1)) <= 1024
    assert all(f"`{name}`" in text for name in TEMPLATES)
    assert all(code in text for code in CODES)
    assert all(f"`{name}`" in text for name in load_presets())


def test_agents_and_llms_point_at_real_files() -> None:
    assert "python -m reelspec.templates" in AGENTS.read_text()
    llms = LLMS.read_text()
    assert llms.startswith("# reelspec\n\n> ")
    for link in re.findall(r"\]\(([^)]+)\)", llms):
        if not link.startswith("http"):
            assert (ROOT / link).exists(), link


def test_docs_name_every_registered_name() -> None:
    names = [n for kind in registry_names().values() for n in kind] + _style_names()
    skill = _text(SKILL)
    missing = [f"{doc.name}: {n}" for doc in (SKILL, LLMS) for n in names
               if f"`{n}`" not in _text(doc)]  # fmt: skip
    missing += [f"SKILL.md: {c}" for c in [*V02_CODES, *_finding_codes()] if f"`{c}`" not in skill]
    missing += [f"{doc.name}: {n}" for doc in (SKILL, LLMS, AGENTS, README) for n in V04_NAMES
                if n not in _text(doc)]  # fmt: skip
    missing += [f"{doc.name}: {e}" for doc in (LLMS, AGENTS, README) for e in V04_EXAMPLES
                if e not in _text(doc)]  # fmt: skip
    missing += [f"{doc.name}: {n}" for doc in (SKILL, LLMS) for n in V05_NAMES
                if n not in _text(doc)]  # fmt: skip
    missing += [f"{doc.name}: {e}" for doc in (SKILL, LLMS, README) for e in V05_EXAMPLES
                if e not in _text(doc)]  # fmt: skip
    registered = [n for kind in registry_names().values() for n in kind]
    missing += [f"describe: {n}" for n in registered if not _describes(n)]
    print(f"docs_names_missing == {len(missing)}")
    assert missing == []
    assert all(flag in skill for flag in ("--kind", "--info", "--offline"))
    agents = AGENTS.read_text()
    # Python modules by file name (their package's row names the folder), page code by path.
    code = [p.name for p in sorted((ROOT / "src" / "reelspec").glob("**/*.py"))]
    code += [p.relative_to(ROOT).as_posix() for p in sorted(ROOT.glob("runtime/*/*.js"))]
    skip = ("__init__.py", "runtime/templates/")
    missing = [c for c in code if not c.startswith(skip) and c not in agents]
    assert missing == [], f"AGENTS.md lacks {missing}"
    for doc in (AGENTS, LLMS):
        text = _text(doc)
        assert all(f"`{n}`" in text for n in CANVAS_PRESETS), doc.name
    assert "examples/walkthrough.yaml" in LLMS.read_text()


def test_docs_name_update_fonts_and_v02_readme() -> None:
    for doc in (SKILL, LLMS):
        text = _text(doc)
        assert "--offline" in text and "--update-fonts" in text, doc.name
    readme = (ROOT / "README.md").read_text()
    assert "## v0.2" in readme
    assert "reelspec example walkthrough" in readme and "scenes --kind" in readme
    scene_types = readme.split("## Scene types", 1)[1].split("\n## ", 1)[0]
    assert all(f"`{n}`" in scene_types for n in CANVAS_PRESETS)


V03_EXAMPLES = ["live-stars.yaml", "batch/board.yaml", "i18n/board.yaml", "styles/*.yaml"]


def test_v03_examples_check_clean() -> None:
    boards = [p for pattern in V03_EXAMPLES for p in sorted((ROOT / "examples").glob(pattern))]
    assert len([p for p in boards if p.parent.name == "styles"]) >= 8
    assert (ROOT / "examples" / "batch" / "rows.csv").is_file()
    locales = sorted(p.stem for p in (ROOT / "examples" / "i18n" / "i18n").glob("*.yaml"))
    assert locales == ["ar", "en", "es", "ja"]
    dirty = {}
    for board in boards:
        # offline, the live board's `gh:stars` takes its fallback: no network in tests
        mode: FontMode = "offline" if board.name == "live-stars.yaml" else "online"
        found = [f for f in render.check(board, font_mode=mode).findings if f.severity != "info"]
        if found:
            name = board.relative_to(ROOT).as_posix()
            dirty[name] = [(f.code, f.pointer, f.locale) for f in found]
    assert dirty == {}


def test_v04_examples_check_clean() -> None:
    """The brand kit (imported from acme.css, then given its brand block) and the capture
    example (a page captured to shots/ with boxes, pointed at by `box:`) check clean,
    as does the README GIF's board."""
    theme = yaml.safe_load((ROOT / "examples" / "brand" / "themes" / "acme.yaml").read_text())
    imported, _ = brand_import.import_file(ROOT / "examples" / "brand" / "acme.css")
    assert theme["palette"] == imported["palette"] and theme["fonts"] == imported["fonts"]
    assert set(theme["brand"]["lock"]) >= {"palette", "fonts", "logo"}
    shots = ROOT / "examples" / "capture" / "shots"
    boxes = json.loads((shots / "home.boxes.json").read_text())["boxes"]
    capture = (ROOT / "examples" / "capture" / "board.yaml").read_text()
    assert set(re.findall(r"box:shots/home\.png#([\w-]+)", capture)) <= set(boxes)
    assert "box:" in capture
    dirty = {}
    for board in [*(ROOT / e for e in V04_EXAMPLES), README_BOARD]:
        found = [f for f in render.check(board).findings if f.severity != "info"]
        if found:
            dirty[board.relative_to(ROOT).as_posix()] = [(f.code, f.pointer) for f in found]
    assert dirty == {}


def test_readme_sources_hash_ignores_version_and_tracks_assets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The README GIF's freshness hash covers the board and every file it references, and not
    reelspec's version: a release does not force a GIF rebuild, a new image does."""
    board = tmp_path / "readme" / "board.yaml"
    shutil.copytree(README_BOARD.parent, board.parent)
    before = readme_sources_hash(board)
    monkeypatch.setattr(reelspec, "__version__", "99.0.0")
    assert readme_sources_hash(board) == before
    (board.parent / "themes" / "neon.png").write_bytes(b"changed")
    assert readme_sources_hash(board) != before


def test_readme_gif_is_built_by_build_within_budget() -> None:
    """The GIF is the one `reelspec build` wrote for the README board, and `sources.sha256`
    matches the board and the files it names (not reelspec's version, so a release needs no
    rebuild), within the readme-gif budget."""
    gif = "examples/readme/board.gif"
    entry = json.loads(README_MANIFEST.read_text())["boards"]["examples/readme/board.yaml"]
    assert entry["outputs"] == [gif]
    digest = readme_sources_hash(README_BOARD)
    assert README_SOURCES.read_text().strip() == digest, (
        "stale README GIF: the board or a file it names changed. From the repo root run "
        "`uv run reelspec build examples/readme/board.yaml --format gif "
        f"--manifest examples/readme/manifest.json`, then `echo {digest} > "
        "examples/readme/sources.sha256`, and commit all three"
    )
    size = (ROOT / gif).stat().st_size
    print(f"readme_gif_bytes == {size}")
    assert size <= load_presets()["readme-gif"].budget_bytes


def test_readme_shows_the_video_as_its_board_is_now() -> None:
    """README.md opens with examples/everything, and its outputs were made from the board beside
    them, whose own text is what its `code.html` shows. 10 MB is the most GitHub shows inline."""
    here = ROOT / "examples" / "everything"
    raw = "https://raw.githubusercontent.com/nuncaeslupus/reelspec/main"  # PyPI needs full URLs
    assert f"]({raw}/examples/everything/everything.webp)" in README.read_text()
    now = readme_sources_hash(here / "board.yaml") + "\n"
    assert (here / "sources.sha256").read_text() == now, (
        "stale video: the board or a file it names changed. Follow examples/everything/README.md, "
        f"write this line to its sources.sha256 and commit all of it:\n{now}"
    )
    spec = importlib.util.spec_from_file_location("everything_code", here / "code.py")
    assert spec and spec.loader
    code = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(code)
    page = code.page((here / "board.yaml").read_text())
    assert (here / "code.html").read_text() == page, "stale code.html: run code.py beside it"
    for name in ("everything.webp", "everything.mp4"):
        assert (here / name).stat().st_size <= 10_000_000


def test_docs_count_of_diagram_kinds() -> None:
    """Every place that says how many kinds of diagram there are says what drawspec has now."""
    pytest.importorskip("drawspec")
    from reelspec.drawspec_kinds import kinds

    board = yaml.safe_load((ROOT / "examples" / "everything" / "board.yaml").read_text())
    told = {"README video": board["vars"]["diagrams"]["value"]}
    for doc in (LLMS, SKILL.parent / "references" / "diagrams.md"):
        told[doc.name] = int(re.findall(r"(\d+) kinds", doc.read_text())[0])
    assert told == dict.fromkeys(told, len(kinds()))


def _choices(verb: str) -> list[str]:
    """The choices of `verb`'s first positional argument (`new` kinds, `options` parts)."""
    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return next(list(a.choices) for a in sub.choices[verb]._actions if a.choices)


def test_docs_every_new_command_named() -> None:
    """v0.6 (spec section 5, "v0.6 contracts"): every look verb, `new` kind, part, dial,
    finding code and MCP tool is named where an agent or a person looks for it, and the
    skill carries the rules that make an agent offer the knobs (tuning menu, the "I don't
    like it" loop, brand colours before a palette, a plugin how-to)."""
    from reelspec.catalog import LOOK_PARTS
    from reelspec.look import DIAL_MAP
    from reelspec.mcp_server import TOOLS

    verbs = ["reelspec palette from", "reelspec options", "reelspec tune", "reelspec new",
             "reelspec looks", "reelspec mcp"]  # fmt: skip
    names = [*verbs, "reelspec.toml", "`reelspec_plugin(api)`", "`styles:`", "`class:`",
             "`variant:`", "`I-LOOK`", "`I-SHADOW`", "`E-PLUGIN`", "`E-STYLE`", "`E-PALETTE`",
             "`E-PART`"]  # fmt: skip
    names += [f"`{k}`" for k in [*_choices("new"), *LOOK_PARTS, *DIAL_MAP]]
    missing = [f"{doc.name}: {n}" for doc in (SKILL, LLMS) for n in names
               if n not in _text(doc)]  # fmt: skip
    missing += [f"README.md: {v}" for v in verbs if v not in README.read_text()]
    tools = [f"`{t.__name__}`" for t, *_ in TOOLS]
    missing += [f"{doc.name}: {t}" for doc in (LLMS, AGENTS) for t in tools
                if t not in _text(doc)]  # fmt: skip
    skill = _text(SKILL)
    rules = [
        "**Brand colours first.**",
        "**Tuning menu.**",
        '**"I don\'t like it"**',
        "### Own parts and plugins",
    ]
    missing += [f"SKILL.md: {r}" for r in rules if r not in skill]
    print(f"docs_v06_names_missing == {len(missing)}")
    assert missing == []
    # Each AGENTS.md row is one file's place: no file twice in the Path column.
    rows = [r.split("|")[1] for r in AGENTS.read_text().splitlines() if r.startswith("| `")]
    assert len(rows) == len(set(rows)), "AGENTS.md repeats a row"
    findings = (REFERENCES / "findings.md").read_text()
    codes = [r.split("|")[1] for r in findings.splitlines() if r.startswith("| `") and "-" in r]
    assert len(codes) == len(set(codes)), "findings.md repeats a row"
    # v0.7 (spec section 5, "v0.7 contracts" > Discovery and docs): the presentations loop
    # and its rules in the skill; the story examples and `check --boxes` where people look.
    v07 = ["## Presentations", "**containers before `at`**", "**media under `media/`**",
           "**run\n`check --boxes` after the first `check`**", "`reelspec[drawspec]`",
           "`examples/stories/`", "references/project-inputs.md"]  # fmt: skip
    missing = [f"SKILL.md: {r}" for r in v07 if r not in skill]
    missing += [f"{doc.name}: {n}" for doc in (LLMS, AGENTS, README)
                for n in ("examples/stories/", "--boxes", "reelspec[drawspec]")
                if n not in _text(doc)]  # fmt: skip
    missing += ["README.md: ## v0.7"] * ("## v0.7" not in README.read_text())
    ref = SKILL.parent / "references" / "project-inputs.md"
    missing += [] if ref.exists() else [str(ref)]
    print(f"docs_v07_names_missing == {len(missing)}")
    assert missing == []


def test_promo_guide_is_where_agents_look() -> None:
    """An agent finds the promo guide from the skill, its index, llms.txt, the README and the
    MCP server's introduction; the README's opening describes the released tool."""
    from reelspec.mcp_server import INSTRUCTIONS

    guide = "references/promo-guide.md"
    assert (SKILL.parent / guide).exists()
    for doc in (SKILL, LLMS, README):
        assert guide in _text(doc), doc.name
    assert "`promo-guide.md`" in (SKILL.parent / "references" / "_index.md").read_text()
    assert "`guide:promo`" in INSTRUCTIONS and GUIDES["promo"] == guide  # a call, not a download
    readme = README.read_text()
    assert "## Why reelspec" in readme
    assert "in progress" not in readme and "promo.cjs" not in readme


@pytest.mark.parametrize("topic", GUIDES)
def test_guide_prints_the_shipped_skill_files(
    topic: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """An installed reelspec carries the guides: the wheel maps the folder `guide` reads."""
    assert main(["guide", topic]) == 0
    assert capsys.readouterr().out == (SKILL.parent / GUIDES[topic]).read_text()
    wheel = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["hatch"]["build"]
    include = wheel["targets"]["wheel"]["force-include"]
    assert include["skills/reelspec"] == "reelspec/skill"


def test_help_and_example_point_to_the_guide(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["example"]) == 0
    out = capsys.readouterr()
    assert "reelspec guide" in out.err and "reelspec guide" not in out.out
    assert "reelspec guide" in build_parser().format_help()
    assert main(["guide"]) == 0
    assert capsys.readouterr().out.startswith("# Promo guide")


def test_the_skill_stays_small() -> None:
    size = len(SKILL.read_bytes())
    print(f"skill_md_bytes == {size}")
    assert size <= SKILL_MAX_BYTES
    long = {
        p.name: n for p in REFERENCES.glob("*.md") if (n := p.stat().st_size) > REFERENCE_MAX_BYTES
    }
    assert long == {}
    index = (REFERENCES / "_index.md").read_text()
    assert [p.name for p in REFERENCES.glob("[!_]*.md") if f"`{p.name}`" not in index] == []


def test_the_skill_links_open() -> None:
    for doc in [SKILL, *REFERENCES.glob("*.md")]:
        for link in re.findall(r"\]\(([^)#]+)\)", doc.read_text()):
            assert link.startswith("http") or (doc.parent / link).is_file(), f"{doc.name}: {link}"


def test_v05_examples_check_clean() -> None:
    """The generic v0.5 explainer boards check clean, info findings included
    (but I-LOOK, which only names the look a `theme` gives)."""
    dirty = {}
    for name in V05_EXAMPLES:
        found = [f for f in render.check(ROOT / name).findings if f.code != "I-LOOK"]
        if found:
            dirty[name] = [(f.code, f.pointer) for f in found]
    assert dirty == {}


def test_the_claude_plugin_is_the_shipped_skill() -> None:
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    assert [(p["name"], p["source"]) for p in market["plugins"]] == [(plugin["name"], "./")]
    assert SKILL.is_relative_to(ROOT / "skills")  # where a plugin's skills are found
    assert f"/plugin install {plugin['name']}@{market['name']}" in README.read_text()


def test_the_styles_guide_shows_a_style_that_loads(tmp_path: Path) -> None:
    from reelspec import kits

    text = (SKILL.parent / "references" / "styles.md").read_text()
    kit = tmp_path / "reelspec" / "kits" / "my-channel" / "kit.yaml"
    kit.parent.mkdir(parents=True)
    kit.write_text(text.split("```yaml\nname:")[1].split("```")[0].join(["name:", ""]))
    assert list(kits.load("my-channel", tmp_path).blocks) == ["boxed-note"]
