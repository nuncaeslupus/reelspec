"""Network resolvers (`gh:*`, `npm:*`, `pypi:version`) against recorded responses.

Gate: `network_hosts_outside_allowlist == 0`: every request the resolvers make for the
recorded fixtures goes over HTTPS to one of that resolver's own hosts. No test here
touches the network: `net.transport` is replaced by a fake that serves
`tests/fixtures/resolvers/net/recorded.json`.
"""

import http.client
import io
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass, field
from email.message import Message
from http.client import HTTPMessage
from pathlib import Path
from typing import Any

import pytest

from reelspec import resolvers, vars
from reelspec.resolve import resolve
from reelspec.resolvers import RESOLVERS, net

RECORDED: dict[str, Any] = json.loads(
    (
        Path(__file__).resolve().parent / "fixtures" / "resolvers" / "net" / "recorded.json"
    ).read_text()
)
TOKEN = "ghp_TESTTOKEN0123456789abcdefSECRET"


@dataclass
class Fake:
    """Serves recorded responses; records (resolver, url, headers, timeout) per request."""

    responses: dict[str, Any]
    requests: list[tuple[str, str, dict[str, str], float]] = field(default_factory=list)
    current: str = ""
    error: Exception | None = None

    def __call__(self, req: urllib.request.Request, timeout: float) -> tuple[Message, bytes]:
        headers = {k.lower(): v for k, v in req.header_items()}
        self.requests.append((self.current, req.full_url, headers, timeout))
        if self.error is not None:
            raise self.error
        rec = self.responses.get(req.full_url)
        if rec is None:
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", Message(), None)
        msg = Message()
        for k, v in rec["headers"].items():
            msg[k] = v
        return msg, json.dumps(rec["body"]).encode()


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Iterator[Fake]:
    f = Fake(RECORDED["responses"])
    monkeypatch.setattr(net, "transport", f)
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    yield f


def _resolve_all(fake: Fake, base: Path) -> dict[str, Any]:
    got: dict[str, Any] = {}
    with resolvers.session(base):
        for spec in RECORDED["expected"]:
            fake.current = resolvers.split(spec)[0].name
            try:
                got[spec] = vars.resolve_source(spec)
            except vars.ResolveError as exc:
                got[spec] = f"ResolveError: {exc}"
    return got


def test_network_resolvers_match_recorded_responses(fake: Fake, tmp_path: Path) -> None:
    got = _resolve_all(fake, tmp_path)
    assert got == RECORDED["expected"]
    covered = {resolvers.split(spec)[0].name for spec in RECORDED["expected"]}
    network = {r.name for r in RESOLVERS.values() if r.network}
    assert network == set(net.HOSTS) == covered
    for name in network:
        assert RESOLVERS[name].describe()["network"] is True


def network_hosts_outside_allowlist(fake: Fake) -> list[str]:
    bad = []
    for name, url, _headers, timeout in fake.requests:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in net.HOSTS[name] or timeout > 10:
            bad.append(f"{name}: {url} (timeout {timeout})")
    return bad


def test_requests_stay_on_allowlisted_hosts(fake: Fake, tmp_path: Path) -> None:
    _resolve_all(fake, tmp_path)
    bad = network_hosts_outside_allowlist(fake)
    print(f"network_hosts_outside_allowlist={len(bad)} over {len(fake.requests)} recorded requests")
    assert fake.requests and bad == []


@pytest.mark.parametrize(
    "url",
    [
        "http://api.github.com/repos/owner/tabby",
        "https://evil.example/repos/owner/tabby",
        "https://api.github.com.evil.example/x",
        "https://user@api.github.com/x",
        "https://api.github.com:8443/x",
        "file:///etc/passwd",
    ],
)
def test_helper_refuses_other_hosts_and_schemes(fake: Fake, url: str) -> None:
    with pytest.raises(vars.ResolveError, match="not allowed"):
        net.get_json(url, ("api.github.com",))
    assert fake.requests == []


@pytest.mark.parametrize(
    "spec",
    [
        "gh:stars owner",
        "gh:stars ../../x/y",
        "gh:stars owner/tabby/../../users",
        "gh:stars owner/tabby?x=1",
        "npm:version ../tabby",
        "npm:version tabby/../../x",
        "pypi:version tabby/../x",
        "pypi:version ",
    ],
)
def test_bad_arguments_never_reach_the_network(fake: Fake, tmp_path: Path, spec: str) -> None:
    with resolvers.session(tmp_path), pytest.raises(vars.ResolveError):
        vars.resolve_source(spec)
    assert fake.requests == []


def test_redirects_stay_on_the_same_https_host() -> None:
    handler = net._SameHost()
    req = urllib.request.Request("https://api.github.com/repos/owner/old")
    hdrs = HTTPMessage()
    ok = handler.redirect_request(
        req, io.BytesIO(), 301, "Moved", hdrs, "https://api.github.com/repositories/101"
    )
    assert ok is not None and ok.full_url == "https://api.github.com/repositories/101"
    for target in ("https://evil.example/x", "http://api.github.com/x"):
        with pytest.raises(urllib.error.HTTPError):
            handler.redirect_request(req, io.BytesIO(), 302, "Found", hdrs, target)


