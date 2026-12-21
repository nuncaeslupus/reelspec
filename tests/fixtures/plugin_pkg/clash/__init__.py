"""Fixture plugin that registers a name the ticketing plugin already has."""

from reelspec.elements import Element
from reelspec.plugins import Api

reelspec_api = 1


def reelspec_plugin(api: Api) -> None:
    api.element(Element("ticket", "Another ticket.", {"type": "object"}, ()))
