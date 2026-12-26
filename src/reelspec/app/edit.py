"""Change values of a storyboard's text and leave every other character of it alone.

    apply(text, [("/scenes/0/title", "New")], "board.yaml")     # a new text
    apply(text, [("/scenes/0/dur", DROP)], "board.yaml")        # without that key or item
    apply(text, [("/scenes/0/overlays/-", {...})], "board.yaml")  # one more item

Comments, order, quotes and spacing stay as the author wrote them, which a YAML dump would lose.
The place of each value comes from the YAML parser (which reads JSON too). Every edit is read back:
when anything but the asked value would differ, or the file could not be read, it is refused
(`EditError`) and the caller keeps the old text. A comment goes only with the value it is in or
beside, or when it stands between the first key of a list item, taken out, and the next one.
"""

import json
import re
from collections.abc import Iterable, Sequence
from typing import Any, Final

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from reelspec.model import BoardError, parse_text


class _Drop:
    def __repr__(self) -> str:
        return "DROP"


DROP: Final = _Drop()  # as a value: take the key or the item out
Edit = tuple[str, Any]  # a JSON pointer and its new value
_COMPOSER: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_PLAIN = re.compile(r"[^\W\d_][\w .%/()-]*")  # text that needs no quotes, in a flow list either


class EditError(ValueError):
    """The edit was not made; the message says why, in words for the user."""


def apply(text: str, edits: Iterable[Edit], name: str = "board.yaml") -> str:
    """`text` with every edit made, in order; a pointer sees the edits before it."""
    mark = "\ufeff" if text.startswith("\ufeff") else ""  # some Windows editors put one first
    text = text.removeprefix(mark)
    data = _read(text, name)
    for pointer, value in edits:
        try:
            if value is not DROP:
                _writable([pointer, value], pointer)
            text, data = _one(text, data, pointer, value, name)
        except EditError:
            raise
        except RecursionError as exc:
            raise EditError(f"that value can't be written at {pointer}: it is too deep") from exc
        except ValueError as exc:  # a number of thousands of digits
            raise EditError(f"{pointer} can't be changed: {exc}") from exc
    return mark + text


def _writable(value: Any, pointer: str) -> None:
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, RecursionError) as exc:  # NaN, half an emoji, a cycle
        raise EditError(f"that value can't be written at {pointer}") from exc


def _read(text: str, name: str) -> Any:
    try:
        return parse_text(text, name)
    except BoardError as exc:
        raise EditError(f"{name} can't be read: {exc.findings[0].message}") from exc


def _path(pointer: str) -> list[str]:
    if not pointer.startswith("/"):
        raise EditError("the whole storyboard can't be replaced")
    return [p.replace("~1", "/").replace("~0", "~") for p in pointer[1:].split("/")]


def _one(text: str, data: Any, pointer: str, value: Any, name: str) -> tuple[str, Any]:
    path = _path(pointer)
    want = _wanted(data, path, value, pointer)
    if repr(want) == repr(data):
        return text, data
    root = _json(text, 0)[0] if name.endswith(".json") else _compose(text, name)
    parent = _node(root, path[:-1], pointer)
    may_go = _hashes(text, parent, path[-1], value)
    second = None
    for new in _tries(text, parent, path[-1], value, as_json=name.endswith(".json")):
        try:
            got = parse_text(new, name)
        except BoardError:
            continue
        if repr(got) == repr(want):  # repr, for 1 is not 1.0 or true, and keys keep their order
            if text.count("#") - new.count("#") <= may_go:
                return new, got
            second = second or (new, got)  # a comment would be lost: another way may keep it
    if second:
        return second
    raise EditError(f"{pointer} can't be changed here without changing more of {name}")


def _compose(text: str, name: str) -> Node:
    """Where everything is. The fast parser refuses some files that the other, which reads the
    boards, takes: an emoji written `\\ud83c\\udfac`, `%YAML 1.3`."""
    problem: Exception | None = None
    for loader in (_COMPOSER, yaml.SafeLoader):
        try:
            root = yaml.compose(text, loader)
        except (yaml.YAMLError, ValueError) as exc:
            problem = exc
        else:
            assert isinstance(root, Node)  # `_wanted` found the parent in it
            return root
    raise EditError(f"{name} can't be changed: {problem}")


