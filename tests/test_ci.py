"""CI keeps the pinned Google Fonts cached, so walkthrough tests never need the network."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_ci_caches_the_font_dir_keyed_on_the_lock() -> None:
    steps = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())["jobs"]
    steps = steps["check"]["steps"]
    cache = [s for s in steps if str(s.get("uses", "")).startswith("actions/cache@")]
    assert len(cache) == 1
    sha = cache[0]["uses"].split("@", 1)[1]
    assert len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)
    assert cache[0]["with"]["path"] == "~/.cache/reelspec/fonts"
    assert "hashFiles('**/reelspec.fonts.lock')" in cache[0]["with"]["key"]
    names = [s.get("name") or s.get("uses") for s in steps]
    assert names.index(cache[0].get("name") or cache[0]["uses"]) < names.index("Tests")
