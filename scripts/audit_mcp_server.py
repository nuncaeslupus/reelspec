#!/usr/bin/env python3
"""audit_mcp_server.py — is an MCP server well described and publishable? Stdlib only.

    audit_mcp_server.py --command "yourproject-mcp" [--repo-path .]
    audit_mcp_server.py --input tools.json          [--repo-path .]
    audit_mcp_server.py --repo-path .               # packaging checks only

`--command` starts the stdio server and lists its tools (it never calls one);
`--input` reads a saved `tools/list` result or an array of tools. One line per
check: PASS, GAP (fix it) or NOTE (a judgement the script cannot make).

Exit: 0 ok, 1 gaps with --fail-on-gaps, 2 usage error or unreachable server.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import queue
import re
import shlex
import subprocess
import sys
import threading
import time
import tomllib
import unicodedata
from pathlib import Path
from typing import Any

Result = tuple[str, str, str]  # level, check, detail
Tool = dict[str, Any]

NAME_CHARS = re.compile(r"[A-Za-z0-9_.-]+")  # used with fullmatch
# The spec allows 128; the strictest client directory found allows 64.
MAX_NAME = 64
MIN_DESCRIPTION = 60  # a starting value: shorter cannot say what, when and what comes back
WRITE_WORDS = {"create", "delete", "remove", "update", "write", "set", "send", "insert", "drop"}
RANGE_MARKS = re.compile(r"[\^~<>=*|\s]")
SERVER_NAME = re.compile(r"[a-zA-Z0-9.-]+/[a-zA-Z0-9._-]+")
PROTOCOL = "2025-11-25"  # the last revision with an `initialize` handshake
STATELESS_PROTOCOL = "2026-07-28"  # carries the version in each request's `_meta`


class ServerError(Exception):
    """The server could not be started or did not answer."""


# --- reading the tools --------------------------------------------------------


class Stdio:
    """A minimal newline-delimited JSON-RPC client over a child's stdio."""

    def __init__(self, command: list[str], timeout: float) -> None:
        self.timeout = timeout
        self.next_id = 0
        self.lines: queue.Queue[str | None] = queue.Queue()
        try:
            self.proc = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
            )
        except OSError as error:
            raise ServerError(f"cannot start {command[0]!r}: {error}") from error
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        for line in self.proc.stdout or ():
            self.lines.put(line)
        self.lines.put(None)

    def send(self, message: dict[str, Any]) -> None:
        if self.proc.stdin is None:
            raise ServerError("the server has no input pipe")
        # A full pipe blocks the write for good, so a server that never reads is
        # killed at the deadline, which turns the write into a broken pipe.
        guard = threading.Timer(self.timeout, self.proc.kill)
        guard.start()
        try:
            self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            self.proc.stdin.flush()
        except OSError as error:
            raise ServerError("the server closed its input or stopped reading it") from error
        finally:
            guard.cancel()

    def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.next_id += 1
        self.send({"id": self.next_id, "method": method, "params": params})
        deadline = time.monotonic() + self.timeout
        while True:
            left = deadline - time.monotonic()
            try:
                # Checked first: a queue that always holds a message never times out.
                line = self.lines.get(timeout=left) if left > 0 else ""
            except queue.Empty:
                line = ""
            if line == "":
                raise ServerError(f"no answer to {method} in {self.timeout:g}s")
            if line is None:
                raise ServerError(f"the server exited before answering {method}")
            try:
                message = json.loads(line)
            except ValueError:
                raise ServerError(
                    f"stdout carries something that is not JSON-RPC: {line.strip()[:80]!r} "
                    "(logs belong on stderr)"
                ) from None
            if not isinstance(message, dict):
                continue
            if "method" in message:  # the server's own, numbered from 1 as well
                if "id" in message:
                    self.answer(message)
            elif message.get("id") == self.next_id:
                return message

    def answer(self, message: dict[str, Any]) -> None:
        """A server may wait for its ping before it goes on; the rest is unsupported."""
        reply: dict[str, Any] = {"id": message["id"]}
        if message["method"] == "ping":
            reply["result"] = {}
        else:
            reply["error"] = {"code": -32601, "message": "not supported by this client"}
        self.send(reply)

    def close(self) -> None:
        with contextlib.suppress(OSError):
            if self.proc.stdin is not None:
                self.proc.stdin.close()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()


