"""Where the night is: the `night` of a `map`. The sun's place comes from the date and the time
(NOAA's short formulas, good to about a minute), and from it the time of sunset at a
place. The page (`runtime/night.js`) draws the edge of the night from the same numbers."""

import datetime as dt
import math
from collections.abc import Callable
from typing import Any
from zoneinfo import ZoneInfo

XY = tuple[float, float]
Json = dict[str, Any]
SUNSET = -0.833  # degrees of the sun's centre at sunset: its half width, and the air's bending
# the night comes on in steps too small to see, down to the end of twilight
DUSK = tuple(round(SUNSET + (-6.0 - SUNSET) * k / 17, 3) for k in range(18))
MOST = 14  # hours a clock can be ahead of UTC
CELLS = 40  # squares along a map's longer side, in which the page looks for its edge


def minutes(clock: float | str) -> float | None:
    """`17:30` as minutes of the day, or None. Without quotes YAML reads it as 1050: the same."""
    if not isinstance(clock, str):
        return clock if 0 <= clock <= 24 * 60 else None
    hour, _, minute = clock.partition(":")
    if len(clock) > 5 or not (
        clock.isascii() and hour.isdigit() and minute.isdigit() and len(minute) == 2
    ):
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
        return float(zone) if -MOST <= zone <= MOST else None
    try:
        off = dt.datetime.combine(day, dt.time(18), ZoneInfo(zone)).utcoffset()
    except (KeyError, ValueError, OSError):
        return None
    return off.total_seconds() / 3600 if off is not None else None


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


def grid(size: XY, to_lonlat: Callable[[float, float], XY]) -> Json:
    """The longitude and latitude under even points of a map of `size` px, `step` px apart from
    one step out of its corner: the page finds the edge of the night between them."""
    step = max(size) / CELLS
    across, down = (math.ceil(side / step) + 3 for side in size)
    spots = [to_lonlat((i - 1) * step, (j - 1) * step) for j in range(down) for i in range(across)]
    return {
        "step": step,
        "across": across,
        "lon": [round(lon, 3) for lon, _ in spots],
        "lat": [round(lat, 3) for _, lat in spots],
    }
