"""FAO-56 radiation and Hargreaves ET0 estimation; temperatures in Celsius."""

import math
from datetime import date


def extraterrestrial_radiation(latitude_deg: float, day_of_year: int) -> float:
    """Return Ra in MJ m^-2 day^-1 (FAO-56 equations 21, 23-25)."""
    if not math.isfinite(latitude_deg) or not -90 <= latitude_deg <= 90:
        raise ValueError("latitude must be finite and between -90 and 90")
    if isinstance(day_of_year, bool) or not isinstance(day_of_year, int) or not 1 <= day_of_year <= 366:
        raise ValueError("day of year must be an integer from 1 to 366")
    phi = math.radians(latitude_deg)
    dr = 1 + 0.033 * math.cos(2 * math.pi * day_of_year / 365)
    delta = 0.409 * math.sin(2 * math.pi * day_of_year / 365 - 1.39)
    ws = math.acos(max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta))))
    return max(
        0.0,
        24
        * 60
        / math.pi
        * 0.0820
        * dr
        * (ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws)),
    )


def hargreaves_et0(tmin_c: float, tmax_c: float, latitude_deg: float, day: date) -> float:
    """Estimated ET0, mm/day (FAO-56 eq. 52). Ra converted from MJ to mm.

    An uncalibrated temperature-based estimate, not Penman-Monteith ET0.
    Negative estimates in extreme cold are clipped to zero.
    """
    if not all(math.isfinite(value) for value in (tmin_c, tmax_c)) or tmin_c > tmax_c:
        raise ValueError("temperatures must be finite with Tmin <= Tmax")
    ra_mm = 0.408 * extraterrestrial_radiation(latitude_deg, day.timetuple().tm_yday)
    return max(0.0, 0.0023 * ((tmin_c + tmax_c) / 2 + 17.8) * math.sqrt(tmax_c - tmin_c) * ra_mm)


def wheat_kc(index: int) -> float:
    """Illustrative 165-day curve: stages 25/35/65/40, Kc 0.3/1.15/0.25.

    Linear development and senescence, evaluated at each day's midpoint.
    FAO-56 tables 11/12 guide these assumptions; no local crop calibration.
    """
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < 165:
        raise ValueError("wheat day index must be an integer from 0 to 164")
    t = index + 0.5
    if t <= 25:
        return 0.3
    if t < 60:
        return 0.3 + (1.15 - 0.3) * (t - 25) / 35
    if t <= 125:
        return 1.15
    return 1.15 + (0.25 - 1.15) * (t - 125) / 40
