"""How the CLI prints findings (`cli._told`)."""

from reelspec.cli import _told
from reelspec.model import Finding


def test_the_same_finding_on_a_list_s_items_is_one_line() -> None:
    labels = [Finding(f"/scenes/0/labels/{i}", "E-FONT-MIN", "error", "small") for i in range(24)]
    other = Finding("/scenes/0/labels/3", "E-FONT-MIN", "error", "smaller")
    assert _told([*labels, labels[0], other]) == [
        "error E-FONT-MIN /scenes/0/labels/0: small (and 23 more like it, to /scenes/0/labels/23)",
        "error E-FONT-MIN /scenes/0/labels/3: smaller",
    ]
    assert _told([Finding("", "E-YAML", "error", "bad")]) == ["error E-YAML /: bad"]
    scenes = [Finding(f"/scenes/{i}", "W-X", "warning", "same") for i in (0, 3)]
    apart = [Finding(f"/scenes/{i}/text", "W-X", "warning", "same") for i in (0, 3)]
    assert len(_told(scenes)) == len(_told(apart)) == 2
