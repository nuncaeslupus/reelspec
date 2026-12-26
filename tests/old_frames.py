"""Old boards keep their frames: draws the base revision's boards with both revisions' code.

    old_frames.py make DIR              small boards for every element, action and template
    old_frames.py draw ROOT DIR OUT     hashes of the boards of checkout ROOT and of DIR
    old_frames.py compare ROOT OLD NEW  exit 1 when a board's frames differ

CI runs `make` and `draw` with the base revision's `src` on PYTHONPATH, then `draw` with this
revision's, on the same runner and the same boards, and compares. The small boards come from
the `example` of the base's own registry, so a new element or action is covered from the
first pull request after the one that adds it. A frame changed on purpose is listed in
`tests/baselines/changed_on_purpose.json` as {board: reason}; an entry that ROOT, the base,
has with the same reason was for an earlier change and excuses nothing.
"""

import hashlib
import json
import multiprocessing
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

os.environ.setdefault("REELSPEC_TRUST", "1")  # boards with a plugin of their own are drawn too

ROOT = Path(__file__).resolve().parents[1]
ON_PURPOSE = ROOT / "tests" / "baselines" / "changed_on_purpose.json"
STEP = 0.2  # seconds between the frames compared
SMALL_STEP = 0.1  # the same in the small boards: a click lasts 0.12 s
FILES = (".png", ".svg", ".html", ".mp4", ".json")
AT = [160, 120, 640, 300]
FOLDERS = (
    "examples",
    "evals",
    "src/reelspec/examples",
    "tests/fixtures",
    "docs",
    ".claude/skills/showcase/assets",
)

# What the actions' examples aim at. An example that names another id needs it here.
STAGE: dict[str, dict[str, Any]] = {
    "hero": {"type": "text", "text": "Ship it", "size": 80},
    "word": {"type": "text", "text": "Before", "size": 80},
    "save": {"type": "button", "text": "Save"},
    "list": {"type": "list", "items": ["Drive", "Mail"]},
    "todo": {"type": "checklist", "items": [{"text": "Install", "done": False}, "Sign in"]},
    "tip": {"type": "tooltip", "text": "Copy link", "target": [400, 300, 60, 40]},
    "reply": {"type": "agent-message", "text": "You have 3 open issues."},
    "ask": {"type": "composer", "text": "Hello", "placeholder": "Ask"},
    "send": {"type": "button", "text": "Send"},
    "stars": {"type": "counter", "value": 1280, "label": "Stars"},
    "coverage": {"type": "bar", "value": 72, "label": "Coverage"},
    "ptr": {"type": "cursor", "kind": "pointer", "target": "ask"},
    "shine": {"type": "sparkle", "count": 6},
    "tag": {"type": "sticker", "text": "New!"},
    "win": {"type": "frame-window", "title": "Assistant"},
    "dock": {"type": "shape", "kind": "rect", "fill": "accent"},
    "box": {"type": "shape", "kind": "rect", "fill": "accent"},
    "dot": {"type": "shape", "kind": "ellipse", "fill": "accent2"},
    "wire1": {"type": "connector", "from": "dock.left", "to": "save.right", "route": "elbow"},
    "strip": {"type": "group", "items": ["word", "save"], "clip": True},
    "pop": {"type": "popup", "title": "Sign in", "url": "accounts.example.com"},
    "consent": {"type": "consent", "title": "Allow?", "items": ["Read"], "allow": "Yes"},
    "job": {
        "type": "diagram",
        "dur": 0.6,
        "spec": {
            "kind": "flow",
            "nodes": [{"id": "ask", "text": "Ask"}, {"id": "do", "text": "Do"}],
            "edges": [{"from": "ask", "to": "do"}],
        },
    },
    "ana": {"type": "person", "pose": "stand"},
}
NO_AT = {"cursor", "tooltip", "connector", "group"}  # placed by their own fields
SMALL = {"dock": [1000, 560, 120, 80], "dot": [160, 580, 40, 40], "send": [900, 320, 160, 60]}
SMALL["consent"] = [860, 100, 380, 380]


def stage(eid: str) -> dict[str, Any]:
    el = {"id": eid, **STAGE[eid]}
    return el if el["type"] in NO_AT else {**el, "at": SMALL.get(eid, AT)}


def canvas_of(elements: list[dict[str, Any]], **more: Any) -> dict[str, Any]:
    return {"size": [1280, 720], "elements": elements, **more}


def mentioned(value: Any) -> list[str]:
    """The stage's ids that an example names, in order and once."""
    if isinstance(value, dict):
        found = [i for v in value.values() for i in mentioned(v)]
    elif isinstance(value, list):
        found = [i for v in value for i in mentioned(v)]
    else:
        found = [value] if isinstance(value, str) and value in STAGE else []
    return list(dict.fromkeys(found))