def _hashes(text: str, parent: Node, key: str, value: Any) -> int:
    """How many `#` the edit may take: those of the old value, and of its line when the whole
    item goes, less those of the new one. When more are gone, a comment is."""
    new = 0 if value is DROP else json.dumps(value).count("#") + key.count("#")
    if isinstance(parent, SequenceNode):
        i = -1 if key == "-" else int(key)
    else:
        pair = _pair(parent, key)
        i = [k for k, _ in parent.value].index(pair[0]) if pair else -1
    if i < 0:
        return -new
    start, end = _spans(text, parent)[i]
    assert isinstance(parent, MappingNode | SequenceNode)
    if value is DROP and not parent.flow_style:
        end = _next_line(text, end)
    return text.count("#", start, end) - new


def _index(items: Sequence[Any], key: str, pointer: str) -> int:
    if not re.fullmatch(r"0|[1-9]\d{0,8}", key) or int(key) >= len(items):
        raise EditError(f"{pointer} is not in the storyboard")
    return int(key)


def _wanted(data: Any, path: list[str], value: Any, pointer: str) -> Any:
    """What the storyboard must read as after the edit. Only the containers on the way are
    copied: the rest is shared with `data`, which nobody changes."""
    key, rest = path[0], path[1:]
    if isinstance(data, list):
        out = list(data)
        if not rest and key == "-":
            if value is DROP:
                raise EditError(f"{pointer} names no item to take out")
            return [*out, value]
        i = _index(out, key, pointer)
        if rest:
            out[i] = _wanted(out[i], rest, value, pointer)
        elif value is DROP:
            del out[i]
        else:
            out[i] = value
        return out
    if not isinstance(data, dict) or ((rest or value is DROP) and key not in data):
        raise EditError(f"{pointer} is not in the storyboard")
    new = dict(data)
    if rest:
        new[key] = _wanted(new[key], rest, value, pointer)
    elif value is DROP:
        del new[key]
    else:
        new[key] = value
    return new


def _node(node: Node, path: list[str], pointer: str) -> Node:
    for key in path:
        if isinstance(node, SequenceNode):
            node = node.value[_index(node.value, key, pointer)]
            continue
        pair = _pair(node, key)
        if pair is None:  # it reads as there, but an alias merged in (`<<`) holds it
            raise EditError(f"{pointer} comes from another part of the file, which it shares")
        node = pair[1]
    return node


def _pair(node: Node, key: str) -> tuple[Node, Node] | None:
    if isinstance(node, MappingNode):
        for k, v in reversed(node.value):  # the last of two equal keys is the one read
            if k.value == key:
                return k, v
    return None


_SPACE = re.compile(r"[ \t\r\n]*")
_QUOTED = re.compile(r'"(?:[^"\\]|\\.)*"')
_WORD = re.compile(r"[^\s,\]}]+")


def _json(text: str, at: int) -> tuple[Node, int]:
    """The value of JSON text at `at`, as the YAML parser would give it, and where it ends. That
    parser can't be used: it refuses some JSON, such as an emoji written `\\ud83c\\udfac`. The
    text was read as JSON before, so it is well formed."""

    def mark(i: int) -> yaml.Mark:
        return yaml.Mark("", i, 0, 0, None, 0)

    def skip(i: int) -> int:
        found = _SPACE.match(text, i)
        assert found
        return found.end()

    start = skip(at)
    if text[start] in "{[":
        items: list[Any] = []
        i = skip(start + 1)
        while text[i] not in "}]":
            item, i = _json(text, i)
            if text[start] == "{":
                value, i = _json(text, skip(i) + 1)
                items.append((item, value))
            else:
                items.append(item)
            i = skip(i)
            i = skip(i + 1) if text[i] == "," else i
        kind: Any = MappingNode if text[start] == "{" else SequenceNode
        return kind("", items, mark(start), mark(i + 1), flow_style=True), i + 1
    if text[start] == '"':
        quoted = _QUOTED.match(text, start)
        assert quoted
        end = quoted.end()
        return ScalarNode("", json.loads(quoted[0]), mark(start), mark(end), style='"'), end
    word = _WORD.match(text, start)
    assert word
    return ScalarNode("", word[0], mark(start), mark(word.end())), word.end()


# --- the new text ------------------------------------------------------------------------------