def test_response_cap_and_bad_json(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://pypi.org/pypi/tabby/json"
    monkeypatch.setattr(
        net, "transport", lambda req, timeout: (Message(), b"x" * (net.MAX_BYTES + 1))
    )
    with pytest.raises(vars.ResolveError, match="larger than"):
        net.get_json(url, ("pypi.org",))
    monkeypatch.setattr(net, "transport", lambda req, timeout: (Message(), b"<html>"))
    with pytest.raises(vars.ResolveError, match="not JSON"):
        net.get_json(url, ("pypi.org",))


def _board(**vars_: Any) -> dict[str, Any]:
    text = " ".join(f"{{{{{n}}}}}" for n in vars_)
    return {"version": 1, "title": "t", "vars": vars_, "scenes": [{"title": {"text": text}}]}


def test_token_never_in_cache_or_findings(fake: Fake, tmp_path: Path) -> None:
    _resolve_all(fake, tmp_path)
    for name, url, headers, _ in fake.requests:
        host = urllib.parse.urlsplit(url).hostname
        assert ("authorization" in headers) == (host == "api.github.com"), (name, url)
        if host == "api.github.com":
            assert headers["authorization"] == f"Bearer {TOKEN}"
    cache = (tmp_path / ".reelspec" / "cache.json").read_text()
    assert TOKEN not in cache and "TESTTOKEN" not in cache

    # A failure whose text carries the token (e.g. echoed by a proxy) comes out redacted.
    fake.error = urllib.error.URLError(f"proxy said: Authorization: Bearer {TOKEN}")
    res = resolve(_board(s={"from": "gh:stars owner/other"}), tmp_path)
    assert [f.code for f in res.findings] == ["E-VAR-RESOLVE"]
    message = res.findings[0].message
    assert TOKEN not in message and "TESTTOKEN" not in message and "***" in message
    fake.error = urllib.error.HTTPError(
        "https://api.github.com/repos/owner/other", 403, f"rate limited {TOKEN}", Message(), None
    )
    res = resolve(_board(s={"from": "gh:stars owner/other"}), tmp_path)
    assert TOKEN not in res.findings[0].message and "403" in res.findings[0].message
    assert TOKEN not in (tmp_path / ".reelspec" / "cache.json").read_text()


def test_views_needs_token_and_others_work_without(
    fake: Fake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_TOKEN")
    res = resolve(_board(v={"from": "gh:views owner/tabby"}), tmp_path)
    assert [f.code for f in res.findings] == ["E-VAR-RESOLVE"]
    assert "GITHUB_TOKEN" in res.findings[0].message
    assert fake.requests == []
    with resolvers.session(tmp_path):
        assert vars.resolve_source("gh:stars owner/tabby") == 1234
    assert "authorization" not in fake.requests[0][2]


def _like_http_client(fake: Fake) -> Fake:
    """Validate headers the way http.client does, so its errors (which quote them) surface."""
    inner = fake.__call__

    def call(req: urllib.request.Request, timeout: float) -> tuple[Message, bytes]:
        for _, value in req.header_items():
            if value != value.strip() or "\n" in value:
                raise ValueError(f"Invalid header value {value.encode('latin-1')!r}")
            value.encode("latin-1")  # UnicodeEncodeError, like putheader
        return inner(req, timeout)

    return call  # type: ignore[return-value]


@pytest.mark.parametrize("token", ["abc\n", "ghp_bad\u00e9token", "ghp_\u20actoken"])
def test_malformed_token_never_leaks(
    fake: Fake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", token)
    monkeypatch.setattr(net, "transport", _like_http_client(fake))
    res = resolve(_board(s={"from": "gh:stars owner/tabby"}), tmp_path)
    secret = token.strip()
    for f in res.findings:
        assert secret not in f.message, f.message
    cache = tmp_path / ".reelspec" / "cache.json"
    assert not cache.exists() or secret not in cache.read_text()
    codes = [f.code for f in res.findings if f.code.startswith("E-VAR")]
    if token.strip().isascii():  # a stray newline is trimmed and the request goes through
        assert codes == [] and fake.requests[0][2]["authorization"] == "Bearer abc"
    else:  # refused before any request, without echoing the value
        assert codes == ["E-VAR-RESOLVE"] and fake.requests == []


def test_any_transport_error_is_redacted(fake: Fake, tmp_path: Path) -> None:
    fake.error = http.client.InvalidURL(f"bad header Bearer {TOKEN}")
    res = resolve(_board(s={"from": "gh:stars owner/other"}), tmp_path)
    assert [f.code for f in res.findings] == ["E-VAR-RESOLVE"]
    assert TOKEN not in res.findings[0].message and "InvalidURL" in res.findings[0].message


def test_fetch_redacts_token_from_any_resolver_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)

    def boom(arg: str, base: Path) -> Any:
        raise RuntimeError(f"leaked Bearer {TOKEN}")

    res = resolvers.Resolver("x:", "d", "a", "", boom, network=False)
    with pytest.raises(vars.ResolveError) as exc:
        resolvers._fetch(res, "a", tmp_path)
    assert TOKEN not in str(exc.value) and exc.value.__cause__ is None
