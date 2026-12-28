#!/usr/bin/env python3
"""audit_showcase.py — is a public repo visibly well built? Offline, stdlib only.

    audit_showcase.py audit    --repo-path . [--json] [--fail-on-gaps]
    audit_showcase.py scaffold --repo-path . [--repo OWNER/REPO] [--description S]
                               [--license ID] [--demo [reelspec|promo]]

`audit` prints one line per check: PASS, GAP (a missing file or signal) or NOTE
(a judgement the script cannot make). `scaffold` writes the missing files from
`assets/` and never overwrites. Security settings are public-ready's job and
description/topics/licence/releases are repo_health.py's; neither is repeated.

Exit: 0 ok, 1 gaps with --fail-on-gaps, 2 usage error.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SHA40 = re.compile(r"^[0-9a-f]{40}$")
USES = re.compile(r"^\s*-?\s*uses:\s*['\"]?([^\s'\"#]+)")
Result = tuple[str, str, str]  # level, check, detail


def first_existing(root: Path, names: list[str]) -> str | None:
    """Return the first of ``names`` (relative to root) that is a file."""
    for n in names:
        if (root / n).is_file():
            return n
    return None


def community(root: Path, stem: str, exts: tuple[str, ...] = (".md", "")) -> str | None:
    """Find a community file the way GitHub does: root, .github/ or docs/."""
    names = [f"{d}{stem}{e}" for d in ("", ".github/", "docs/") for e in exts]
    return first_existing(root, names)


def read(root: Path, rel: str | None) -> str:
    if not rel:
        return ""
    try:
        return (root / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def workflows(root: Path) -> dict[str, str]:
    d = root / ".github" / "workflows"
    out: dict[str, str] = {}
    if d.is_dir():
        for p in sorted(d.iterdir()):
            if p.suffix in (".yml", ".yaml") and p.is_file():
                out[p.name] = p.read_text(encoding="utf-8", errors="replace")
    return out


def action_files(root: Path, wfs: dict[str, str]) -> dict[str, str]:
    files = {f".github/workflows/{k}": v for k, v in wfs.items()}
    d = root / ".github" / "actions"
    if d.is_dir():
        for p in sorted(d.rglob("action.y*ml")):
            files[str(p.relative_to(root))] = p.read_text(encoding="utf-8", errors="replace")
    return files


def unpinned(files: dict[str, str]) -> list[str]:
    bad: list[str] = []
    for name, text in files.items():
        for line in text.splitlines():
            m = USES.match(line)
            if not m:
                continue
            ref = m.group(1)
            if ref.startswith("./") or ref.startswith("docker://"):
                continue
            if "@" not in ref or not SHA40.match(ref.rsplit("@", 1)[1]):
                bad.append(f"{name}: {ref}")
    return bad


DEMO_LINE = re.compile(r"^[ \t]*[\"']?demo[\"']?[ \t]*=[^\n]*$", re.M)
DEMO_VALUE = re.compile(r"=[ \t]*[\"']?([A-Za-z]*)")


def _bare_keys(text: str) -> str:
    """The part of a TOML file above its first table, where bare keys live."""
    m = re.search(r"^[ \t]*\[", text, re.M)
    return text[: m.start()] if m else text


def demo_setting(root: Path) -> str | None:
    """`demo` in arsenal/config.toml: "on", "off", or None when unset or empty."""
    m = DEMO_LINE.search(_bare_keys(read(root, "arsenal/config.toml")))
    v = DEMO_VALUE.search(m.group(0)) if m else None
    if not v or not v.group(1):
        return None
    return "on" if v.group(1).lower() in ("on", "true", "yes") else "off"


def demo_engine(root: Path) -> str | None:
    """Which demo storyboard the repo has: the reelspec board first, promo.cjs the fallback."""
    if (root / "demo/board.yaml").is_file():
        return "demo/board.yaml (reelspec)"
    if (root / "demo/storyboard.json").is_file() and (root / "demo/promo.cjs").is_file():
        return "demo/storyboard.json + demo/promo.cjs"
    return None


def hero_setting(root: Path) -> str | None:
    """`hero` in arsenal/config.toml: "sheet", "off", a repo-relative path, or None."""
    m = re.search(
        r"^[ \t]*[\"']?hero[\"']?[ \t]*=[ \t]*[\"']([^\"'\n]*)",
        _bare_keys(read(root, "arsenal/config.toml")),
        re.M,
    )
    return m.group(1).strip() or None if m else None


def record_setting(root: Path, key: str, value: str) -> None:
    """Set `key = "value"` above the first table of arsenal/config.toml, replacing any line."""
    cfg = root / "arsenal" / "config.toml"
    text = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
    entry = f'{key} = "{value}"'
    line = re.compile(rf"^[ \t]*[\"']?{key}[\"']?[ \t]*=[^\n]*$", re.M)
    head = _bare_keys(text)
    if line.search(head):
        text = line.sub(entry, head, count=1) + text[len(head) :]
    else:
        lines = text.rstrip("\n").split("\n") if text.strip() else []
        at = next((i for i, ln in enumerate(lines) if ln.lstrip().startswith("[")), None)
        if at is None:
            lines.append(entry)
        else:
            lines[at:at] = [entry, ""]
        text = "\n".join(lines) + "\n"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(text, encoding="utf-8")


def record_demo_on(root: Path) -> None:
    record_setting(root, "demo", "on")


README_SECTIONS = (
    (
        "Quick start",
        r"quick ?start|getting started|install(ation)?\b|inicio r[aá]pido|instalaci[oó]n",
    ),
    ("Example", r"examples?\b|ejemplos?\b"),
    (
        "Use with AI agents",
        r"(use|using) (it )?(with|from) (ai )?(agents?|an? (agent|llm))|from an agent"
        r"|uso con agentes",
    ),
    ("How it works", r"how it works|c[oó]mo funciona"),
    ("Why this, not X", r"why\b.*\bnot\b|por qu[eé]"),
)


def readme_order_problem(readme: str) -> str | None:
    """Name the first pair of layout sections that appear out of order, else None."""
    found = []
    for rank, (name, pat) in enumerate(README_SECTIONS):
        m = re.search(rf"^##\s+(?:{pat})", readme, re.I | re.M)
        if m:
            found.append((m.start(), rank, name))
    found.sort()
    for (_, ra, a), (_, rb, b) in itertools.pairwise(found):
        if ra > rb:
            return f"'{a}' comes before '{b}'"
    return None


BADGE_URL = re.compile(r"badge|shields\.io|scorecard|deepwiki|codecov|/workflows/", re.I)


def image_urls(text: str) -> list[str]:
    """Every image in ``text``, Markdown or HTML, badges included."""
    return re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text) + re.findall(
        r"<img[^>]+src=[\"']([^\"']+)", text, re.I
    )


TITLE = re.compile(r"^# [^\n]*|<h1\b.*?</h1>|^\S[^\n]*\n=+[ \t]*$", re.M | re.S | re.I)
IMAGE_REF = re.compile(
    r"\[?!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])(?:\](?:\([^)]*\)|\[[^\]]*\]))?"
    r"|^\[[^\]]+\]:.*$",
    re.M,
)


def readme_opening_problem(readme: str) -> str | None:
    """Say what breaks title, one-line pitch, picture, badges; None when nothing does."""
    text = re.sub(r"<!--.*?-->|^(```|~~~).*?^\1[^\n]*$", "", readme, flags=re.S | re.M)
    title = TITLE.search(text)
    text = text[title.end() :] if title else text
    if section := re.search(r"^## ", text, re.M):
        text = text[: section.start()]
    first: dict[str, int] = {}
    for at, block in enumerate(re.split(r"\n\s*\n", text)):
        urls = image_urls(block)
        if any(not BADGE_URL.search(u) for u in urls):
            first.setdefault("picture", at)
        if any(BADGE_URL.search(u) for u in urls):
            first.setdefault("badges", at)
        # Prose is what is left once images, links around them and tags are gone.
        prose = re.sub(r"<[^>]+>", "", IMAGE_REF.sub("", block))
        if re.search(r"\w", prose):
            first.setdefault("pitch", at)
    if "pitch" not in first:
        return "no one-line pitch under the title"
    order = [k for k in ("pitch", "picture", "badges") if k in first]
    for a, b in itertools.pairwise(order):
        if first[a] > first[b]:
            return f"the {b} come{'s' if b == 'picture' else ''} before the {a}"
    return None


def audit(root: Path) -> list[Result]:
    res: list[Result] = []

    def add(ok: bool, check: str, good: str, gap: str) -> None:
        res.append(("PASS" if ok else "GAP", check, good if ok else gap))

    readme_name = first_existing(root, ["README.md", "README.rst", "README", "readme.md"])
    readme = read(root, readme_name)
    wfs = workflows(root)

    # CI badge: a workflow badge in the README that points at a workflow present.
    badges = re.findall(r"actions/workflows/([^/\s)\"']+)/badge\.svg", readme)
    live = [b for b in badges if b in wfs]
    if live:
        res.append(("PASS", "ci badge", f"README badge for {live[0]}"))
    elif badges:
        res.append(
            ("GAP", "ci badge", f"badge points at {badges[0]}, which is not in .github/workflows")
        )
    else:
        res.append(("GAP", "ci badge", "no actions/workflows/<file>/badge.svg in the README"))

    scorecard = [n for n, t in wfs.items() if "ossf/scorecard-action" in t]
    add(
        bool(scorecard),
        "scorecard workflow",
        scorecard[0] if scorecard else "",
        "no workflow uses ossf/scorecard-action (scaffold writes one)",
    )
    add(
        "api.scorecard.dev" in readme or "securityscorecards.dev" in readme,
        "scorecard badge",
        "in README",
        "no OpenSSF Scorecard badge in the README",
    )
    add(
        bool(re.search(r"https://deepwiki\.com/", readme, re.I))
        and not re.search(r"deepwiki\.com/badge\.svg", readme, re.I),
        "deepwiki badge",
        "in README",
        "no working DeepWiki badge in the README: deepwiki.com/badge.svg does not render"
        " through GitHub's image proxy; use img.shields.io/badge/Ask-DeepWiki-blue linking"
        " to deepwiki.com/OWNER/REPO",
    )
    add(
        any("github/codeql-action" in t for t in wfs.values()),
        "codeql workflow",
        "present",
        "no workflow runs github/codeql-action (Scorecard's SAST check scores 0)",
    )

    # Every repo-keyed badge (image or link) must name this repo, not a sibling's.
    keyed = re.findall(
        r"(?:scorecard\.dev/projects/github\.com|scorecard\.dev/viewer/\?uri=github\.com"
        r"|deepwiki\.com|context7\.com|glama\.ai/mcp/servers|img\.shields\.io/github/[\w-]+"
        r"|github\.com(?=/[\w.-]+/[\w.-]+/actions/workflows/))/([\w.-]+/[\w.-]+)"
        r"/?(actions/workflows/|badges?\b|[)?\s])",
        " ".join(re.findall(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)", readme)) + " ",
    )
    named = [k for k, tail in keyed if not k.endswith((".svg", ".png"))]
    own = git_remote_repo(root) or (max(set(named), key=named.count) if named else None)
    wrong = sorted({k for k in named if own and k.lower() != own.lower()})
    add(
        not wrong,
        "badge targets",
        f"every repo-keyed badge names {own}" if own else "no repo-keyed badges",
        f"badge names {', '.join(wrong)} instead of {own}",
    )
    add(
        "securityscorecards.dev" not in readme,
        "scorecard domain",
        "api.scorecard.dev",
        "README uses the retired securityscorecards.dev domain; use api.scorecard.dev and"
        " scorecard.dev/viewer",
    )
    no_top = [n for n, t in wfs.items() if not re.search(r"^permissions:", t, re.M)]
    top_write = [
        n
        for n, t in wfs.items()
        if re.search(
            r"^permissions:\s*write-all|^permissions:\s*\n(?:  .*\n)*?  [\w-]+: write", t, re.M
        )
    ]
    add(
        not (no_top or top_write),
        "token permissions",
        "every workflow sets read-only top-level permissions",
        f"top-level permissions missing in {no_top[:3]} or write in {top_write[:3]};"
        " set `permissions: {}` and grant writes per job",
    )
    fuzz = re.compile(
        r"^import atheris|from ['\"](fast-check|@fast-check/\w+)['\"]"
        r"|func\s+Fuzz\w+\s*\(\w+\s+\*testing\.F\)|LLVMFuzzerTestOneInput",
        re.M,
    )
    fuzzed = (root / ".clusterfuzzlite").is_dir() or any(
        fuzz.search(read(root, str(p.relative_to(root))))
        for p in root.rglob("*")
        if p.suffix in {".py", ".js", ".ts", ".tsx", ".go", ".c", ".cc", ".cpp"}
        and p.is_file()
        and not any(part in {"node_modules", ".venv", ".git", "claude-arsenal"} for part in p.parts)
    )
    add(
        fuzzed,
        "fuzz harness",
        "Scorecard-detectable fuzzer present",
        "no fuzzer Scorecard detects (Python: a fuzz/*.py with `import atheris`;"
        " JS/TS: a fast-check import; Go: native Fuzz tests); hypothesis is not detected",
    )
    bad = unpinned(action_files(root, wfs))
    if not wfs:
        res.append(("NOTE", "actions pinned", "no workflows"))
    elif bad:
        more = f" (+{len(bad) - 3} more)" if len(bad) > 3 else ""
        res.append(
            (
                "GAP",
                "actions pinned",
                f"{len(bad)} not pinned to a 40-char SHA: {'; '.join(bad[:3])}{more}",
            )
        )
    else:
        res.append(("PASS", "actions pinned", "every external action is a 40-char SHA"))

    for label, stem in (
        ("CODE_OF_CONDUCT", "CODE_OF_CONDUCT"),
        ("CONTRIBUTING", "CONTRIBUTING"),
        ("SECURITY", "SECURITY"),
        ("CHANGELOG", "CHANGELOG"),
    ):
        f = community(root, stem)
        if label == "CHANGELOG" and not f:
            f = community(root, "HISTORY") or community(root, "NEWS")
        add(bool(f), label, f or "", f"no {label} file in the root, .github/ or docs/")

    add((root / "CITATION.cff").is_file(), "CITATION.cff", "present", "no CITATION.cff")
    add((root / "context7.json").is_file(), "context7.json", "present", "no context7.json")
    if (root / "server.json").is_file():
        add(
            (root / "glama.json").is_file(),
            "glama.json",
            "present",
            "server.json exists but no glama.json",
        )
    else:
        res.append(("PASS", "glama.json", "not needed, no server.json"))
    llms = first_existing(root, ["llms.txt", "docs/llms.txt", "public/llms.txt", "static/llms.txt"])
    add(bool(llms), "llms.txt", llms or "", "no llms.txt")
    agents = first_existing(root, ["AGENTS.md", "CLAUDE.md"])
    add(bool(agents), "AGENTS.md/CLAUDE.md", agents or "", "neither AGENTS.md nor CLAUDE.md")

    alt = re.search(
        r"^#{1,6}\s.*(why\b.*\bnot\b|alternatives?|compared? (to|with)|\bvs\.?\s|comparison"
        r"|por qu[eé]|alternativas)",
        readme,
        re.I | re.M,
    )
    add(
        bool(alt),
        "why this, not X",
        "section found" if alt else "",
        "no 'Why this, not X' or alternatives heading in the README",
    )

    opening = readme_opening_problem(readme)
    add(
        opening is None,
        "readme opening",
        "title, pitch, picture, then badges",
        f"{opening}; the first screen is title, one-line pitch, picture, with the badges"
        " below (references/readme-layout.md)",
    )
    order = readme_order_problem(readme)
    add(
        order is None,
        "readme order",
        "sections in the layout order",
        f"{order}; see references/readme-layout.md",
    )

    imgs = [u for u in image_urls(readme) if not BADGE_URL.search(u)]
    add(bool(imgs), "demo image", imgs[0] if imgs else "", "no demo image or GIF in the README")
    top = readme[: m.start()] if (m := re.search(r"^## ", readme, re.M)) else readme
    hero = [u for u in imgs if u in top and not re.search(r"\.(gif|mp4|webm)(\?|$)", u, re.I)]
    add(
        bool(hero),
        "hero image",
        hero[0] if hero else "",
        "no still hero image above the first ## section (title, pitch, hero, badges, demo GIF;"
        " references/readme-layout.md): `scaffold --hero` writes a generator for one",
    )
    dep = first_existing(
        root,
        [
            ".github/dependabot.yml",
            ".github/dependabot.yaml",
            "renovate.json",
            ".github/renovate.json",
        ],
    )
    add(
        bool(dep),
        "dependency updates",
        dep or "",
        "no .github/dependabot.yml or renovate.json: pinned actions and locked deps never move"
        " (Scorecard Dependency-Update-Tool; scaffold writes one)",
    )

    demo = demo_setting(root)
    if demo is None:
        res.append(
            (
                "NOTE",
                "demo gif",
                'set demo = "on" in arsenal/config.toml (scaffold --demo) '
                "for a promo video and GIF re-rendered on every release",
            )
        )
    elif demo == "on":
        mk = read(root, "Makefile")
        add(
            bool(re.search(r"^\s*run:\s*make demo\b", wfs.get("demo.yml", ""), re.M)),
            "demo workflow",
            ".github/workflows/demo.yml",
            "demo = on but no .github/workflows/demo.yml running `make demo`",
        )
        engine = demo_engine(root)
        add(
            engine is not None,
            "demo storyboard",
            engine or "",
            "demo = on but neither demo/board.yaml (reelspec) nor demo/storyboard.json + "
            "demo/promo.cjs is present (scaffold --demo writes the reelspec board)",
        )
        add(
            bool(re.search(r"^demo\s*:", mk, re.M)),
            "demo target",
            "Makefile demo:",
            "demo = on but the Makefile has no `demo:` target writing demo/demo.gif",
        )
        add(
            f"/{git_remote_repo(root) or ''}/demo/demo.gif".replace("//", "/") in readme,
            "demo embed",
            "README embeds the demo branch GIF",
            "demo = on but the README does not embed "
            "raw.githubusercontent.com/OWNER/REPO/demo/demo.gif",
        )
        gif_at = readme.find("/demo/demo.gif")
        heading = re.search(r"^## ", readme, re.M)
        if gif_at >= 0:
            add(
                heading is None or gif_at < heading.start(),
                "demo placement",
                "the demo GIF sits above the first ## section",
                "move the demo GIF up, right under the title, pitch, hero and badges, "
                "above the first ## section, so a visitor sees it without scrolling",
            )

    rel = [
        n
        for n, t in wfs.items()
        if "sigstore" not in t
        and (
            re.search(r"release|publish", n, re.I)
            or re.search(r"^\s*release:|tags:|gh release|pypi-publish|npm publish", t, re.M)
        )
    ]
    if not rel:
        res.append(("NOTE", "provenance", "no release workflow found"))
    else:
        att = [
            n
            for n in rel
            if "attest-build-provenance" in wfs[n] or "slsa-github-generator" in wfs[n]
        ]
        add(
            bool(att),
            "provenance",
            att[0] if att else "",
            f"release workflow {rel[0]} has no actions/attest-build-provenance step",
        )
        signed = [
            n
            for n, t in wfs.items()
            if re.search(
                r"sigstore|cosign|\.intoto\.jsonl|minisign|gpg --detach-sign|TAURI_SIGNING", t
            )
        ]
        add(
            bool(signed),
            "signed releases",
            signed[0] if signed else "",
            "no workflow attaches signatures to release assets (Scorecard's Signed-Releases"
            " reads assets: *.sigstore.json, *.intoto.jsonl, *.sig, *.asc); the attestations"
            " API alone does not count. Scaffold writes sign-release.yml",
        )

    tdir = root / ".github" / "ISSUE_TEMPLATE"
    has_t = (tdir.is_dir() and any(p.is_file() for p in tdir.iterdir())) or bool(
        first_existing(root, [".github/ISSUE_TEMPLATE.md", "ISSUE_TEMPLATE.md"])
    )
    add(has_t, "issue templates", "present", "no .github/ISSUE_TEMPLATE/")
    return res


def git_remote_repo(root: Path) -> str | None:
    try:
        url = subprocess.run(
            ["git", "-C", str(root), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$", url)
    return m.group(1) if m else None


def render(text: str, vals: dict[str, str]) -> str:
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def json_str(s: str) -> str:
    """Escape for the inside of a JSON or YAML double-quoted string."""
    return json.dumps(s)[1:-1]


# Copied byte for byte: promo.cjs documents its own {{name}} placeholders.
VERBATIM = {
    "CODE_OF_CONDUCT.md",
    "promo.cjs",
    "codeql.yml",
    "dependabot.yml",
    "hero.py",
    "claude-arsenal-logo.svg",
}


def scaffold(
    root: Path,
    repo: str | None,
    description: str,
    license_id: str,
    demo: str | None = None,
    hero: str | None = None,
) -> list[str]:
    repo = repo or git_remote_repo(root) or f"OWNER/{root.resolve().name}"
    owner, name = repo.split("/", 1)
    vals = {
        "name": name,
        "owner": owner,
        "repo": repo,
        "license": license_id,
        "description": json_str(description),
    }
    wfs = workflows(root)
    plan = [
        (
            "CODE_OF_CONDUCT.md",
            community(root, "CODE_OF_CONDUCT"),
            "CODE_OF_CONDUCT.md",
            "CODE_OF_CONDUCT.md",
        ),
        (
            ".github/workflows/scorecard.yml",
            ".github/workflows"
            if any("ossf/scorecard-action" in t for t in wfs.values())
            else None,
            "scorecard.yml",
            ".github/workflows/scorecard.yml",
        ),
        (
            "context7.json",
            first_existing(root, ["context7.json"]),
            "context7.json",
            "context7.json",
        ),
        ("CITATION.cff", first_existing(root, ["CITATION.cff"]), "CITATION.cff", "CITATION.cff"),
        (
            ".github/workflows/codeql.yml",
            ".github/workflows" if any("github/codeql-action" in t for t in wfs.values()) else None,
            "codeql.yml",
            ".github/workflows/codeql.yml",
        ),
        (
            ".github/dependabot.yml",
            first_existing(
                root,
                [
                    ".github/dependabot.yml",
                    ".github/dependabot.yaml",
                    "renovate.json",
                    ".github/renovate.json",
                ],
            ),
            "dependabot.yml",
            ".github/dependabot.yml",
        ),
    ]
    releases = any(
        re.search(r"release|publish", n, re.I)
        or re.search(r"^\s*release:|tags:|gh release|pypi-publish|npm publish", t, re.M)
        for n, t in wfs.items()
    )
    if releases:
        signed = [n for n, t in wfs.items() if re.search(r"sigstore|cosign|\.intoto\.jsonl", t)]
        plan.append(
            (
                ".github/workflows/sign-release.yml",
                signed[0] if signed else None,
                "sign-release.yml",
                ".github/workflows/sign-release.yml",
            )
        )
    if (root / "server.json").is_file():
        plan.append(
            ("glama.json", first_existing(root, ["glama.json"]), "glama.json", "glama.json")
        )
    if demo is None and demo_setting(root) == "on":
        demo = "promo" if (root / "demo/promo.cjs").is_file() else "reelspec"
    if demo:
        plan.append(
            (
                ".github/workflows/demo.yml",
                ".github/workflows" if "demo.yml" in wfs else None,
                "demo.yml",
                ".github/workflows/demo.yml",
            )
        )
        if demo == "promo":
            for src in ("promo.cjs", "storyboard.json"):
                plan.append((f"demo/{src}", None, src, f"demo/{src}"))
        else:
            plan.append(("demo/board.yaml", None, "board.yaml", "demo/board.yaml"))
    style = hero or hero_setting(root)
    own_src = root / Path(str(style)).expanduser() if style not in (None, "sheet", "off") else None
    own = own_src is not None and own_src.is_file()
    if hero and style not in ("sheet", "off") and not own:
        return [f"error  --hero {style}: no such file (use `sheet`, or a path to your generator)"]
    if style == "sheet":
        plan += [
            ("tools/hero.py", None, "hero.py", "tools/hero.py"),
            (
                "tools/claude-arsenal-logo.svg",
                None,
                "claude-arsenal-logo.svg",
                "tools/claude-arsenal-logo.svg",
            ),
            ("docs/hero.toml", None, "hero.toml", "docs/hero.toml"),
        ]
    out: list[str] = []
    if own and own_src is not None and not (root / "tools/hero.py").exists():
        (root / "tools").mkdir(exist_ok=True)
        shutil.copyfile(own_src, root / "tools/hero.py")
        out.append(f"wrote  tools/hero.py (your own style, from {style})")
    for label, existing, asset, dest in plan:
        if existing or (root / dest).exists():
            out.append(f"skip   {label} (already present)")
            continue
        (root / dest).parent.mkdir(parents=True, exist_ok=True)
        text = (ASSETS / asset).read_text(encoding="utf-8")
        (root / dest).write_text(
            text if asset in VERBATIM else render(text, vals), encoding="utf-8"
        )
        out.append(f"wrote  {dest}")
    if hero and hero_setting(root) != hero:
        record_setting(root, "hero", hero)
        out.append(f'wrote  arsenal/config.toml: hero = "{hero}"')
    if style == "sheet":
        out.append(
            "todo   docs/hero.toml: name, tagline, real code lines and a real result image; "
            "then `python3 tools/hero.py` and embed docs/hero.png by absolute URL"
        )
    if demo:
        if demo_setting(root) != "on":
            record_demo_on(root)
            out.append('wrote  arsenal/config.toml: demo = "on"')
        if demo == "promo":
            out += [
                "todo   demo/storyboard.json: replace the placeholder scenes with your tool's "
                "real outputs (SKILL.md Step 4), and keep demo/promo.cjs as shipped",
                "todo   Makefile: a `demo:` target that writes real outputs into demo/build/ "
                "from committed inputs, then runs: node demo/promo.cjs demo/storyboard.json "
                "--out demo/demo --gif-width 800",
            ]
        else:
            out += [
                "todo   demo/board.yaml: replace the placeholder scenes with your tool's real "
                "outputs (references/storyboard.md), until `reelspec check` is clean",
                "todo   Makefile: a `demo:` target that writes real outputs into demo/build/ "
                'from committed inputs, then runs: uvx --from "$(REELSPEC)" reelspec render '
                "demo/board.yaml -o demo/demo --format gif,mp4 "
                "(REELSPEC ?= git+https://github.com/nuncaeslupus/reelspec, pinned to a tag)",
            ]
        out += [
            "todo   release workflow: a release created with GITHUB_TOKEN fires no `release` "
            "event; end that job with `gh workflow run demo.yml` (and `actions: write`)",
            "todo   .gitignore: demo/demo.gif, demo/demo.mp4, demo/build/ (they live only on the "
            "`demo` branch)",
            f'todo   README: <img src="https://raw.githubusercontent.com/{repo}/demo/demo.gif" '
            'alt="..." width="820"> near the top',
            "todo   run `make demo`, look at the GIF, push it once as the `demo` branch",
        ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit", help="report PASS/GAP/NOTE per check")
    a.add_argument("--repo-path", default=".")
    a.add_argument("--json", action="store_true")
    a.add_argument("--fail-on-gaps", action="store_true")
    s = sub.add_parser("scaffold", help="write missing files, never overwrite")
    s.add_argument("--repo-path", default=".")
    s.add_argument("--repo", help="OWNER/REPO (default: origin remote)")
    s.add_argument("--description", default="TODO: one sentence on what this project does.")
    s.add_argument("--license", default="MIT")
    s.add_argument(
        "--demo",
        nargs="?",
        const="reelspec",
        choices=["reelspec", "promo"],
        help='also scaffold the promo-video demo and its workflow, and set demo = "on" in '
        "arsenal/config.toml: a reelspec demo/board.yaml (default), or `promo` for the "
        "bundled promo.cjs engine and demo/storyboard.json when reelspec cannot run",
    )
    s.add_argument(
        "--hero",
        nargs="?",
        const="sheet",
        metavar="STYLE",
        help="also scaffold a README hero generator: `sheet` (default; the bundled "
        "engineering-sheet tools/hero.py driven by docs/hero.toml) or the path of your own "
        "generator (repo-relative, absolute or ~/...), copied to tools/hero.py; recorded "
        "as `hero` in arsenal/config.toml so later runs reuse your style",
    )
    args = p.parse_args(argv)
    root = Path(args.repo_path)
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    if args.cmd == "scaffold":
        if args.repo and not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
            print("error: --repo must be OWNER/REPO", file=sys.stderr)
            return 2
        print(
            "\n".join(
                scaffold(root, args.repo, args.description, args.license, args.demo, args.hero)
            )
        )
        return 0
    res = audit(root)
    if args.json:
        print(json.dumps([{"level": lv, "check": c, "detail": d} for lv, c, d in res], indent=2))
    else:
        for lv, c, d in res:
            print(f"{lv:<4} {c}: {d}")
    return 1 if args.fail_on_gaps and any(r[0] == "GAP" for r in res) else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
