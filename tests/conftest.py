"""Tests draw every frame: a frame kept from an earlier run would hide a change.
`test_reuse.py` turns reuse on, with a cache of its own."""

import os

os.environ.setdefault("REELSPEC_REUSE", "0")
