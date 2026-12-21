"""Fixture plugin: one entry of every kind the plugin API takes (v0.6 R42)."""

import datetime as dt
from typing import Any

from reelspec.actions import Action
from reelspec.backgrounds import Background
from reelspec.elements import Element
from reelspec.model import Finding
from reelspec.plugins import Api, Check
from reelspec.presets import Preset
from reelspec.resolvers import Resolver

reelspec_api = 1

NAMES = {
    "element": "ticket",
    "action": "stamp",
    "background": "confetti",
    "transition": "curtain",
    "resolver": "tickets:",
    "check": "ticket-text",
    "preset": "ticket-square",
}


def _check(board: dict[str, Any]) -> list[Finding]:
    return [
        Finding(f"/scenes/{i}", "W-TICKET", "warning", "a ticket without a fill colour")
        for i, scene in enumerate(board["scenes"])
        for el in scene.get("canvas", {}).get("elements", [])
        if el.get("type") == "ticket" and not el.get("fill")
    ]


def reelspec_plugin(api: Api) -> None:
    text = {"type": "string"}
    api.element(
        Element(
            name="ticket",
            doc="A ticket stub with one line of text.",
            schema={
                "type": "object",
                "required": ["text"],
                "properties": {"text": text, "fill": text},
            },
            actions=("fade-in", "stamp"),
            size=(320, 120),
            example={"type": "ticket", "text": "ADMIT ONE"},
            style_keys=("radius", "fill"),
            measure=lambda el: (320, 120),
        ),
        js="ticket.js",
    )
    api.action(
        Action("stamp", "Press the ticket down once.", {"type": "object"}, 0.5), js="ticket.js"
    )
    api.background(Background("confetti", 0.1, "Confetti falling slowly.", {}))
    api.transition("curtain", "A curtain closing over the old scene.", js="ticket.js")
    api.resolver(
        Resolver("tickets:", "Tickets sold.", "event name", "fixture", lambda arg, base: 42)
    )
    api.check(Check("ticket-text", "A ticket needs a fill colour.", _check))
    api.preset(
        Preset(
            name="ticket-square",
            size=(800, 800),
            fps=15,
            gif_width=600,
            budget_bytes=4_000_000,
            safe_area=(0, 0, 0, 0),
            outputs=("gif",),
            source="fixture",
            verified=dt.date(2026, 12, 21),
        )
    )
