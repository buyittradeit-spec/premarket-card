"""Market data from Yahoo Finance's public chart endpoint (no key)."""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 (premarket-card; +https://buyittradeit.com)"}
HOSTS = ("https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com")


def chart(symbol: str, interval: str, rng: str) -> list[dict]:
    """Return bars [{t (aware datetime), o, h, l, c}] oldest→newest."""
    last = None
    for attempt in range(4):
        host = HOSTS[attempt % 2]
        try:
            r = requests.get(f"{host}/v8/finance/chart/{symbol}",
                             params={"interval": interval, "range": rng, "includePrePost": "true"},
                             headers=UA, timeout=20)
            if r.status_code == 200:
                res = r.json()["chart"]["result"][0]
                q = res["indicators"]["quote"][0]
                bars = []
                for i, ts in enumerate(res.get("timestamp") or []):
                    o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
                    if None in (o, h, l, c):
                        continue
                    bars.append({"t": datetime.fromtimestamp(ts, tz=timezone.utc), "o": o, "h": h, "l": l, "c": c})
                if bars:
                    return bars
            last = f"{symbol}: HTTP {r.status_code}"
        except Exception as e:  # network hiccup / bad JSON
            last = f"{symbol}: {e}"
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"No data for {last}")


QUARTERS = {3: "H", 6: "M", 9: "U", 12: "Z"}
MONTHS = {3: "Mar", 6: "Jun", 9: "Sep", 12: "Dec"}


def _third_friday(y: int, m: int) -> date:
    d = date(y, m, 15)                       # the 3rd Friday falls on the 15th-21st
    return d + timedelta(days=(4 - d.weekday()) % 7)


def active_contract(root: str, d: date) -> dict:
    """The contract traders are on: CME's roll date is the Thursday 8 days before the
    3rd-Friday expiry; from that day volume has moved to the next quarter."""
    y, m = d.year, d.month
    while True:
        if m in QUARTERS:
            roll = _third_friday(y, m) - timedelta(days=8)
            if d < roll:
                break
        m += 1
        if m > 12:
            m, y = 1, y + 1
    code = f"{root}{QUARTERS[m]}{y % 10}"
    return {"yahoo": f"{root}{QUARTERS[m]}{y % 100:02d}.CME", "code": code, "label": f"{MONTHS[m]} '{y % 100:02d}",
            "roll": (_third_friday(y, m) - timedelta(days=8)).isoformat()}


def snapshot(now: datetime | None = None) -> dict:
    """Everything the card needs for ES and NQ, from the contract volume is on (not Yahoo's
    ES=F/NQ=F, which stay on the old contract until it expires, a week after the roll)."""
    now = now or datetime.now(ET)
    out = {}
    for name, volsym in (("ES", "^VIX"), ("NQ", "^VXN")):
        c = active_contract(name, now.date())
        try:
            daily = chart(c["yahoo"], "1d", "10d")
            intraday = chart(c["yahoo"], "5m", "5d")
        except RuntimeError:                  # fall back to Yahoo's continuous contract
            c = {**c, "yahoo": f"{name}=F", "code": f"{name}1!", "label": "front month"}
            daily = chart(c["yahoo"], "1d", "10d")
            intraday = chart(c["yahoo"], "5m", "5d")
        vol = chart(volsym, "1d", "10d")
        out[name] = {"daily": daily, "intraday": intraday, "vol": vol[-1]["c"], "vol_symbol": volsym, "contract": c}
    return out
