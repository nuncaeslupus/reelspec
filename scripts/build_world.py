"""Makes src/reelspec/assets/world.json: the country outlines of the `map` element.

    python scripts/build_world.py countries-50m.json ne_50m_admin_0_countries.geojson OUT

The first is world-atlas' (Natural Earth 1:50m, public domain, as TopoJSON by Michael Bostock,
ISC licence); the second is Natural Earth's own, for the codes, names and continents.
"""

import json
import sys
from pathlib import Path

GRID = 20000  # steps across the 360 degrees: about 2 km at the equator
STEP = 360 / GRID
NO_CODE = {"Kosovo": "XK", "N. Cyprus": "XN", "Somaliland": "XS"}
CONTINENTS = {
    "Europe": "EU",
    "Asia": "AS",
    "Africa": "AF",
    "North America": "NA",
    "South America": "SA",
    "Oceania": "OC",
    "Antarctica": "AN",
}
ISLANDS = {"IO": "AS", "MV": "AS", "SC": "AF", "MU": "AF", "SH": "AF", "GS": "SA"}
ISLANDS |= {"TF": "AN", "HM": "AN"}  # "Seven seas (open ocean)" in Natural Earth


def lines(topology: dict) -> list[list[int]]:
    """Each arc as [x, y, dx, dy, ...] on the grid."""
    kx, ky = topology["transform"]["scale"]
    dx, dy = topology["transform"]["translate"]
    out = []
    for arc in topology["arcs"]:
        x = y = 0
        points: list[tuple[int, int]] = []
        for ax, ay in arc:
            x, y = x + ax, y + ay
            at = (round((x * kx + dx) / STEP), round((y * ky + dy) / STEP))
            if not points or at != points[-1]:
                points.append(at)
        points = points if len(points) > 1 else points * 2
        flat = [*points[0]]
        for a, b in zip(points, points[1:], strict=False):
            flat += [b[0] - a[0], b[1] - a[1]]
        out.append(flat)
    return out


def countries(topology: dict, facts: dict) -> dict[str, dict]:
    rows = [f["properties"] for f in facts["features"]]
    by_name = {p["NAME"]: p for p in rows}
    by_number = {p["ISO_N3_EH"]: p for p in rows if p["ISO_N3_EH"] != "-99"}
    out: dict[str, dict] = {}
    for shape in topology["objects"]["countries"]["geometries"]:
        name = shape["properties"]["name"]
        p = by_name.get(name) or by_number.get(shape.get("id"))
        code = p and (NO_CODE.get(name) or p["ISO_A2_EH"])
        if not code or code == "-99" or code in out:
            print("left out:", name)
            continue
        polygons = shape["arcs"] if shape["type"] == "MultiPolygon" else [shape["arcs"]]
        if code == "AQ":  # its coast goes round the pole, and is given as a hole
            polygons = [[ring] for polygon in polygons for ring in polygon]
        out[code] = {
            "name": p["NAME_LONG"],
            "short": name,
            "a3": p["ISO_A3_EH"].replace("-99", ""),
            "in": CONTINENTS.get(p["CONTINENT"]) or ISLANDS.get(code, ""),
            "at": [round(p["LABEL_X"], 2), round(p["LABEL_Y"], 2)],
            "polygons": polygons,
        }
    return out


if __name__ == "__main__":
    topology, facts = (json.loads(Path(f).read_text(encoding="utf-8")) for f in sys.argv[1:3])
    data = {"step": STEP, "arcs": lines(topology), "countries": countries(topology, facts)}
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    Path(sys.argv[3]).write_text(text, encoding="utf-8")
