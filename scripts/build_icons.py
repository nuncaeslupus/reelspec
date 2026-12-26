"""Makes src/reelspec/assets/lucide.json: every Lucide icon, for the `icon` element.

    python scripts/build_icons.py PACKAGE

PACKAGE is the folder of an unpacked lucide-static (npm, ISC); copy its LICENSE to
LICENSES/lucide.txt with a new version.
"""

import json
import sys
from pathlib import Path

OUT = Path(__file__).parents[1] / "src" / "reelspec" / "assets" / "lucide.json"
RENAMED = {"trash-2": "trash"}  # names of an older Lucide that boards may use

if __name__ == "__main__":
    package = Path(sys.argv[1])
    nodes, tags, about = (
        json.loads((package / f).read_text(encoding="utf-8"))
        for f in ("icon-nodes.json", "tags.json", "package.json")
    )
    icons = {name: [nodes[name], " ".join(tags.get(name, []))] for name in sorted(nodes)}
    data = {
        "source": f"lucide-static {about['version']} (https://lucide.dev)",
        "license": "ISC",
        "license_file": "LICENSES/lucide.txt",
        "renamed": {old: new for old, new in RENAMED.items() if old not in icons},
        "icons": icons,  # name -> [[tag, attrs], ...], the words it is found by
    }
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    OUT.write_text(text + "\n", encoding="utf-8")
