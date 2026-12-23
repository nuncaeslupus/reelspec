"""Palettes (`palettes.py`, spec section 5, "v0.6 contracts", R37).

A palette names a few source colours; every role, for each tone, and the ramps derive from
them in OKLCH. Gate: `contrast_failures == 0` over every built-in palette and both tones.
"""

from pathlib import Path

import pytest
import yaml

from reelspec import palettes
from reelspec.cli import main
from reelspec.resolve import resolve

PAIRS = [(p, t) for p in palettes.builtin_names() for t in palettes.TONES]


def test_oklch_round_trips_reference_values() -> None:
    # reference values from the OKLab paper's sRGB conversions (white, black, pure red)
    assert palettes.to_oklch("#ffffff")[0] == pytest.approx(1.0, abs=1e-3)
    assert palettes.to_oklch("#000000")[0] == pytest.approx(0.0, abs=1e-3)
    lum, chroma, hue = palettes.to_oklch("#ff0000")
    assert (lum, chroma, hue) == pytest.approx((0.62796, 0.25768, 29.2339), abs=2e-3)
    for hex_ in ("#0b5fff", "#ff8a00", "#5b6472", "#123456"):
        assert palettes.from_oklch(*palettes.to_oklch(hex_)) == hex_


def test_palette_builtins_are_at_least_16_with_doc_and_tags() -> None:
    names = palettes.builtin_names()
    assert len(names) >= 16
    for name in names:
        entry = palettes.builtin(name)
        assert entry["doc"] and entry["tags"], name
        assert palettes.check_palette(entry, f"/palettes/{name}") == [], name


def test_palette_derive_all_builtins_both_tones_meet_contrast() -> None:
    failures = palettes.contrast_failures()
    print(f"contrast_failures == {len(failures)}")
    assert failures == []
    for name, tone in PAIRS:
        roles, found = palettes.derive(palettes.builtin(name), tone)
        assert found == []
        assert palettes.contrast(roles["ink"], roles["bg"]) >= 7, (name, tone)
        assert palettes.contrast(roles["dim"], roles["bg"]) >= 4.5, (name, tone)
        assert palettes.contrast(roles["accent"], roles["bg"]) >= 3, (name, tone)
        assert set(palettes.ROLES) <= set(roles)


def test_palette_tones_differ_and_bg_follows_tone() -> None:
    light, _ = palettes.derive(palettes.builtin("ocean"), "light")
    dark, _ = palettes.derive(palettes.builtin("ocean"), "dark")
    assert palettes.to_oklch(light["bg"])[0] > 0.9 > 0.3 > palettes.to_oklch(dark["bg"])[0]


def test_palette_ramp_step_reference_resolves() -> None:
    entry = palettes.builtin("ocean")
    roles, _ = palettes.derive(entry, "light")
    step = {s: palettes.resolve_color(f"primary.{s}", entry, "light") for s in (200, 300, 400)}
    assert all(step.values())
    lum = {s: palettes.to_oklch(str(v))[0] for s, v in step.items()}
    assert lum[200] > lum[300] > lum[400]
    assert palettes.resolve_color("accent", entry, "light") == roles["accent"]
    assert palettes.resolve_color("neutral.100", entry, "dark") is not None
    assert palettes.resolve_color("white", entry, "dark") == "#ffffff"
    assert palettes.resolve_color("rgba(0, 0, 0, .3)", entry, "dark") == "rgba(0, 0, 0, .3)"
    assert palettes.resolve_color("primary.333", entry, "light") is None
    assert palettes.resolve_color("not-a-colour", entry, "light") is None


def test_palette_roles_override_and_derivation_reads_it() -> None:
    entry = {**palettes.builtin("ocean"), "roles": {"bg": "white", "accent": "primary.700"}}
    roles, found = palettes.derive(entry, "dark")
    assert found == []
    assert roles["bg"] == "#ffffff"
    assert roles["accent"] == palettes.resolve_color("primary.700", entry, "dark")
    assert palettes.contrast(roles["ink"], roles["bg"]) >= 7  # ink derived against the new bg


def test_palette_bad_colour_gives_e_palette() -> None:
    found = palettes.check_palette({"primary": "#zzz", "accents": ["teal", 3]}, "/theme/palette")
    assert [f.code for f in found] == ["E-PALETTE", "E-PALETTE"]
    assert found[0].pointer == "/theme/palette/primary"
    assert found[1].pointer == "/theme/palette/accents/1"
    assert palettes.check_palette({"secondary": "#fff"}, "/p")[0].code == "E-PALETTE"


def test_palette_unreachable_contrast_gives_e_palette() -> None:
    entry = {"primary": "#0b5fff", "roles": {"bg": "#777777", "panel": "#777777"}}
    _, found = palettes.derive(entry, "light")
    assert any(f.code == "E-PALETTE" and "ink" in f.message for f in found)


