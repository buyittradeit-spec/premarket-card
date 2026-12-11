"""Level math: settlement-based standard deviations, classic pivots, overnight range."""
from __future__ import annotations

import math
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
TICK = 0.25


def rt(x: float) -> float:
    """Round to the 0.25 futures tick."""
    return round(round(x / TICK) * TICK, 2)


def _et(b):
    return b["t"].astimezone(ET)


def compute(d: dict, now: datetime) -> dict:
    """d = {'intraday': bars, 'daily': bars, 'vol': float}."""
    bars = d["intraday"]
    today = now.date()
    closed_today = now.time() >= time(16, 15)   # after the close, today's session is the "prior" one
    prior_days = sorted({_et(b).date() for b in bars
                         if (_et(b).date() < today or (closed_today and _et(b).date() == today))
                         and time(9, 30) <= _et(b).time() < time(16, 15)})
    if not prior_days:
        raise RuntimeError("No prior regular session in intraday data")
    pday: date = prior_days[-1]

    rth = [b for b in bars if _et(b).date() == pday and time(9, 30) <= _et(b).time() < time(16, 15)]
    # Settlement proxy: close of the bar ending 16:15 ET (15 min after the cash close)
    settle_bar = [b for b in rth if _et(b).time() <= time(16, 10)]
    settle = settle_bar[-1]["c"] if settle_bar else rth[-1]["c"]
    hi, lo = max(b["h"] for b in rth), min(b["l"] for b in rth)

    on_start = datetime.combine(pday, time(18, 0), tzinfo=ET)
    on = [b for b in bars if _et(b) >= on_start]
    last = (on or bars)[-1]["c"]
    on_hi = max((b["h"] for b in on), default=None)
    on_lo = min((b["l"] for b in on), default=None)

    vol = float(d["vol"])
    sd = settle * vol / 100 / math.sqrt(252)   # 1 standard deviation (daily) from settlement

    p = (hi + lo + settle) / 3
    pivots = {"R2": p + (hi - lo), "R1": 2 * p - lo, "P": p, "S1": 2 * p - hi, "S2": p - (hi - lo)}

    return {
        "contract": d.get("contract", {}),
        "prior_day": pday.isoformat(),
        "settle": rt(settle), "last": rt(last),
        "change": rt(last - settle), "change_pct": round((last - settle) / settle * 100, 2),
        "vol": round(vol, 2), "sd": round(sd, 2),
        "sd_levels": {k: rt(settle + m * sd) for k, m in
                      (("+2σ", 2), ("+1σ", 1), ("+½σ", .5), ("-½σ", -.5), ("-1σ", -1), ("-2σ", -2))},
        "pivots": {k: rt(v) for k, v in pivots.items()},
        "prior_high": rt(hi), "prior_low": rt(lo),
        "on_high": rt(on_hi) if on_hi else None, "on_low": rt(on_lo) if on_lo else None,
        "position": _position(last, settle, sd),
    }


def _position(last, settle, sd):
    z = (last - settle) / sd if sd else 0
    if abs(z) < 0.5:
        return "inside ½σ of settlement"
    side = "above" if z > 0 else "below"
    return f"{abs(z):.1f}σ {side} settlement"


# US equity-futures full-day closures (CME equity products follow NYSE holidays)
HOLIDAYS = {
    "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
    "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
}


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS


def target_day(now: datetime) -> date:
    """The session the card is FOR: today before the 4:15 PM close, else the next trading day."""
    from datetime import timedelta
    d = now.date()
    if now.time() >= time(16, 15) or not is_trading_day(d):
        d += timedelta(days=1)
        while not is_trading_day(d):
            d += timedelta(days=1)
    return d
