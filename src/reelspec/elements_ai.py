"""AI and data elements (drawn by `runtime/elements/ai.js`).

AI: a `prompt-box` (a composer with a send button), an `agent-message` that `stream`s its
text, a `thinking` indicator, a `tool-call` card, a `diff` and a `file-tree` (rows slide on
insert and remove, like a list). Data: a `counter` whose digits roll on `count`, and a
`bar` that fills on `grow`.
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.elements_uikit import ROWS, SET
from reelspec.templates import NUM, POS, STR, Json, obj

LINES: Json = {"type": "array", "items": STR}
DECIMALS: Json = {"type": "integer", "minimum": 0, "maximum": 4}

AI_ELEMENTS: list[Element] = [
    Element(
        "prompt-box",
        "A composer with a send button: `text` as typed, else the dimmed `placeholder`;"
        " `send` turns the text into a bubble above it; `type` types into it.",
        obj([], text=STR, placeholder=STR),
        (*SET, "send", "type"),
        (560, 64),
        {"type": "prompt-box", "text": "Summarise my open issues", "placeholder": "Ask…"},
    ),
    Element(
        "agent-message",
        "An assistant's reply under its `name` (default Assistant) and letter `mark`;"
        " `stream` shows its `text` at `cps` characters a second.",
        obj(["text"], text=STR, name=STR, mark=STR),
        (*SET, "stream"),
        (560, 160),
        {"type": "agent-message", "text": "You have 3 open issues; the oldest is #12."},
    ),
    Element(
        "thinking",
        "A thinking indicator: `text` (default Thinking) with dots, and an optional dimmed"
        " `detail` line.",
        obj([], text=STR, detail=STR),
        SET,
        (320, 64),
        {"type": "thinking", "text": "Thinking", "detail": "Reading the repository"},
    ),
    Element(
        "tool-call",
        "A tool call card: tool `name`, its `args`, a `status` (running, done, error) and an"
        " optional `result`.",
        obj(
            ["name"],
            name=STR,
            args=STR,
            result=STR,
            status={"enum": ["running", "done", "error"]},
        ),
        SET,
        (440, 120),
        {
            "type": "tool-call",
            "name": "github.list_issues",
            "args": "state: open",
            "status": "done",
            "result": "3 issues",
        },
    ),
    Element(
        "diff",
        "A code diff of `file`: `lines` starting `+` (added), `-` (removed) or a space.",
        obj(["lines"], file=STR, lines=LINES),
        SET,
        (480, 200),
        {
            "type": "diff",
            "file": "app.py",
            "lines": [" def greet(name):", '-    print("hi")', '+    print(f"hi {name}")'],
        },
    ),
    Element(
        "file-tree",
        "Files and folders as paths (`src/`, `src/app.py`): indented by depth, folders end"
        " in `/`; rows slide on insert and remove.",
        obj(["items"], items=ROWS),
        (*SET, "insert", "remove"),
        (280, 220),
        {"type": "file-tree", "items": ["src/", "src/app.py", "README.md"]},
    ),
]

DATA_ELEMENTS: list[Element] = [
    Element(
        "counter",
        "A number with `prefix`, `suffix`, `decimals` and a `label` under it; `count` rolls"
        " its digits to a new value.",
        obj([], value=NUM, prefix=STR, suffix=STR, decimals=DECIMALS, label=STR),
        (*COMMON, "set", "count"),
        (260, 110),
        {"type": "counter", "value": 1280, "label": "Stars"},
    ),
    Element(
        "bar",
        "A progress bar: `value` of `max` (default 100), a `label` and the value with"
        " `suffix`; `grow` fills it to a new value.",
        obj([], value=NUM, max=POS, label=STR, suffix=STR, color=STR),
        (*COMMON, "set", "grow"),
        (420, 56),
        {"type": "bar", "value": 72, "label": "Coverage", "suffix": "%"},
    ),
]
