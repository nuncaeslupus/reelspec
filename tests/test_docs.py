import argparse
import re
from pathlib import Path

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