def test_palette_from_two_colours_writes_valid_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "palettes" / "brand.yaml"
    assert main(["palette", "from", "#0b5fff,#ff8a00", "-o", str(out)]) == 0
    data = yaml.safe_load(out.read_text())
    entry = data["brand"]
    assert entry["primary"] == "#0b5fff" and entry["secondary"] == "#ff8a00"
    assert palettes.check_palette(entry, "/brand") == []
    for tone in palettes.TONES:
        roles, found = palettes.derive(entry, tone)
        assert found == [] and palettes.contrast(roles["ink"], roles["bg"]) >= 7
    printed = capsys.readouterr().out
    assert "accent" in printed and "light" in printed and "dark" in printed


def test_palette_from_grey_goes_to_neutral_and_bad_colour_exits_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["palette", "from", "#0b5fff,#6b6b6b"]) == 0
    entry = next(iter(yaml.safe_load(capsys.readouterr().out).values()))
    assert entry["neutral"] == "#6b6b6b" and "secondary" not in entry
    assert main(["palette", "from", "#0b5fff,nope"]) == 2
    assert "E-PALETTE" in capsys.readouterr().err


GROUNDS = ["#e4001b", "#f40009", "#ffda1a", "#1db954", "#0b1f4b", "#777777", "#ffffff", "#000000"]


@pytest.mark.parametrize("ground", GROUNDS)
def test_palette_brand_ground_keeps_the_colour_and_reads(ground: str) -> None:
    for extra in ({}, {"secondary": "#0058a3"}):
        entry = {"primary": ground, "bg": "primary", **extra}
        assert palettes.check_palette(entry, "/p") == []
        for tone in palettes.TONES:
            roles, found = palettes.derive(entry, tone)
            assert found == [] and roles["bg"] == ground
            for on in (roles["bg"], roles["panel"]):
                for role in ("ink", "dim", "k", "s", "n"):
                    assert palettes.contrast(roles[role], on) >= 4.5, (role, on)
                for role in ("accent", "accent2"):
                    assert palettes.contrast(roles[role], on) >= 3, (role, on)
            assert palettes.contrast("#ffffff", roles["userBubble"]) >= 4.5


def test_palette_brand_ground_takes_the_second_colour_as_accent() -> None:
    entry = {"primary": "#0058A3", "secondary": "#FFDA1A", "bg": "secondary"}
    roles, _ = palettes.derive(entry, "dark")
    assert (roles["bg"], roles["accent"], roles["ink"]) == ("#ffda1a", "#0058a3", "#000000")
    # a role set by hand still wins
    roles, _ = palettes.derive({**entry, "roles": {"ink": "primary"}}, "dark")
    assert roles["ink"] == "#0058a3"


def test_palette_one_colour_brand_ground_has_two_accents_to_tell_apart() -> None:
    roles, _ = palettes.derive({"primary": "#e4001b", "bg": "primary"}, "light")
    assert (roles["accent"], roles["accent2"]) == ("#ffffff", "#000000")


def test_palette_bad_ground_gives_e_palette() -> None:
    for bad in ("nope", "primary.333", "rgba(0, 0, 0, .3)", 3):
        found = palettes.check_palette({"primary": "#0b5fff", "bg": bad}, "/p")
        assert [(f.code, f.pointer) for f in found] == [("E-PALETTE", "/p/bg")], bad


def test_palette_from_bg_writes_the_ground_and_refuses_a_bad_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["palette", "from", "#e4001b", "--bg", "primary"]) == 0
    out = capsys.readouterr()
    assert next(iter(yaml.safe_load(out.out).values()))["bg"] == "primary"
    assert "bg=#e4001b" in out.err
    assert main(["palette", "from", "#e4001b", "--bg", "nope"]) == 2
    assert "E-PALETTE /bg" in capsys.readouterr().err


@pytest.mark.parametrize("step", ["\u00b2", "\u0663\u0660\u0660", "0300", "x"])
def test_palette_ramp_step_takes_only_its_own_names(step: str) -> None:
    assert palettes.resolve_color(f"primary.{step}", {"primary": "#0b5fff"}, "light") is None


def test_palette_from_output_is_found_by_name_without_a_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".git").mkdir()  # no reelspec.toml above this
    out = tmp_path / "palettes" / "acme.yaml"
    assert main(["palette", "from", "#0b5fff", "-o", str(out)]) == 0
    assert "`palette: acme`" in capsys.readouterr().err
    board = {
        "version": 1,
        "title": "t",
        "theme": {"name": "calm", "palette": "acme"},
        "scenes": [{"title": {"text": "Hi"}}],
    }
    got = resolve(board, tmp_path)
    assert [f for f in got.findings if f.severity == "error"] == []
    roles, _ = palettes.derive({"primary": "#0b5fff"}, "light")
    assert got.board["theme"]["accent"] == roles["accent"]
    assert any("palettes/acme.yaml" in f.message for f in got.findings if f.code == "I-LOOK")
    # elsewhere the command names the file
    assert main(["palette", "from", "#0b5fff", "-o", str(tmp_path / "brand.yaml")]) == 0
    assert "`palette: brand.yaml`" in capsys.readouterr().err
