"""Market data from Yahoo Finance's public chart endpoint (no key)."""
from __future__ import annotations

import time
from datetime import datetime, timezone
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


def snapshot(now: datetime | None = None) -> dict:
    """Everything the card needs for ES and NQ."""
    now = now or datetime.now(ET)
    out = {}
    for name, sym, volsym in (("ES", "ES=F", "^VIX"), ("NQ", "NQ=F", "^VXN")):
        daily = chart(sym, "1d", "10d")
        intraday = chart(sym, "5m", "5d")
        vol = chart(volsym, "1d", "10d")
        out[name] = {"daily": daily, "intraday": intraday, "vol": vol[-1]["c"], "vol_symbol": volsym}
    return out