def _tries(text: str, parent: Node, key: str, value: Any, as_json: bool) -> Iterable[str]:
    """Texts with the edit made, the nicest first; the first that reads back right is used."""
    if isinstance(parent, SequenceNode):
        if key == "-":
            yield from _append(text, parent, "", _written(value, as_json), as_json)
        elif value is DROP:
            yield from _cut(text, parent, int(key))
        else:
            item = parent.value[int(key)]
            if item.start_mark.index == item.end_mark.index:  # `-` with nothing after it
                dash = _spans(text, parent)[int(key)][0]
                for new in _written(value, as_json):
                    yield f"{text[: dash + 1]} {new}{text[dash + 1 :]}"
            else:
                yield from _replace(text, item, value, as_json)
        return
    pair = _pair(parent, key)
    if pair is None:
        name = _string(key, as_json) + ": "
        yield from _append(text, parent, name, _written(value, as_json), as_json)
    elif value is DROP:
        yield from _cut(text, parent, [k for k, _ in parent.value].index(pair[0]))
    elif pair[1].start_mark.index == pair[1].end_mark.index:  # `key:` with nothing after it
        colon = re.compile(r"\s*:").match(text, pair[0].end_mark.index)
        for new in _written(value, as_json) if colon else ():
            assert colon
            yield f"{text[: colon.end()]} {new}{text[colon.end() :]}"
    else:
        yield from _replace(text, pair[1], value, as_json)


def _replace(text: str, node: Node, value: Any, as_json: bool) -> Iterable[str]:
    start, end = node.start_mark.index, _end(text, node)
    note = ""
    if isinstance(node, ScalarNode) and node.style in ("|", ">"):
        head = re.compile(r"[|>][-+\d]*([^\r\n]*)").match(text, start)
        note = head[1].rstrip() if head else ""  # the comment of `code: |  # why`
        if isinstance(value, str) and "\n" in value:
            yield text[:start] + _block(text, start, value, note) + text[end:]
    for new in _written(value, as_json, node):
        yield text[:start] + new + note + text[end:]
        yield from _after_colon(text, start, new + note, text[end:])


def _after_colon(text: str, start: int, new: str, rest: str) -> Iterable[str]:
    """`new` on the line of its key, when the value it replaces began on a later one: a list
    may start as far left as its key, and nothing else may."""
    head = text[:start].rstrip()
    if head.endswith(":") and "\n" in text[len(head) : start]:
        yield f"{head} {new}{rest}"


def _block(text: str, start: int, value: str, note: str) -> str:
    """`value` as a `|` block, as far in as the lines of the one it replaces."""
    lines = text[start:].splitlines()[1:]
    first = next((line for line in lines if line.strip()), "  ")
    pad = first[: len(first) - len(first.lstrip())]
    eol = _eol(text)
    head = ("|" if value.endswith("\n") else "|-") + note
    body = value.removesuffix("\n").split("\n")
    return head + "".join(eol + (pad + line if line else "") for line in body)


def _written(value: Any, as_json: bool, old: Node | None = None) -> list[str]:
    if isinstance(value, str) and not as_json:
        if old is None or (isinstance(old, ScalarNode) and not old.style):
            return [_string(value, as_json), _quoted(value)]
        return [_quoted(value)]
    return [_flow(value, as_json)]


def _quoted(value: str) -> str:
    text = json.dumps(value, ensure_ascii=False)
    # JSON leaves these as they are; YAML takes them for line ends, or refuses them
    return re.sub(
        "[\x7f-\x9f\u2028\u2029\ufeff\ufffe\uffff]", lambda m: f"\\u{ord(m[0]):04x}", text
    )


def _string(value: str, as_json: bool) -> str:
    """Without quotes when it reads as the same text."""
    if as_json or not _PLAIN.fullmatch(value) or value != value.strip():
        return _quoted(value)
    try:
        same = yaml.load(value, _COMPOSER) == value
    except yaml.YAMLError:
        same = False
    return value if same else _quoted(value)


def _flow(value: Any, as_json: bool) -> str:
    if isinstance(value, dict):
        inside = ", ".join(
            f"{_string(str(k), as_json)}: {_flow(v, as_json)}" for k, v in value.items()
        )
        return "{" + inside + "}"
    if isinstance(value, list | tuple):
        return "[" + ", ".join(_flow(v, as_json) for v in value) + "]"
    if isinstance(value, str):
        return _string(value, as_json)
    if isinstance(value, float) and not as_json:
        digits, e, power = repr(value).partition("e")  # YAML reads 1e-07 as text, not 1.0e-07
        return digits + (".0" if e and "." not in digits else "") + e + power
    return json.dumps(value)


# --- where things are ---------------------------------------------------------------------------


def _end(text: str, node: Node) -> int:
    """Where the node's own text ends. A block list or mapping ends for the parser at whatever
    comes next, comments included, and a `|` text after its line end; here both end with their
    last character."""
    if isinstance(node, MappingNode | SequenceNode) and not node.flow_style and node.value:
        last = node.value[-1]
        if isinstance(last, tuple):
            key, value = last
            return max(_end(text, value), key.end_mark.index + 1)
        return _end(text, last)
    end: int = node.end_mark.index
    if isinstance(node, ScalarNode) and node.style in ("|", ">"):
        while end > node.start_mark.index and text[end - 1] in "\r\n":
            end -= 1
    return end