def board(name: str, **scene: Any) -> dict[str, Any]:
    return {"version": 1, "title": name, "scenes": [scene]}


def action_board(name: str, example: dict[str, Any]) -> dict[str, Any]:
    # A diagram's own names are not the stage's: its `ask` would put a composer over it.
    aims = {k: v for k, v in example.items() if k not in ("action", "spec")}
    ids = mentioned(aims) or ["hero"]  # the camera needs something to look at
    needs = {"ptr": ["ask"], "wire1": ["dock", "save"], "strip": ["word", "save"]}
    ids = list(dict.fromkeys([n for i in ids for n in [*needs.get(i, []), i]]))
    elements = [stage(i) for i in ids]
    timeline = [example]
    if name == "draw":
        elements = [{**stage("box"), "id": "hero", "stroke": "accent", "stroke-width": 6}]
    elif name == "scroll":  # moves what is `in` the panel
        rows: list[dict[str, Any]] = [
            {"id": f"r{i}", "type": "text", "text": f"Row {i}"} for i in range(12)
        ]
        rows = [{**r, "in": "ask", "at": [10, 50 * i]} for i, r in enumerate(rows)]
        panel = {"id": "ask", "type": "card", "title": "Inbox", "at": AT}
        elements = [panel, *rows, stage("ptr")]
    elif name == "type":
        timeline = [{"at": 0.2, "target": "ptr", "action": "click"}, example]
    return board(name, canvas=canvas_of(elements, timeline=timeline), dur=3.4)


def element_board(name: str, example: dict[str, Any]) -> dict[str, Any]:
    el = {"id": "x", **example}
    others: list[dict[str, Any]] = []
    for key in ("target", "to"):
        if el.get(key) == "/title/text":
            el[key] = "hero"
            others = [stage("hero")]
    if name == "connector":
        others = [{**stage("box"), "id": "inbox", "at": [100, 100, 200, 120]}]
        others.append({**stage("box"), "id": "run", "at": [700, 400, 200, 120]})
    elif name == "group":
        others = [{**stage("box"), "id": f"chip{i}", "at": [200 * i, 200, 120, 80]} for i in (1, 2)]
    elif name == "flow":
        el["nodes"] = [{**n, "text": n["id"]} for n in el["nodes"]]
    elif name == "chart-ref":
        others = [{"id": "c", "type": "chart", "kind": "line", "data": [12, 90], "at": AT}]
    elif name == "block":
        others = [{**stage("hero"), "in": el["id"], "at": [0, 0, 800, 200]}]
    placed = {"at", "from", "target"} & set(el) or name in ("group", "chart-ref", "cursor")
    if not placed or name in ("bubble", "footnote"):
        el["at"] = AT
    made = board(name, canvas=canvas_of([*others, el]), dur=2.4)
    return {**made, "theme": {"brand": {"logo": "logo.svg"}}} if name == "brand-logo" else made


MADE = "diagram-piece"  # reelspec makes it, a board never has one


def small_boards() -> dict[str, dict[str, Any]]:
    """A board for every element, action and template that the imported reelspec has."""
    from reelspec.actions import ACTIONS
    from reelspec.elements import ELEMENTS
    from reelspec.templates import TEMPLATES

    return {
        **{f"element-{n}": element_board(n, e.example) for n, e in ELEMENTS.items() if n != MADE},
        **{f"action-{n}": action_board(n, a.example) for n, a in ACTIONS.items()},
        **{f"template-{n}": board(n, **{n: t.example}) for n, t in TEMPLATES.items()},
    }


def files_named(value: Any) -> Iterator[str]:
    """The files that a board names."""
    if isinstance(value, dict | list):
        for v in value.values() if isinstance(value, dict) else value:
            yield from files_named(v)
    elif isinstance(value, str) and Path(value).suffix in FILES:
        yield value


def write_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".svg":
        path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200">'
            '<path d="M20 180 L160 20 L300 180 Z" fill="#e4572e"/></svg>'
        )
    elif path.suffix == ".html":
        path.write_text("<p style='font-size:40px;color:#e4572e'>A card</p>")
    elif path.suffix == ".json":
        card = {"id": "T1", "title": "Write spec", "stages": ["todo", "done"]}
        path.write_text(
            json.dumps({"columns": ["todo", "done"], "steps": ["a", "b"], "cards": [card]})
        )
    else:
        one = ["-frames:v", "1"] if path.suffix == ".png" else ["-t", "4", "-pix_fmt", "yuv420p"]
        source = ["-f", "lavfi", "-i", "testsrc=size=640x360:rate=30"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *source, *one, str(path)], check=True)


