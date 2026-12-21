"""Fixture pip package: the code parts of the openness fixture (v0.6 T15), one element,
action, background and preset, each drawn or used by `tests/fixtures/openness/board.yaml`."""

import datetime as dt

from reelspec.actions import Action
from reelspec.backgrounds import Background
from reelspec.elements import Element
from reelspec.plugins import Api
from reelspec.presets import Preset

reelspec_api = 1


def reelspec_plugin(api: Api) -> None:
    api.element(
        Element(
            name="seal",
            doc="A round seal with a short word.",
            schema={
                "type": "object",
                "required": ["text"],
                "properties": {"text": {"type": "string"}},
            },
            actions=("fade-in", "sway"),
            size=(160, 160),
            example={"type": "seal", "text": "NEW"},
            style_keys=("fill",),
        ),
        js="openkit.js",
    )
    api.action(
        Action("sway", "Rock the target side to side once.", {"type": "object"}, 0.6),
        js="openkit.js",
    )
    api.background(
        Background(
            "starfield",
            0.1,
            "Small stars twinkling over the base colour.",
            {"colors": ["bg", "accent"]},
        ),
        js="openkit.js",
    )
    api.preset(
        Preset(
            name="openkit-banner",
            size=(1200, 400),
            fps=15,
            gif_width=600,
            budget_bytes=4_000_000,
            safe_area=(0, 0, 0, 0),
            outputs=("gif",),
            source="openkit fixture",
            verified=dt.date(2026, 12, 21),
        )
    )
