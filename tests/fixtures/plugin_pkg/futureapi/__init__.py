"""Fixture plugin written for a later plugin API than this reelspec has."""

from reelspec.plugins import Api

reelspec_api = 2


def reelspec_plugin(api: Api) -> None:
    raise AssertionError("never called: the api version does not match")
