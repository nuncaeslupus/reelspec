"""Network resolvers: `gh:stars`, `gh:release`, `gh:contributors`, `gh:views`, `npm:version`,
`npm:downloads`, `pypi:version`, all through `get_json`.

`get_json` is the one way out: HTTPS only, each resolver's own hosts only (redirects too),
a 10 s timeout and a 1 MB response cap. A GitHub token is read from `GITHUB_TOKEN` only,
sent only to `api.github.com`, and scrubbed from every error message; results hold only
the value the resolver picked, so the cache never sees it.
"""

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from email.message import Message
from http.client import HTTPMessage
from pathlib import Path
from typing import IO, Any

from reelspec import __version__
from reelspec.resolvers import Resolver, register
from reelspec.vars import ResolveError

TIMEOUT_S = 10.0
MAX_BYTES = 1_000_000
GITHUB = "api.github.com"
TOKEN_ENV = "GITHUB_TOKEN"
HOSTS: dict[str, tuple[str, ...]] = {
    "gh:stars": (GITHUB,),
    "gh:release": (GITHUB,),
    "gh:contributors": (GITHUB,),
    "gh:views": (GITHUB,),
    "npm:version": ("registry.npmjs.org",),
    "npm:downloads": ("api.npmjs.org",),
    "pypi:version": ("pypi.org",),
}
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/(?!\.+$)[A-Za-z0-9._-]{1,100}")
NPM = re.compile(r"(@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]{0,213}")
PYPI = re.compile(r"[A-Za-z0-9]([A-Za-z0-9._-]{0,200}[A-Za-z0-9])?")
LAST_PAGE = re.compile(r"[?&]page=(\d+)>;\s*rel=\"last\"")


def _allowed(url: str, hosts: tuple[str, ...]) -> bool:
    parts = urllib.parse.urlsplit(url)
    return (
        parts.scheme == "https"
        and parts.hostname in hosts
        and parts.netloc == parts.hostname  # no user info, no port
    )


