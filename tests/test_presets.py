import datetime as dt

import pytest

from reelspec.presets import Preset, load_presets, preset

REQUIRED_NAMES = {
    "readme-gif",
    "readme-mp4",
    "github-social",
    "youtube",
    "youtube-shorts",
    "instagram-reels",
    "tiktok",
    "x",
    "linkedin",
    "instagram-square",
    "instagram-portrait",
    "product-hunt",
    "chrome-screenshot",
    "chrome-promo-small",
    "chrome-promo-marquee",
    "firefox-amo",
    "app-store-preview",
    "google-play-feature",
    "google-play-video",
    "blog-wide",
    "blog-1360",
    "blog-square",
    "blog-walkthrough",
}


def test_presets_every_entry_has_source_and_verified() -> None:
    presets = load_presets()
    assert presets.keys() >= REQUIRED_NAMES
    sourced = ("https://", "spec ")
    missing_source = [n for n, p in presets.items() if not p.source.startswith(sourced)]
    assert missing_source == [], missing_source
    for name, p in presets.items():
        assert isinstance(p.verified, dt.date), name
        w, h = p.size
        assert w > 0 and h > 0, name
        assert p.fps > 0, name
        assert p.budget_bytes > 0, name
        assert len(p.safe_area) == 4 and all(v >= 0 for v in p.safe_area), name
        assert p.safe_area[0] + p.safe_area[2] < h and p.safe_area[1] + p.safe_area[3] < w, name
        assert 0 < p.gif_width <= w, name
        assert p.outputs and set(p.outputs) <= {"gif", "mp4", "png"}, name
        if {"gif", "mp4"} & set(p.outputs):
            assert p.max_seconds is not None and p.max_seconds > 0, name


def test_readme_gif_matches_contract() -> None:
    p = preset("readme-gif")
    assert isinstance(p, Preset)
    assert p.gif_width == 800 and p.budget_bytes <= 5_000_000


def test_unknown_preset_raises() -> None:
    with pytest.raises(KeyError):
        preset("nope")
