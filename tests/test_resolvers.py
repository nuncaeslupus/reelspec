"""Resolver registry, local resolvers (`count:`, `json:`, `env:`), the cache and `--offline`.

Gate: `resolver_fixture_mismatches == 0`: every from-string in
`tests/fixtures/resolvers/expected.yaml` resolves, against `board/`, to its expected value.
"""

import json
import os
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import resolvers, vars
from reelspec.cli import main
from reelspec.resolve import resolve
from reelspec.resolvers import RESOLVERS, Resolver

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "resolvers"
BOARD_DIR = FIXTURES / "board"
EXPECTED: dict[str, Any] = yaml.safe_load((FIXTURES / "expected.yaml").read_text())


def resolver_fixture_mismatches() -> list[str]:
    os.environ["REELSPEC_TEST_RESOLVER"] = "from-env"
    try:
        with resolvers.session(BOARD_DIR, offline=True):
            got = {spec: _value(spec) for spec in EXPECTED}
    finally:
        del os.environ["REELSPEC_TEST_RESOLVER"]
    return [
        f"{spec}: {got[spec]!r} != {want!r}" for spec, want in EXPECTED.items() if got[spec] != want
    ]


def _value(spec: str) -> Any:
    try:
        return vars.resolve_source(spec)
    except vars.ResolveError as exc:
        return f"ResolveError: {exc}"


def test_local_resolvers_match_fixtures() -> None:
    mismatches = resolver_fixture_mismatches()
    print(f"resolver_fixture_mismatches={len(mismatches)} over {len(EXPECTED)} fixtures")
    assert mismatches == []


def _board(**vars_: Any) -> dict[str, Any]:
    text = " ".join(f"{{{{{n}}}}}" for n in vars_)
    return {"version": 1, "title": "t", "vars": vars_, "scenes": [{"title": {"text": text}}]}


def test_board_vars_resolve_through_registry() -> None:
    raw = _board(
        shots={"from": "count:assets/*.png", "type": "number"},
        passed={
            "from": "json:reports/tests.json#/summary/passed",
            "type": "number",
            "format": "grouped",
        },
    )
    res = resolve(raw, BOARD_DIR)
    assert res.ok, res.findings
    assert res.board["scenes"][0]["title"]["text"] == "2 1,234"


@pytest.mark.parametrize(
    "spec",
    [
        "count:../*.yaml",
        "count:/etc/*",
        "count:assets/../../*.yaml",
        "json:../expected.yaml",
        "json:/etc/hostname",
        "json:reports/../../expected.yaml#/x",
    ],
)
def test_file_resolver_refuses_outside_paths(spec: str) -> None:
    res = resolve(_board(x={"from": spec}), BOARD_DIR)
    assert [(f.code, f.pointer) for f in res.findings] == [("E-VAR-RESOLVE", "/vars/x/from")]
    assert "outside" in res.findings[0].message


def test_file_resolver_refuses_symlink_out(tmp_path: Path) -> None:
    board, outside = tmp_path / "board", tmp_path / "secret.json"
    board.mkdir()
    outside.write_text('{"k": 1}')
    (board / "link.json").symlink_to(outside)
    (board / "dir").symlink_to(tmp_path)
    with resolvers.session(board, offline=True):
        for spec in ("json:link.json#/k", "count:dir/*.json"):
            with pytest.raises(vars.ResolveError, match="outside"):
                vars.resolve_source(spec)


@pytest.mark.parametrize(
    ("spec", "reason"),
    [
        ("json:reports/missing.json", "cannot read"),
        ("json:reports/tests.json#/summary/nope", "no value at"),
        ("json:reports/tests.json#/summary/suites/9", "no value at"),
        ("env:REELSPEC_SURELY_UNSET_VAR", "not set"),
        ("nope:stars owner/tabby", "no resolver"),
    ],
)
def test_resolver_failures_carry_reason(spec: str, reason: str) -> None:
    res = resolve(_board(x={"from": spec}), BOARD_DIR)
    assert [f.code for f in res.findings] == ["E-VAR-RESOLVE"]
    assert reason in res.findings[0].message