class _SameHost(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to HTTPS on the host the request was already allowed to reach."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        host = urllib.parse.urlsplit(req.full_url).hostname or ""
        if not _allowed(newurl, (host,)):
            raise urllib.error.HTTPError(newurl, code, "redirect off the allowed host", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameHost())


def _open(req: urllib.request.Request, timeout: float) -> tuple[Message, bytes]:
    with _OPENER.open(req, timeout=timeout) as resp:  # URL checked by get_json
        return resp.headers, resp.read(MAX_BYTES + 1)


# The HTTP call itself; tests replace it with recorded responses.
transport: Callable[[urllib.request.Request, float], tuple[Message, bytes]] = _open


def redact(text: str) -> str:
    """`text` with the GitHub token (as set, and trimmed) replaced by `***`."""
    raw = os.environ.get(TOKEN_ENV) or ""
    for token in {raw, raw.strip()} - {""}:
        text = text.replace(token, "***")
    return text


def _token() -> str | None:
    """The trimmed token, or None; one that is not printable ASCII is refused, unechoed."""
    token = (os.environ.get(TOKEN_ENV) or "").strip()
    if token and not (token.isascii() and token.isprintable()):
        raise ResolveError(f"{TOKEN_ENV} holds characters a token cannot have")
    return token or None


def get_json(url: str, hosts: tuple[str, ...]) -> tuple[Any, Message]:
    """The parsed JSON body (None when empty) and headers of a GET; ResolveError otherwise."""
    if not _allowed(url, hosts):
        raise ResolveError(f"{url!r} is not allowed; this resolver reaches only {hosts}")
    host = urllib.parse.urlsplit(url).hostname
    headers = {"User-Agent": f"reelspec/{__version__}", "Accept": "application/json"}
    token = _token() if host == GITHUB else None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        reply, body = transport(urllib.request.Request(url, headers=headers), TIMEOUT_S)
    except urllib.error.HTTPError as exc:
        hint = f" (rate limit or private repo? set {TOKEN_ENV})" if host == GITHUB else ""
        raise ResolveError(f"HTTP {exc.code} from {host}{hint}") from None
    except urllib.error.URLError as exc:
        raise ResolveError(redact(f"{host}: {exc.reason}")) from None
    except TimeoutError:
        raise ResolveError(f"{host}: no answer in {TIMEOUT_S:g} s") from None
    except OSError as exc:
        raise ResolveError(redact(f"{host}: {exc}")) from None
    except Exception as exc:  # http.client errors (ValueError, HTTPException) quote headers
        raise ResolveError(f"{host}: {type(exc).__name__}") from None
    if len(body) > MAX_BYTES:
        raise ResolveError(f"{host}: response larger than {MAX_BYTES} bytes")
    try:
        return (json.loads(body) if body.strip() else None), reply
    except ValueError:
        raise ResolveError(f"{host}: response is not JSON") from None


def _pick(data: Any, *keys: str) -> Any:
    for key in keys:
        if not isinstance(data, dict) or data.get(key) is None:
            raise ResolveError(f"response has no {'.'.join(keys)}")
        data = data[key]
    return data


def _arg(pattern: re.Pattern[str], arg: str, what: str) -> str:
    if not pattern.fullmatch(arg):
        raise ResolveError(f"{arg!r} is not {what}")
    return arg


def _gh(name: str, repo: str, path: str = "") -> tuple[Any, Message]:
    repo = _arg(REPO, repo, "owner/repo")
    return get_json(f"https://{GITHUB}/repos/{repo}{path}", HOSTS[name])


def gh_stars(repo: str, base: Path) -> int:
    return int(_pick(_gh("gh:stars", repo)[0], "stargazers_count"))


def gh_release(repo: str, base: Path) -> str:
    return str(_pick(_gh("gh:release", repo, "/releases/latest")[0], "tag_name"))


def gh_contributors(repo: str, base: Path) -> int:
    """One contributor per page: the `last` page number is the count."""
    data, reply = _gh("gh:contributors", repo, "/contributors?per_page=1&anon=true")
    if last := LAST_PAGE.search(reply.get("Link", "")):
        return int(last.group(1))
    return len(data) if isinstance(data, list) else 0


def gh_views(repo: str, base: Path) -> int:
    """Views in the last 14 days; GitHub shows traffic only to a token with push access."""
    if not _token():
        raise ResolveError(f"gh:views needs {TOKEN_ENV} (a token with push access)")
    return int(_pick(_gh("gh:views", repo, "/traffic/views")[0], "count"))


def _npm(pkg: str) -> str:
    return urllib.parse.quote(_arg(NPM, pkg, "an npm package name"), safe="@/")


def npm_version(pkg: str, base: Path) -> str:
    url = f"https://registry.npmjs.org/{_npm(pkg)}/latest"
    return str(_pick(get_json(url, HOSTS["npm:version"])[0], "version"))


def npm_downloads(pkg: str, base: Path) -> int:
    url = f"https://api.npmjs.org/downloads/point/last-week/{_npm(pkg)}"
    return int(_pick(get_json(url, HOSTS["npm:downloads"])[0], "downloads"))


def pypi_version(pkg: str, base: Path) -> str:
    url = f"https://pypi.org/pypi/{_arg(PYPI, pkg, 'a PyPI project name')}/json"
    return str(_pick(get_json(url, HOSTS["pypi:version"])[0], "info", "version"))


for _name, _doc, _argument, _fetch in (
    ("gh:stars", "GitHub stars.", "owner/repo", gh_stars),
    ("gh:release", "Latest GitHub release tag.", "owner/repo", gh_release),
    ("gh:contributors", "GitHub contributor count.", "owner/repo", gh_contributors),
    ("gh:views", "GitHub views, last 14 days (needs GITHUB_TOKEN).", "owner/repo", gh_views),
    ("npm:version", "Latest npm version.", "package", npm_version),
    ("npm:downloads", "npm downloads, last week.", "package", npm_downloads),
    ("pypi:version", "Latest PyPI version.", "package", pypi_version),
):
    register(Resolver(_name, _doc, _argument, ", ".join(HOSTS[_name]), _fetch, network=True))
