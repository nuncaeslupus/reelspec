"""Load a storyboard (YAML or JSON), check its version and validate it against the schema."""

import json
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal

import yaml
from jsonschema import Draft202012Validator, ValidationError

from reelspec.templates import SCHEMA_FILE, TEMPLATES

SCHEMA_PATH = SCHEMA_FILE
VERSION = 1

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class Finding:
    """One coded problem, located by a JSON pointer into the storyboard."""

    pointer: str
    code: str
    severity: Severity
    message: str
    locale: str | None = None
    scene: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


class BoardError(Exception):
    """The storyboard could not be loaded; `findings` says where and why."""

    def __init__(self, findings: list[Finding]) -> None:
        super().__init__("; ".join(f"{f.code} {f.pointer}: {f.message}" for f in findings))
        self.findings = findings


@cache
def _validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text()))


def _pointer(parts: list[str | int]) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def _narrow(err: ValidationError) -> list[ValidationError]:
    """For anyOf/oneOf, keep the errors of the one branch whose type fits the value."""
    if err.validator not in ("anyOf", "oneOf") or not err.context:
        return [err]
    branches: dict[Any, list[ValidationError]] = {}
    for sub in err.context:
        branches.setdefault(sub.relative_schema_path[0], []).append(sub)
    live = [
        errs
        for errs in branches.values()
        if not any(e.validator == "type" and not e.relative_path for e in errs)
    ]
    if len(live) != 1:
        return [err]
    return [n for e in live[0] for n in _narrow(e)]


def _schema_finding(err: ValidationError) -> Finding | None:
    path: list[str | int] = list(err.absolute_path)
    schema: dict[str, Any] = err.schema if isinstance(err.schema, dict) else {}
    props: dict[str, Any] = schema.get("properties", {})
    inst: Any = err.instance
    message = err.message
    if err.validator == "required":
        missing = next(n for n in schema["required"] if n not in inst)
        path.append(missing)
        message = f"required field {missing!r} is missing"
    elif err.validator == "additionalProperties":
        extra = sorted(k for k in inst if k not in props)
        path.append(extra[0])
        message = f"unknown field {extra[0]!r}"
        if path[:1] == ["scenes"] and len(path) == 3:
            message += f"; templates: {', '.join(TEMPLATES)}"
    elif err.validator == "oneOf" and props.keys() >= TEMPLATES.keys():
        keys = [k for k in inst if k in TEMPLATES]
        if not keys and set(inst) - set(props):
            return None  # the unknown key is reported on its own
        message = f"a scene needs exactly one template key, found {keys or 'none'}"
    scene = path[1] if path[:1] == ["scenes"] and len(path) > 1 else None
    return Finding(
        _pointer(path),
        "E-SCHEMA",
        "error",
        message,
        scene=scene if isinstance(scene, int) else None,
    )


def validate(board: Any) -> list[Finding]:
    """Version check, then schema findings sorted by pointer. Empty means valid."""
    if isinstance(board, dict) and "version" in board:
        version = board["version"]
        if type(version) is not int or version != VERSION:
            return [
                Finding(
                    "/version",
                    "E-VERSION",
                    "error",
                    f"unsupported version {version!r}; this reelspec reads {VERSION}",
                )
            ]
    errors = [n for e in _validator().iter_errors(board) for n in _narrow(e)]
    findings = {f for f in map(_schema_finding, errors) if f}
    return sorted(findings, key=lambda f: (f.pointer, f.message))


def parse(path: Path) -> Any:
    """Read a storyboard file (JSON by suffix, else YAML) without validating it."""
    text = path.read_text(encoding="utf-8")
    try:
        return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise BoardError(
            [Finding("", "E-SCHEMA", "error", f"cannot parse {path.name}: {exc}")]
        ) from exc


def load(path: Path) -> dict[str, Any]:
    """Read and validate a storyboard; raise BoardError with findings if it is invalid."""
    board = parse(path)
    findings = validate(board)
    if findings:
        raise BoardError(findings)
    assert isinstance(board, dict)
    return board
