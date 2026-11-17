"""operator shifts under the mexican ley federal del trabajo (lft).

art. 60: day shift 06:00-20:00, night shift 20:00-06:00, mixed shift spans
both with less than 3.5 h of night (otherwise it counts as night).
art. 61: maximum 8 h day, 7 h night, 7.5 h mixed.
art. 66-67: overtime up to 3 h a day, paid at 200 % of the hourly wage.
the daily wage pays for the whole jornada, so a night hour costs 8/7 of a day hour.
"""
from __future__ import annotations

NIGHT_START, NIGHT_END = 20.0, 6.0


def night_hours(start_h: float, dur_h: float, step: float = 0.05) -> float:
    n, t = 0.0, 0.0
    while t < dur_h - 1e-9:
        h = (start_h + t) % 24.0
        if h >= NIGHT_START or h < NIGHT_END:
            n += min(step, dur_h - t)
        t += step
    return n


def jornada(start_h: float, lab: dict) -> tuple[str, float]:
    """classify a shift by its start hour, returns (type, legal hours)."""
    day_h = float(lab["day_shift_h"])
    nh = night_hours(start_h, day_h)
    if nh <= 0.0:
        return "diurna", day_h
    if nh < float(lab["mixed_night_limit_h"]):
        return "mixta", float(lab["mixed_shift_h"])
    return "nocturna", float(lab["night_shift_h"])


def legal_cap_h(start_h: float, lab: dict) -> float:
    return jornada(start_h, lab)[1] + float(lab["overtime_max_h"])


def shift_pay(start_h: float, worked_h: float, night_h: float, daily_wage: float, lab: dict) -> dict:
    """pay for one operator shift. any engagement pays the full daily wage."""
    kind, legal = jornada(start_h, lab)
    hourly = daily_wage / legal
    overtime = max(0.0, worked_h - legal)
    pay = daily_wage + overtime * hourly * float(lab["overtime_factor"])
    pay += night_h * hourly * float(lab.get("night_premium_frac", 0.0))
    return {"jornada": kind, "legal_h": legal, "worked_h": worked_h, "overtime_h": overtime,
            "night_h": night_h, "pay_mxn": pay}
