"""UI kit elements (drawn by `runtime/elements/uikit.js`): recreated product UI (R19).

Clean vector components in the theme's colours and `ui` font. `card`, `modal` and `popup`
have a content box, so other elements can sit `in` them. A `modal` dims everything behind
it (inside its parent) by `dim`, or only the box of the element `scope` names. List-like
rows (`list`, `checklist`, `stepper`) are strings or objects (`{text, meta}`, `{text, done}`,
`{text, date}`; `color` paints the row's marker), one fixed-height row each, so `insert` and
`remove` slide them deterministically. A `card` placed by `at: [x, y]` alone fits its height
to its heading and the elements `in` it.
"""

from reelspec.elements import Element
from reelspec.elements_annotations import SIDE
from reelspec.elements_basic import COMMON
from reelspec.templates import BOOL, STR, TARGET, TEXT_PX, Json, obj

UNIT: Json = {"type": "number", "minimum": 0, "maximum": 1}
LABELS: Json = {"type": "array", "items": STR}
COLOR: Json = {"type": "string", "description": "A CSS colour or a theme token."}
CELL: Json = {"anyOf": [STR, {"type": "number"}]}
ROWS: Json = {
    "type": "array",
    "items": {"anyOf": [STR, obj(["text"], text=STR, meta=STR, done=BOOL, color=COLOR)]},
}
STEPS: Json = {
    "type": "array",
    "items": {"anyOf": [STR, obj(["text"], text=STR, date=STR, done=BOOL, color=COLOR)]},
}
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
        "bubble",
        "A chat bubble; `from: user` (default) sits right in the user colour, `assistant` left;"
        " `color` fills it instead.",
        obj(["text"], text=STR, color=COLOR, **{"from": {"enum": ["user", "assistant"]}}),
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
        "A panel with an optional `title` and `text`; its content box holds `in` elements;"
        " `stack: n` draws n cards behind it; with `at: [x, y]` it fits its height to them.",
        obj([], title=STR, text=STR, stack={"type": "integer", "minimum": 0, "maximum": 4}),
        (*SET, "scroll", "grow"),
        (320, 200),
        {"type": "card", "title": "Connectors", "text": "Tools the assistant can use"},
    ),
    Element(
        "list",
        "Rows of `items` (text, optional `meta` on the right); rows slide on insert and remove;"
        " `color` (or a row's) adds a dot marker in that colour; `size` the text's px (17; a row is"
        " 48 px tall and grows with it).",
        obj(["items"], items=ROWS, color=COLOR, size=TEXT_PX),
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
        "A small browser-window popup with a `title` (wraps when long) and an address `url`;"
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
        " `style: select` ticks without striking the text through; `color` tints the boxes;"
        " `size` the text's px (17; a row is 48 px tall and grows with it).",
        obj(["items"], items=ROWS, style={"enum": ["todo", "select"]}, color=COLOR, size=TEXT_PX),
        (*ROWS_ACTIONS, "tick"),
        example={"type": "checklist", "items": ["Install", {"text": "Sign in", "done": False}]},
    ),
    Element(
        "connector-row",
        "A connector or plugin row: letter `mark`, `name`, `text`, and a switch (`on`) that"
        " `tick` turns on; with `button`, a button in its place that `tick` fills.",
        obj(["name"], name=STR, text=STR, mark=STR, on=BOOL, button=STR),
        (*SET, "tick"),
        (440, 64),
        {"type": "connector-row", "name": "GitHub", "text": "Repositories and issues"},
    ),
    Element(
        "table",
        "A table: `columns` headings over `rows` of cells; `highlight` marks a row (0-based).",
        obj(
            ["rows"],
            columns=LABELS,
            rows={"type": "array", "items": {"type": "array", "items": CELL}},
            highlight={"type": "integer", "minimum": 0},
        ),
        SET,
        (440, 200),
        {
            "type": "table",
            "columns": ["Tool", "Status"],
            "rows": [["Drive", "On"], ["Mail", "Off"]],
            "highlight": 0,
        },
    ),
    Element(
        "stepper",
        "A timeline: `items` rows (`{text, date, done}`) joined by a line, a filled dot when"
        " done; `tick` completes one, rows slide on insert and remove.",
        obj(["items"], items=STEPS, color=COLOR),
        (*ROWS_ACTIONS, "tick"),
        example={
            "type": "stepper",
            "items": [{"text": "Filed", "date": "Mon", "done": True}, {"text": "Review"}],
        },
    ),
    Element(
        "search",
        "A search field with a magnifier: `text` as typed, else the dimmed `placeholder`.",
        obj([], text=STR, placeholder=STR),
        (*SET, "type"),
        (400, 48),
        {"type": "search", "placeholder": "Search files"},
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
