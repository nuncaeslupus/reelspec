"""Where the night is: the `night` of a `map`. The sun's place comes from the date and the time
(NOAA's short formulas, good to about a minute), and from it the edge of the night at each
latitude and the time of sunset at a place."""

import datetime as dt
import math
from collections.abc import Callable, Sequence
from zoneinfo import ZoneInfo

XY = tuple[float, float]
SUNSET = -0.833  # degrees of the sun's centre at sunset: its half width, and the air's bending
DUSK = (SUNSET, -3.0, -6.0)  # the night comes on in these steps, down to the end of twilight
ROWS = 24  # latitudes at which its edge is worked out
FRAMES = 12  # moments worked out; the page moves the edge evenly between two of them


def minutes(clock: str) -> float | None:
    """`17:30` as minutes of the day, or None."""
    hour, _, minute = clock.partition(":")
    if not (hour.isdigit() and minute.isdigit() and len(minute) == 2):
        return None
    found = int(hour) * 60 + int(minute)
    return found if int(minute) < 60 and found <= 24 * 60 else None


def clock(at: float) -> str:
    """Minutes of the day as `17:30`, to the nearest one."""
    whole = round(at) % (24 * 60)
    return f"{whole // 60}:{whole % 60:02d}"


def ahead(zone: float | str, day: dt.date) -> float | None:
    """How many hours a clock of `zone` (hours, or a name as Europe/Madrid) is ahead of UTC in the
    evening of `day`; None for a name that is not known here."""
    if not isinstance(zone, str):
        return float(zone)
    try:
        off = dt.datetime.combine(day, dt.time(18), ZoneInfo(zone)).utcoffset()
    except (KeyError, ValueError, OSError):
        return None
    return off.total_seconds() / 3600 if off is not None else None


def seen(to_px: Callable[[float, float], XY | None], size: XY) -> tuple[float, float, float, float]:
    """West, south, east, north of what a map of `size` px shows, and a little more."""
    found = [
        (lon, lat)
        for lon in range(-180, 181, 2)
        for lat in range(-88, 89, 2)
        if (p := to_px(lon, lat)) and -20 <= p[0] <= size[0] + 20 and -20 <= p[1] <= size[1] + 20
    ] or [(0, 0)]
    lons, lats = [p[0] for p in found], [p[1] for p in found]
    return max(-180, min(lons) - 4), max(-89, min(lats) - 4), min(180, max(lons) + 4), min(
        89, max(lats) + 4
    )  # fmt: skip


def sun(day: dt.date, utc: float) -> XY:
    """The longitude and latitude the sun stands over at `utc` minutes of `day`."""
    turn = 2 * math.pi / 365 * (day.timetuple().tm_yday - 1 + (utc / 60 - 12) / 24)
    c, s = math.cos, math.sin
    late = 229.18 * (
        0.000075 + 0.001868 * c(turn) - 0.032077 * s(turn)
        - 0.014615 * c(2 * turn) - 0.040849 * s(2 * turn)
    )  # fmt: skip
    tilt = (
        0.006918 - 0.399912 * c(turn) + 0.070257 * s(turn) - 0.006758 * c(2 * turn)
        + 0.000907 * s(2 * turn) - 0.002697 * c(3 * turn) + 0.00148 * s(3 * turn)
    )  # fmt: skip
    return -(utc + late) / 4 + 180, math.degrees(tilt)


def half_day(lat: float, tilt: float, height: float = SUNSET) -> float:
    """How many degrees of longitude on each side of the sun see it above `height`: 0 to 180."""
    a, b = math.radians(lat), math.radians(tilt)
    across = math.cos(a) * math.cos(b)
    x = (math.sin(math.radians(height)) - math.sin(a) * math.sin(b)) / max(across, 1e-9)
    return math.degrees(math.acos(max(-1.0, min(1.0, x))))


def sunset(day: dt.date, lon: float, lat: float, zone: float) -> float | None:
    """The minute of the day, by a clock `zone` hours ahead of UTC, at which the sun sets; None
    where it does not."""
    at = 18 * 60 - lon * 4  # by UTC
    for _ in range(4):
        over, tilt = sun(day, at)
        wide = half_day(lat, tilt)
        if wide in (0.0, 180.0):
            return None
        at += ((over + wide - lon + 180) % 360 - 180) * 4
    return at + zone * 60


def edges(
    day: dt.date,
    span: tuple[float, float],
    box: tuple[float, float, float, float],
    to_px: Callable[[float, float], XY | None],
) -> list[list[str]]:
    """The night over the west, south, east, north `box`, for each step of dusk its outline at
    `FRAMES` + 1 even moments of `span` (minutes by UTC), as points for an SVG polygon."""
    west, south, east, north = box
    rows = [south + (north - south) * k / ROWS for k in range(ROWS + 1)]
    out: list[list[str]] = []
    for height in DUSK:
        shapes = []
        for n in range(FRAMES + 1):
            over, tilt = sun(day, span[0] + (span[1] - span[0]) * n / FRAMES)
            mid = (west + east) / 2
            over += 360 * round((mid - over) / 360)  # the noon nearest to the map
            shape: list[XY | None] = []
            for turn in (-360, 0):  # the night before that noon, and the one after it
                sides: Sequence[list[XY | None]] = ([], [])
                for lat in rows:
                    wide = half_day(lat, tilt, height)
                    for side, lon in zip(sides, (wide, 360 - wide), strict=True):
                        side.append(to_px(min(east, max(west, over + turn + lon)), lat))
                shape += [*sides[0], *reversed(sides[1])]
            shapes.append(" ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in shape if p))
        out.append(shapes)
    return out
