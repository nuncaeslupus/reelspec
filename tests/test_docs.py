import argparse
import re
from pathlib import Path

from reelspec.canvas import registry_names
from reelspec.cli import build_parser
from reelspec.presets import load_presets
from reelspec.templates import TEMPLATES

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "reelspec" / "SKILL.md"
LLMS = ROOT / "llms.txt"
AGENTS = ROOT / "AGENTS.md"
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
]
CANVAS_PRESETS = ["steps", "features", "device", "quote"]


def _verbs() -> list[str]:
    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return list(sub.choices)


def test_skill_mentions_every_cli_verb() -> None:
    verbs = _verbs()
    assert len(verbs) >= 8
    for doc in (SKILL, LLMS):
        text = doc.read_text()
        missing = [v for v in verbs if f"reelspec {v}" not in text]
        assert missing == [], f"{doc.name} lacks {missing}"


def test_skill_frontmatter_templates_and_codes() -> None:
    text = SKILL.read_text()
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
    names = [n for kind in registry_names().values() for n in kind]
    for doc in (SKILL, LLMS):
        text = doc.read_text()
        missing = [n for n in names if f"`{n}`" not in text]
        assert missing == [], f"{doc.name} lacks {missing}"
    skill = SKILL.read_text()
    assert [c for c in V02_CODES if f"`{c}`" not in skill] == []
    assert all(flag in skill for flag in ("--kind", "--info", "--offline"))
    agents = AGENTS.read_text()
    # Python modules by file name (their package's row names the folder), page code by path.
    code = [p.name for p in sorted((ROOT / "src" / "reelspec").glob("**/*.py"))]
    code += [p.relative_to(ROOT).as_posix() for p in sorted(ROOT.glob("runtime/*/*.js"))]
    skip = ("__init__.py", "runtime/templates/")
    missing = [c for c in code if not c.startswith(skip) and c not in agents]
    assert missing == [], f"AGENTS.md lacks {missing}"
    for doc in (AGENTS, LLMS):
        text = doc.read_text()
        assert all(f"`{n}`" in text for n in CANVAS_PRESETS), doc.name
    assert "examples/walkthrough.yaml" in LLMS.read_text()


def test_docs_name_update_fonts_and_v02_readme() -> None:
    for doc in (SKILL, LLMS):
        text = doc.read_text()
        assert "--offline" in text and "--update-fonts" in text, doc.name
    readme = (ROOT / "README.md").read_text()
    assert "## v0.2" in readme
    assert "reelspec example walkthrough" in readme and "scenes --kind" in readme
    scene_types = readme.split("## Scene types", 1)[1].split("\n## ", 1)[0]
    assert all(f"`{n}`" in scene_types for n in CANVAS_PRESETS)