@pytest.fixture
def fake_net(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """A network resolver `fake:n` that records each fetch and returns the next count."""
    calls: list[str] = []

    def fetch(arg: str, base: Path) -> Any:
        calls.append(arg)
        return len(calls)

    res = Resolver("fake:n", "test", "anything", "example.org", fetch, network=True)
    monkeypatch.setitem(RESOLVERS, "fake:n", res)
    yield calls


def _cache(board: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((board / ".reelspec" / "cache.json").read_text())
    return data


def _text(raw: dict[str, Any], base: Path) -> str:
    return str(resolve(raw, base).board["scenes"][0]["title"]["text"])


def test_network_results_cached_with_ttl(tmp_path: Path, fake_net: list[str]) -> None:
    raw = _board(n={"from": "fake:n abc"})
    assert _text(raw, tmp_path) == "1"
    assert _text(raw, tmp_path) == "1"  # fresh in the cache: no second fetch
    entry = _cache(tmp_path)["fake:n abc"]
    assert entry["value"] == 1 and abs(entry["fetched"] - time.time()) < 60
    stale = {**raw, "defaults": {"var_ttl": 0}}
    assert _text(stale, tmp_path) == "2"
    assert fake_net == ["abc", "abc"]


def test_offline_uses_cache_or_fallback(tmp_path: Path, fake_net: list[str]) -> None:
    raw = _board(n={"from": "fake:n abc", "fallback": 7})
    assert resolve(raw, tmp_path, font_mode="offline").board["scenes"][0]["title"]["text"] == "7"
    no_fallback = _board(n={"from": "fake:n abc"})
    res = resolve(no_fallback, tmp_path, font_mode="offline")
    assert [f.code for f in res.findings] == ["E-VAR-RESOLVE"]
    assert "offline" in res.findings[0].message
    assert fake_net == []
    resolve(raw, tmp_path)  # online: fetch once, cache it
    expired = {**raw, "defaults": {"var_ttl": 0}}
    assert (
        resolve(expired, tmp_path, font_mode="offline").board["scenes"][0]["title"]["text"] == "1"
    )  # stale cache beats fallback
    assert fake_net == ["abc"]


def test_local_and_env_results_never_cached(tmp_path: Path) -> None:
    os.environ["REELSPEC_TEST_RESOLVER"] = "secret"
    try:
        resolve(_board(x={"from": "env:REELSPEC_TEST_RESOLVER"}, y={"from": "count:*"}), tmp_path)
    finally:
        del os.environ["REELSPEC_TEST_RESOLVER"]
    assert not (tmp_path / ".reelspec").exists()


def test_session_restores_hook() -> None:
    before = vars.resolve_source
    with resolvers.session(BOARD_DIR):
        assert vars.resolve_source is not before
    assert vars.resolve_source is before


def test_scenes_and_describe_list_resolvers(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scenes", "--kind", "resolver"]) == 0
    listed = capsys.readouterr().out
    for name in ("count:", "json:", "env:"):
        assert name in listed
    assert main(["describe", "json:", "--json"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["resolver"] == "json:" and info["network"] is False and info["argument"]
    assert main(["describe", "count"]) == 0
    assert "count:" in capsys.readouterr().out


def test_env_only_reads_reelspec_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "hunter2-value")
    res = resolve(_board(x={"from": "env:GITHUB_TOKEN"}), BOARD_DIR)
    assert [f.code for f in res.findings] == ["E-VAR-RESOLVE"]
    assert "REELSPEC_" in res.findings[0].message
    assert "hunter2" not in res.findings[0].message


def test_unwritable_cache_still_resolves(tmp_path: Path, fake_net: list[str]) -> None:
    (tmp_path / ".reelspec").write_text("not a directory")  # mkdir fails with OSError
    assert _text(_board(n={"from": "fake:n abc"}), tmp_path) == "1"


def test_fetch_errors_become_resolve_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fetch(arg: str, base: Path) -> Any:
        raise OSError("connection refused")

    monkeypatch.setitem(RESOLVERS, "bad:n", Resolver("bad:n", "t", "x", "e.org", fetch, True))
    res = resolve(_board(n={"from": "bad:n abc"}), tmp_path)
    assert [f.code for f in res.findings] == ["E-VAR-RESOLVE"]
    assert "connection refused" in res.findings[0].message
    fallback = _board(n={"from": "bad:n abc", "fallback": 3})
    assert resolve(fallback, tmp_path).board["scenes"][0]["title"]["text"] == "3"