def make(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in small_boards().items():
        (folder / f"{name}.json").write_text(json.dumps(data, indent=1))
        for file in files_named(data):
            if not (folder / file).exists():
                write_file(folder / file)


def repository_boards(root: Path) -> list[Path]:
    found = [p for f in FOLDERS for p in sorted((root / f).rglob("*.yaml"))]
    return [p for p in found if "\nscenes:" in "\n" + p.read_text()]


def step(name: str) -> float:
    return STEP if "/" in name else SMALL_STEP


def hashes(path: Path, every: float) -> list[str]:
    """Hashes of the board's frames `every` so many seconds; [] when it cannot be drawn. Findings
    do not stop it: a board with a fault must keep its frames too."""
    import reelspec.elements  # noqa: F401
    from reelspec import render
    from reelspec.runtime import PageError, Session

    try:
        resolved, preset, out = render._open(path, None, None)
        if any(f.code in render.FATAL for f in out.findings):
            return []
        with Session(preset.size) as session:
            if not render._start(session, resolved, preset, out):
                return []
            drawn = []
            for i in range(int(out.total / every + 1e-9) + 1):
                session.seek(min(i * every, out.total))
                drawn.append(hashlib.sha256(session.screenshot("jpeg", 90)).hexdigest())
            return drawn
    except (PageError, render.UsageError, ValueError, KeyError, OSError):
        return []


def draw(root: Path, folder: Path, out: Path) -> None:
    """Write {board: hashes}. The boards are ROOT's, whichever code draws them."""
    boards = {str(p.relative_to(root)): p for p in repository_boards(root)}
    boards |= {p.stem: p for p in sorted(folder.glob("*-*.json"))}
    jobs = len(os.sched_getaffinity(0))
    with multiprocessing.get_context("spawn").Pool(jobs) as pool:
        drawn = pool.starmap(hashes, [(p, step(n)) for n, p in boards.items()], chunksize=1)
    out.write_text(json.dumps(dict(zip(boards, drawn, strict=True)), indent=1) + "\n")
    print("not drawn:", *(n for n, d in zip(boards, drawn, strict=True) if not d))
    print(f"{sum(map(bool, drawn))} of {len(boards)} boards drawn, {sum(map(len, drawn))} frames")


def differences(old: dict[str, list[str]], new: dict[str, list[str]]) -> dict[str, str]:
    """What changed in each board that OLD could draw."""
    found = {}
    for name, before in old.items():
        after = new.get(name, [])
        if not before or before == after:
            continue
        if not after:
            found[name] = "no longer drawn"
        elif len(after) != len(before):
            found[name] = f"{len(before)} frames before, {len(after)} now"
        else:
            changed = [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
            found[name] = (
                f"{len(changed)} frames differ, the first at {changed[0] * step(name):.1f} s"
            )
    return found


def idle(old: dict[str, list[str]]) -> list[str]:
    """The action boards where nothing ever moves: they would not notice any change."""
    return [n for n, h in old.items() if n.startswith("action-") and len(set(h)) == 1]


def lost(old: dict[str, list[str]]) -> list[str]:
    """The small boards that the base could not draw, which would compare nothing."""
    return [n for n, h in old.items() if "/" not in n and not h]


def compare(root: Path, old: Path, new: Path) -> int:
    before = json.loads(old.read_text())
    if not any(before.values()):
        print("the base revision drew nothing: the comparison itself is broken")
        return 1
    expected = json.loads(ON_PURPOSE.read_text())
    past = root / ON_PURPOSE.relative_to(ROOT)
    if past.exists():
        excused = json.loads(past.read_text())
        expected = {k: v for k, v in expected.items() if excused.get(k) != v}
    found = differences(before, json.loads(new.read_text()))
    for name, what in found.items():
        print(f"{name}: {what}" + (f" (on purpose: {expected[name]})" if name in expected else ""))
    still = idle(before)
    for name in still:
        print(f"{name}: no frame differs from another, so it compares nothing; fix its board")
    undrawn = [n for n in lost(before) if n not in expected]
    for name in undrawn:
        print(f"{name}: the base revision could not draw it; fix STAGE, or excuse it with why")
    unexpected = set(found) - set(expected)
    print(f"{len(before)} boards compared, {len(unexpected)} changed unexpectedly")
    return 1 if unexpected or still or undrawn else 0


if __name__ == "__main__":
    command, *paths = sys.argv[1:]
    where = [Path(p).resolve() for p in paths]
    if command == "make":
        make(*where)
    elif command == "draw":
        draw(*where)
    else:
        sys.exit(compare(*where))