def _dash(text: str, parent: Node) -> int:
    """The first dash of a block list, after its anchor, its tag and the comments there."""
    found = re.compile(r"(?:[&!]\S*|\s|#[^\n]*)*").match(text, parent.start_mark.index)
    assert found
    return found.end()


def _eol(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _line(text: str, at: int) -> int:
    """The start of the line `at` is on."""
    return text.rfind("\n", 0, at) + 1


def _next_line(text: str, at: int) -> int:
    """The start of the line after the one that ends a value at `at`."""
    if at and text[at - 1] == "\n":
        return at
    end = text.find("\n", at)
    return len(text) if end < 0 else end + 1


def _append(text: str, parent: Node, name: str, values: list[str], as_json: bool) -> Iterable[str]:
    """`parent` with one more item, or one more key when `name` is `key: `."""
    if not isinstance(parent, MappingNode | SequenceNode):  # `scenes:` with nothing in it
        return
    items = parent.value
    for value in values:
        if parent.flow_style or not items:
            if items:
                last = items[-1][1] if isinstance(items[-1], tuple) else items[-1]
                at, new = _end(text, last), f", {name}{value}"
            else:
                at, new = parent.start_mark.index + 1, name + value
            yield text[:at] + new + text[at:]
            continue
        first = items[0][0] if isinstance(items[0], tuple) else items[0]
        start = first.start_mark.index
        if not name:  # the dash before the first item
            start = _spans(text, parent)[0][0]
        pad = " " * (start - _line(text, start))
        at = _next_line(text, _end(text, parent))
        eol = _eol(text)
        before = "" if at == 0 or text[at - 1] == "\n" else eol
        yield f"{text[:at]}{before}{pad}{name or '- '}{value}{eol}{text[at:]}"


def _spans(text: str, parent: Node) -> list[tuple[int, int]]:
    """Where each item or key of `parent` starts, its dash included, and ends."""
    spans: list[tuple[int, int]] = []
    assert isinstance(parent, MappingNode | SequenceNode)
    for item in parent.value:
        if isinstance(item, tuple):
            spans.append(
                (item[0].start_mark.index, max(_end(text, item[1]), item[0].end_mark.index))
            )
        elif parent.flow_style:
            spans.append((item.start_mark.index, _end(text, item)))
        else:  # the first dash after the item before, in the same column: comments may hold some
            first = spans[0][0] if spans else _dash(text, parent)
            pad = first - _line(text, first)
            dash = re.compile(rf"^ {{{pad}}}-(?=\s|$)", re.M)
            found = dash.search(text, spans[-1][1]) if spans else None
            start = found.end() - 1 if found else item.start_mark.index if spans else first
            spans.append((start, max(_end(text, item), start + 1)))
    return spans


def _cut(text: str, parent: Node, i: int) -> Iterable[str]:
    """`parent` without its item or key number `i`."""
    assert isinstance(parent, MappingNode | SequenceNode)
    spans = _spans(text, parent)
    start, end = spans[i]
    line = _line(text, start)
    alone = not text[line:start].strip()  # nothing before it on its line
    if len(spans) == 1:
        empty = "{}" if isinstance(parent, MappingNode) else "[]"
        first, last = parent.start_mark.index, _end(text, parent)
        if not parent.flow_style:  # an anchor or a tag stays, and a comment after it
            first = start
        yield text[:first] + empty + text[last:]
        yield from _after_colon(text, first, empty, text[last:])
        if parent.flow_style:  # with comments inside the brackets: they stay
            comma = re.compile(r"[ \t]*,").match(text, end)
            yield text[:start] + text[comma.end() if comma else end :]
    elif parent.flow_style:
        comma = re.compile(r"[ \t]*,[ \t]*").match(text, end)
        if i + 1 < len(spans) and comma:
            stop = comma.end()
            rest = re.compile(r"\r?\n").match(text, stop)
            yield text[:line] + text[rest.end() :] if alone and rest else text[:start] + text[stop:]
        elif i + 1 == len(spans):  # the comma before it goes too, and a comment there stays
            before = spans[i - 1][1]
            gap = text[before:start]
            if gap.strip() == ",":
                yield text[:before] + text[end:]
            elif gap.lstrip().startswith(","):
                yield text[:before] + gap.replace(",", "", 1).rstrip(" \t") + text[end:]
    elif alone:
        yield text[:line] + text[_next_line(text, end) :]
    elif i + 1 < len(spans):  # the first key of a list item, on the line of the dash
        yield text[:start] + text[spans[i + 1][0] :]