def list_tools(session: Stdio, meta: dict[str, Any]) -> list[Tool]:
    tools: list[Tool] = []
    cursor: str | None = None
    seen: set[str] = set()
    while True:
        params: dict[str, Any] = {"_meta": meta} if meta else {}
        if cursor:
            params["cursor"] = cursor
        answer = session.request("tools/list", params)
        if "error" in answer:
            raise ServerError(f"tools/list failed: {answer['error']}")
        page = answer.get("result")
        if not isinstance(page, dict):
            raise ServerError("tools/list answered with no result object")
        tools += tools_from(page)
        cursor = page.get("nextCursor")
        if not cursor:
            return tools
        if cursor in seen:
            raise ServerError(f"tools/list repeats the cursor {cursor!r} without end")
        seen.add(cursor)


def tools_from_command(command: str, timeout: float) -> tuple[list[Tool], bool]:
    """The server's tools, and whether listing them twice gave the same order."""
    argv = shlex.split(command)
    if not argv:
        raise ServerError("--command is empty")
    session = Stdio(argv, timeout)
    try:
        client = {"name": "audit-mcp-server", "version": "1"}
        hello = session.request(
            "initialize",
            {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": client},
        )
        meta: dict[str, Any] = {}
        if "error" in hello:  # a stateless-only server: no handshake, `_meta` instead
            prefix = "io.modelcontextprotocol/"
            meta = {
                prefix + "protocolVersion": STATELESS_PROTOCOL,
                prefix + "clientInfo": client,
                prefix + "clientCapabilities": {},
            }
        else:
            session.send({"method": "notifications/initialized"})
        first = list_tools(session, meta)
        return first, first == list_tools(session, meta)
    finally:
        session.close()


def tools_from(data: object) -> list[Tool]:
    if isinstance(data, dict):
        inner = data.get("result")
        data = (inner if isinstance(inner, dict) else data).get("tools")
    if not isinstance(data, list) or not all(
        isinstance(t, dict) and isinstance(t.get("name"), str) and t["name"] for t in data
    ):
        raise ServerError("expected a tools/list result or an array of tools with names")
    for tool in data:
        if not isinstance(tool.get("annotations") or {}, dict):
            raise ServerError(f"{tool['name']}: annotations is not an object")
    return data


# --- checking the tools -------------------------------------------------------


def split_name(name: str) -> list[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return [w.lower() for w in re.split(r"[\s_.-]+", spaced) if w]


def name_style(name: str) -> str:
    for mark, style in (("_", "snake_case"), ("-", "kebab-case"), (".", "dotted")):
        if mark in name:
            return style
    return "camelCase" if re.search(r"[a-z][A-Z]", name) else "one word"


def hidden_characters(value: object) -> list[str]:
    """Invisible format/control characters in any string of a tool definition."""
    text = json.dumps(value, ensure_ascii=False)
    return sorted({f"U+{ord(c):04X}" for c in text if unicodedata.category(c) in ("Cf", "Co")})


def undescribed(schema: object) -> list[str]:
    props = schema.get("properties") if isinstance(schema, dict) else None
    if not isinstance(props, dict):
        return []
    return [k for k, v in props.items() if not (isinstance(v, dict) and v.get("description"))]


def check_names(names: list[str]) -> list[Result]:
    res: list[Result] = []
    bad = [n for n in names if not NAME_CHARS.fullmatch(n) or len(n) > MAX_NAME]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if bad or dupes:
        res.append(("GAP", "tool names valid", f"invalid or over {MAX_NAME}: {bad + dupes}"))
    else:
        res.append(("PASS", "tool names valid", "allowed characters, unique, short enough"))
    single = [n for n in names if len(split_name(n)) < 2]
    styles = sorted({name_style(n) for n in names if n not in single})
    if single:
        res.append(("GAP", "tool naming", f"not verb_noun, says no resource: {', '.join(single)}"))
    elif len(styles) > 1:
        res.append(("GAP", "tool naming", f"mixed conventions: {', '.join(styles)}"))
    else:
        res.append(("PASS", "tool naming", f"one convention ({styles[0]})"))
    count = len(names)
    if count > 25:
        res.append(("GAP", "tool count", f"{count}; over 25 crowds an agent's choice"))
    elif 3 <= count <= 15:
        res.append(("PASS", "tool count", str(count)))
    else:
        res.append(("NOTE", "tool count", f"{count}; 3 to 15 is the usual range"))
    return res


def description_problem(tool: Tool) -> str | None:
    text = str(tool.get("description") or "").strip()
    if not text:
        return "no description"
    if text.lower() in (tool["name"].lower(), str(tool.get("title") or "").strip().lower()):
        return "restates the name"
    if len(text) < MIN_DESCRIPTION:
        return f"only {len(text)} characters"
    return None


def annotation_problem(tool: Tool) -> str | None:
    hints = tool.get("annotations")
    hints = hints if isinstance(hints, dict) else {}
    read_only = hints.get("readOnlyHint")
    if not isinstance(read_only, bool):
        return "no readOnlyHint"
    if read_only and hints.get("destructiveHint") is True:
        return "read-only and destructive at once"
    if read_only and split_name(tool["name"])[:1] and split_name(tool["name"])[0] in WRITE_WORDS:
        return "read-only, but the name says it writes"
    if not read_only and not isinstance(hints.get("destructiveHint"), bool):
        return "writes, with no destructiveHint (clients assume true)"
    return None


def per_tool(check: str, problems: dict[str, str | None], ok: str, level: str = "GAP") -> Result:
    """One line per check, with the tools that share a problem named together."""
    tools: dict[str, list[str]] = {}
    for name, why in problems.items():
        if why:
            tools.setdefault(why, []).append(name)
    if not tools:
        return ("PASS", check, ok)
    everyone = len(problems) if len(problems) > 2 else -1
    found = [
        f"{f'all {everyone} tools' if len(names) == everyone else ', '.join(names)}: {why}"
        for why, names in tools.items()
    ]
    return (level, check, "; ".join(found))


def output_problem(tool: Tool) -> str | None:
    schema = tool.get("outputSchema")
    if not isinstance(schema, dict) or not schema:
        return "none"
    props = schema.get("properties")
    if isinstance(props, dict) and list(props) == ["result"]:
        only = props["result"]
        if isinstance(only, dict) and only.get("type") == "string":
            return "only wraps text as `result` (an SDK default); says nothing about the answer"
    return None


def check_tools(tools: list[Tool], stable: bool | None) -> list[Result]:
    if not tools:
        return [("GAP", "tools", "the server lists none")]
    names = [str(t["name"]) for t in tools]
    res = check_names(names)
    res.append(
        per_tool(
            "descriptions",
            {t["name"]: description_problem(t) for t in tools},
            "every tool has one that says more than its name",
        )
    )
    res.append(
        per_tool(
            "hidden characters",
            {t["name"]: ", ".join(hidden_characters(t)) or None for t in tools},
            "none",
        )
    )
    res.append(
        per_tool(
            "titles",
            {
                t["name"]: None
                if t.get("title") or (t.get("annotations") or {}).get("title")
                else "no title"
                for t in tools
            },
            "every tool",
        )
    )
    res.append(
        per_tool(
            "annotations",
            {t["name"]: annotation_problem(t) for t in tools},
            "every tool says whether it writes",
        )
    )
    res.append(
        per_tool(
            "open-world hints",
            {
                t["name"]: None
                if isinstance((t.get("annotations") or {}).get("openWorldHint"), bool)
                else "no openWorldHint (clients assume true)"
                for t in tools
            },
            "every tool says whether it reaches outside",
            "NOTE",
        )
    )
    res.append(
        per_tool(
            "input schemas",
            {
                t["name"]: None
                if isinstance(t.get("inputSchema"), dict)
                and t["inputSchema"].get("type") == "object"
                else "inputSchema is not an object schema"
                for t in tools
            },
            "every tool",
        )
    )
    res.append(
        per_tool(
            "parameter descriptions",
            {t["name"]: ", ".join(undescribed(t.get("inputSchema"))) or None for t in tools},
            "every parameter",
        )
    )
    res.append(
        per_tool(
            "output schemas",
            {t["name"]: output_problem(t) for t in tools},
            "every tool",
            "NOTE",
        )
    )
    if len(tools) > 1:
        lonely = {
            t["name"]: None
            if any(n != t["name"] and n in str(t.get("description")) for n in names)
            else "names no sibling"
            for t in tools
        }
        res.append(per_tool("when to use which", lonely, "every tool names a sibling", "NOTE"))
    if stable is not None:
        res.append(
            ("PASS", "tool order", "the same on two calls")
            if stable
            else ("GAP", "tool order", "tools/list differs between two calls; fix the order")
        )
    return res


# --- checking the packaging ---------------------------------------------------


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def load_json(path: Path) -> dict[str, Any] | None:
    """The object in a JSON file, or None when it is absent, broken or no object."""
    try:
        data = json.loads(read(path))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def load_table(path: Path, table: str) -> dict[str, Any]:
    try:
        found = tomllib.loads(read(path)).get(table)
    except tomllib.TOMLDecodeError:
        return {}
    return found if isinstance(found, dict) else {}


def is_range(version: str) -> bool:
    """`^1.2`, `1.x`, `latest`; but `1.2.3+build.x` is one exact version."""
    core = re.split(r"[-+]", version)[0].lower().split(".")
    return bool(RANGE_MARKS.search(version)) or "x" in core or version == "latest"


def readme(root: Path, kind: str = "pypi") -> str:
    """The README the package publishes: each manifest can name its own."""
    if kind == "cargo":
        declared = load_table(root / "Cargo.toml", "package").get("readme")
    else:
        declared = load_table(root / "pyproject.toml", "project").get("readme")
    if isinstance(declared, dict):
        declared = declared.get("file")
    for name in (declared, "README.md", "README.rst", "README"):
        if isinstance(name, str) and (root / name).is_file():
            return read(root / name)
    return ""


def package_version(root: Path, kind: str) -> str | None:
    """The version the package manifest declares, or None when it is computed."""
    value: object = None
    if kind == "pypi":
        value = load_table(root / "pyproject.toml", "project").get("version")
    elif kind == "npm":
        value = (load_json(root / "package.json") or {}).get("version")
    elif kind == "cargo":
        value = load_table(root / "Cargo.toml", "package").get("version")
    return value if isinstance(value, str) else None


def ownership_problem(root: Path, package: dict[str, Any], server: str) -> str | None:
    """What the official registry will refuse this package for, by package type."""
    kind = package.get("registryType")
    token = re.compile(rf"mcp-name:\s*{re.escape(server)}(?=\s|<|-->|`|$)")
    if kind in ("pypi", "nuget"):
        return None if token.search(readme(root)) else f"README has no `mcp-name: {server}` line"
    if kind == "cargo":  # crates.io strips HTML comments
        visible = re.sub(r"<!--.*?-->", "", readme(root, kind), flags=re.S)
        return None if token.search(visible) else f"README has no visible `mcp-name: {server}`"
    if kind == "npm":
        found = (load_json(root / "package.json") or {}).get("mcpName")
        return None if found == server else f"package.json mcpName is {found!r}, not {server!r}"
    if kind == "oci":
        label = "io.modelcontextprotocol.server.name"
        pair = rf"{re.escape(label)}[\"']?\s*[= ]\s*[\"']?{re.escape(server)}(?=[\"'\s]|$)"
        found = re.search(pair, read(root / "Dockerfile"))
        return None if found else f"Dockerfile has no LABEL {label}={server}"
    if kind == "mcpb":
        if "mcp" not in str(package.get("identifier")):
            return "the package URL must contain `mcp`"
        return None if package.get("fileSha256") else "no fileSha256"
    return f"unknown registryType {kind!r}"


def check_server_json(root: Path) -> list[Result]:
    path = root / "server.json"
    if not path.is_file():
        return [("GAP", "server.json", "missing; the official MCP Registry needs it")]
    data = load_json(path)
    if data is None:
        return [("GAP", "server.json", "not a JSON object")]
    res: list[Result] = []
    name, version = str(data.get("name") or ""), data.get("version")
    summary = str(data.get("description") or "")
    listed = data.get("packages") or []
    packages = [p for p in listed if isinstance(p, dict)] if isinstance(listed, list) else []
    versions = [version, *(p.get("version") for p in packages)]
    problems = []
    if listed and (not isinstance(listed, list) or len(packages) != len(listed)):
        problems.append("packages is not a list of objects")
    if not SERVER_NAME.fullmatch(name):
        problems.append(f"name {name!r} is not namespace/name")
    if not 1 <= len(summary) <= 100:
        problems.append(f"description is {len(summary)} characters, 1 to 100 allowed")
    if not version:
        problems.append("no version")
    ranges = {str(v) for v in versions if v and is_range(str(v))}
    if ranges:
        problems.append(f"not one exact version: {', '.join(sorted(ranges))}")
    res.append(
        ("GAP", "server.json", "; ".join(problems)) if problems else ("PASS", "server.json", name)
    )
    if not packages:
        if not data.get("remotes"):
            res.append(("GAP", "registry package", "server.json has no packages and no remotes"))
        return res
    for package in packages:
        kind = str(package.get("registryType"))
        declared = package_version(root, kind)
        seen = {str(v) for v in (package.get("version"), declared) if v}
        if len(seen) > 1:
            res.append(("GAP", f"{kind} version", f"disagree: {', '.join(sorted(seen))}"))
        elif declared is None and kind in ("pypi", "npm", "cargo"):
            res.append(("NOTE", f"{kind} version", "computed at build; check it by hand"))
        else:
            res.append(("PASS", f"{kind} version", ", ".join(seen)))
        if version and package.get("version") and version != package["version"]:
            detail = (
                f"{version}, {kind} package {package['version']}; fine for a metadata-only release"
            )
            res.append(("NOTE", "registry version", detail))
        problem = ownership_problem(root, package, name)
        res.append(
            ("GAP", f"{kind} ownership", problem)
            if problem
            else (
                "PASS",
                f"{kind} ownership",
                "marked in the source; the registry reads the published package",
            )
        )
    return res


def check_workflows(root: Path) -> Result:
    folder = root / ".github" / "workflows"
    texts = {p.name: read(p) for p in sorted(folder.glob("*.y*ml"))} if folder.is_dir() else {}
    using = {n: t for n, t in texts.items() if "mcp-publisher" in t}
    if not using:
        return ("NOTE", "registry publish job", "no workflow runs mcp-publisher")
    problems = []
    for name, text in using.items():
        if "releases/latest/" in text:
            problems.append(f"{name} downloads the latest mcp-publisher; pin a version")
        elif not re.search(r"sha256sum|shasum|attestation verify|cosign verify", text):
            problems.append(f"{name} does not verify the mcp-publisher download")
        if "github-oidc" in text and not re.search(r"id-token:\s*write", text):
            problems.append(f"{name} logs in with OIDC but lacks `id-token: write`")
    if problems:
        return ("GAP", "registry publish job", "; ".join(problems))
    names = ", ".join(using)
    return (
        "NOTE",
        "registry publish job",
        f"{names}: check that the hash test guards the download",
    )


def check_repo(root: Path) -> list[Result]:
    res = check_server_json(root)
    res.append(check_workflows(root))
    glama = load_json(root / "glama.json")
    maintainers = glama.get("maintainers") if glama else None
    if isinstance(maintainers, list) and maintainers:
        res.append(("PASS", "glama.json", ", ".join(map(str, maintainers))))
    elif (root / "glama.json").exists():
        res.append(("GAP", "glama.json", "names no maintainers"))
    else:
        res.append(("NOTE", "glama.json", "missing; needed only to be listed on Glama"))
    docker = read(root / "Dockerfile")
    if not docker:
        res.append(("NOTE", "Dockerfile", "none; directories that build the server must guess"))
    elif re.search(r"^\s*(CMD|ENTRYPOINT)\b.*https?://", docker, re.M):
        res.append(
            ("NOTE", "Dockerfile", "starts with a URL; it must run a local server, not a proxy")
        )
    elif not re.search(r"^\s*(CMD|ENTRYPOINT)\b", docker, re.M):
        res.append(("GAP", "Dockerfile", "no CMD or ENTRYPOINT"))
    else:
        res.append(("PASS", "Dockerfile", "starts the server"))
    licences = [p.name for p in root.glob("LICEN[SC]E*")] + [p.name for p in root.glob("COPYING*")]
    res.append(
        ("PASS", "license file", licences[0]) if licences else ("GAP", "license file", "missing")
    )
    claims = sorted(p.name for p in (root / ".well-known").glob("*claim*"))
    if claims:
        res.append(("NOTE", "claim token", f"remove once approved: {', '.join(claims)}"))
    return res


# --- main ---------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--command", help="start this stdio server and list its tools")
    source.add_argument("--input", help="a saved tools/list result; - for stdin")
    parser.add_argument("--repo-path", help="also check the packaging in this checkout")
    parser.add_argument("--timeout", type=float, default=30.0, help="seconds per answer")
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    parser.add_argument("--fail-on-gaps", action="store_true", help="exit 1 when a GAP is found")
    parser.add_argument(
        "--accept",
        action="append",
        default=[],
        metavar="CHECK",
        help="report this check's gap as a NOTE, such as a name kept for its callers; repeatable",
    )
    args = parser.parse_args()
    if not (args.command or args.input or args.repo_path):
        parser.error("give --command, --input or --repo-path")
    results: list[Result] = []
    try:
        if args.command:
            tools, stable = tools_from_command(args.command, args.timeout)
            results += check_tools(tools, stable)
        elif args.input:
            text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text("utf-8")
            results += check_tools(tools_from(json.loads(text)), None)
    except (ServerError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.repo_path:
        root = Path(args.repo_path)
        if not root.is_dir():
            print(f"error: {root} is not a directory", file=sys.stderr)
            return 2
        results += check_repo(root)
    results = [
        ("NOTE", check, f"accepted: {detail}")
        if level == "GAP" and check in args.accept
        else (level, check, detail)
        for level, check, detail in results
    ]
    gaps = sum(level == "GAP" for level, _, _ in results)
    if args.json:
        rows = [{"level": a, "check": b, "detail": c} for a, b, c in results]
        print(json.dumps({"gaps": gaps, "results": rows}, indent=2, ensure_ascii=False))
    else:
        for level, check, detail in results:
            print(f"{level:<4} {check}: {detail}")
        print(f"{gaps} gap(s) in {len(results)} checks")
    return 1 if gaps and args.fail_on_gaps else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
