"""UI kit elements (drawn by `runtime/elements/uikit.js`): recreated product UI (R19).

Clean vector components in the theme's colours and `ui` font. `card`, `modal` and `popup`
have a content box, so other elements can sit `in` them. A `modal` dims everything behind
it (inside its parent) by `dim`, or only the box of the element `scope` names. List-like
rows (`list`, `checklist`) are strings or objects (`{text, meta}`, `{text, done}`), one
fixed-height row each, so `insert` and `remove` slide them deterministically. v0.5 (R31)
adds `table`, `stepper` and `search`, `checklist style: select`, a `connector-row`
`button`, `color` on `bubble` and list rows, `card` `stack` and cards that size to their
content when `at` gives no size.
"""

from reelspec.elements import Element
from reelspec.elements_annotations import SIDE
from reelspec.elements_basic import COMMON
from reelspec.templates import BOOL, STR, TARGET, Json, obj

UNIT: Json = {"type": "number", "minimum": 0, "maximum": 1}
LABELS: Json = {"type": "array", "items": STR}
ROWS: Json = {
    "type": "array",
    "items": {"anyOf": [STR, obj(["text"], text=STR, meta=STR, done=BOOL)]},
}
MARKED: Json = {  # list rows: a `color` draws a marker dot before the text
    "type": "array",
    "items": {"anyOf": [STR, obj(["text"], text=STR, meta=STR, color=STR)]},
}
STEPS: Json = {
    "type": "array",
    "items": {"anyOf": [STR, obj(["text"], text=STR, date=STR, done=BOOL)]},
}
CELLS: Json = {"type": "array", "items": STR}
TABLE_ROWS: Json = {"type": "array", "items": {"anyOf": [CELLS, obj(["cells"], cells=CELLS)]}}
INDEX: Json = {"type": "integer", "minimum": 0}
SET = (*COMMON, "set")
ROWS_ACTIONS = (*SET, "insert", "remove")

