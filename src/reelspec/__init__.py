"""reelspec: storyboards an agent can check, rendered to GIF and MP4."""

from importlib.metadata import version

__version__ = version("reelspec")

# The registry first: each element group module imports it, and it imports every group.
import reelspec.elements  # noqa: E402, F401
