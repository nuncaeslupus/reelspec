"""Atheris coverage-guided fuzz harness (also detected by OpenSSF Scorecard).

Run: uv run --with atheris python fuzz/fuzz_board.py -atheris_runs=100000

Contract: any text read as a storyboard either fails to parse with a YAML error or
is checked by `validate`, which returns findings and never raises.
"""

import sys

import atheris  # type: ignore[import-untyped, import-not-found, unused-ignore]
import yaml

with atheris.instrument_imports():
    from reelspec import model


def test_one_input(data: bytes) -> None:
    text = atheris.FuzzedDataProvider(data).ConsumeUnicodeNoSurrogates(4096)
    try:
        board = model._settle(yaml.load(text, model._Loader))  # noqa: S506 - SafeLoader subclass
    except (yaml.YAMLError, RecursionError):
        return
    findings = model.validate(board)
    assert isinstance(findings, list)


if __name__ == "__main__":
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()