UIKIT: list[Element] = [
    Element(
        "composer",
        "A message input: `text` as typed, else the dimmed `placeholder`.",
        obj([], text=STR, placeholder=STR),
        (*SET, "send", "type"),
        (560, 64),
        {"type": "composer", "placeholder": "Reply…"},
    ),
    Element(
        "search",
        "A search field with a magnifier: `text` as typed (`type`), else the dimmed `placeholder`.",
        obj([], text=STR, placeholder=STR),
        (*SET, "type"),
        (400, 52),
        {"type": "search", "placeholder": "Search labels"},
    ),
    Element(
        "bubble",
        "A chat bubble; `from: user` (default) sits right in the user colour, `assistant` left;"
        " `color` paints it instead.",
        obj(["text"], text=STR, color=STR, **{"from": {"enum": ["user", "assistant"]}}),
        SET,
        example={"type": "bubble", "text": "Add my GitHub", "from": "user"},
    ),
    Element(
        "button",
        "A button: `kind` primary (default, accent), secondary (outlined) or ghost.",
        obj(["text"], text=STR, kind={"enum": ["primary", "secondary", "ghost"]}),
        SET,
        example={"type": "button", "text": "Connect", "kind": "primary"},
    ),
    Element(
        "card",
        "A panel with an optional `title` and `text`; its content box holds `in` elements."
        " `stack: n` draws n - 1 cards behind it; with `at: [x, y]` its height fits its"
        " content (head and `in` rows).",
        obj([], title=STR, text=STR, stack={"type": "integer", "minimum": 1, "maximum": 5}),
        (*SET, "scroll", "grow"),
        (320, 200),
        {"type": "card", "title": "Connectors", "text": "Tools the assistant can use"},
    ),
    Element(
        "list",
        "Rows of `items` (text, optional `meta` on the right, `color`: a marker dot); rows slide"
        " on insert and remove.",
        obj(["items"], items=MARKED),
        ROWS_ACTIONS,
        example={"type": "list", "items": ["Drive", {"text": "Calendar", "meta": "On"}]},
    ),
    Element(
        "modal",
        "A dialog over a dimmed backdrop (`dim`, default 0.45; `scope`: an element id, to dim"
        " only its box): `title`, `text`, `buttons` (the last is primary); its content box"
        " holds `in` elements.",
        obj([], title=STR, text=STR, buttons=LABELS, dim=UNIT, scope=STR),
        (*SET, "scroll"),
        (480, 280),
        {
            "type": "modal",
            "title": "Connect GitHub",
            "text": "Allow access to your repositories?",
            "buttons": ["Cancel", "Connect"],
        },
    ),
    Element(
        "popup",
        "A small browser-window popup with a `title` (long ones wrap) and an address `url`;"
        " its content box holds `in` elements.",
        obj([], title=STR, url=STR),
        (*SET, "scroll"),
        (420, 320),
        {"type": "popup", "title": "Sign in", "url": "accounts.example.com"},
    ),
    Element(
        "consent",
        "A consent dialog: `title`, `text`, the access `items` it grants, `deny` and `allow`"
        " buttons.",
        obj([], title=STR, text=STR, items=LABELS, allow=STR, deny=STR),
        SET,
        (440, 320),
        {
            "type": "consent",
            "title": "Allow Assistant to access GitHub?",
            "items": ["Read repositories", "Create issues"],
            "allow": "Allow",
            "deny": "Cancel",
        },
    ),
    Element(
        "toast",
        "A short notice with a coloured mark: `kind` info (default), success or error.",
        obj(["text"], text=STR, kind={"enum": ["info", "success", "error"]}),
        SET,
        example={"type": "toast", "text": "GitHub connected", "kind": "success"},
    ),
    Element(
        "checklist",
        "Rows with checkboxes (`done`); `tick` checks one, rows slide on insert and remove;"
        " `style: select` ticks without striking the text through.",
        obj(["items"], items=ROWS, style={"enum": ["todo", "select"]}),
        (*ROWS_ACTIONS, "tick"),
        example={"type": "checklist", "items": ["Install", {"text": "Sign in", "done": False}]},
    ),
    Element(
        "table",
        "A table: `columns` heads over `rows` of cells (`[a, b]` or `{cells}`); `highlight`"
        " tints one row; rows slide on insert and remove (`item: {cells: [...]}`).",
        obj(["columns", "rows"], columns=LABELS, rows=TABLE_ROWS, highlight=INDEX),
        ROWS_ACTIONS,
        example={
            "type": "table",
            "columns": ["Label", "Issues"],
            "rows": [["bug", "12"], ["docs", "4"]],
            "highlight": 0,
        },
    ),
    Element(
        "stepper",
        "A timeline of steps down a line: each row a `text` with a `date`; `done` (or `tick`)"
        " fills its dot; rows slide on insert and remove.",
        obj(["items"], items=STEPS),
        (*ROWS_ACTIONS, "tick"),
        example={
            "type": "stepper",
            "items": [{"text": "Board created", "date": "Mon 3", "done": True}, "Shared"],
        },
    ),
    Element(
        "connector-row",
        "A connector or plugin row: letter `mark`, `name`, `text`, and a switch (`on`) that"
        " `tick` turns on, or a `button` with that label instead of the switch.",
        obj(["name"], name=STR, text=STR, mark=STR, on=BOOL, button=STR),
        (*SET, "tick"),
        (440, 64),
        {"type": "connector-row", "name": "GitHub", "text": "Repositories and issues"},
    ),
    Element(
        "tooltip",
        "A small dark label beside its target (`side`, default top); `show-tooltip` brings it in.",
        obj(["text"], text=STR, target=TARGET, side=SIDE),
        (*SET, "show-tooltip"),
        example={"type": "tooltip", "text": "Copy link", "target": [220, 150, 40, 30]},
        targets=("target",),
    ),
]
