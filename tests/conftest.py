"""Tests draw every frame: a frame kept from an earlier run would hide a change.
`test_reuse.py` turns reuse on, with a cache of its own. Frames come as screenshots, which have
hashes to compare; `test_film.py` turns the film on."""

import os

os.environ.setdefault("REELSPEC_REUSE", "0")
os.environ.setdefault("REELSPEC_FILM", "0")
os.environ.setdefault("REELSPEC_TRUST", "1")  # `test_trust.py` takes it away
