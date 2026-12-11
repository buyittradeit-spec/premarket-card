"""Offline test: synthetic bars → levels → card image + caption (no network, no posting).

python -m tests.test_offline   → writes cards/sample.png
"""
import math
import random
import sys
from datetime import datetime, timedelta, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from card import levels, render, run, post  # noqa: E402

ET = levels.ET


def fake_bars(base, now):
    random.seed(base)
    bars, px = [], base
    start = datetime.combine(now.date() - timedelta(days=4), time(0, 0), tzinfo=ET)
    t = start
    while t < now:
        if t.weekday() < 5 or (t.weekday() == 6 and t.hour >= 18):
            step = random.gauss(0, base * 0.0006)
            o, c = px, px + step
            bars.append({"t": t, "o": o, "h": max(o, c) + abs(random.gauss(0, base * .0003)),
                         "l": min(o, c) - abs(random.gauss(0, base * .0003)), "c": c})
            px = c
        t += timedelta(minutes=5)
    return bars


def main():
    now = datetime.now(ET).replace(hour=7, minute=45, second=0, microsecond=0)
    while not levels.is_trading_day(now.date()):
        now += timedelta(days=1)
    from card.data import active_contract
    lv = {"ES": levels.compute({"intraday": fake_bars(6985, now), "vol": 16.4, "contract": active_contract("ES", now.date())}, now),
          "NQ": levels.compute({"intraday": fake_bars(26890, now), "vol": 21.8, "contract": active_contract("NQ", now.date())}, now)}
    for k in ("ES", "NQ"):
        x = lv[k]
        assert x["sd_levels"]["+1σ"] > x["settle"] > x["sd_levels"]["-1σ"]
        assert abs(x["sd"] - x["settle"] * x["vol"] / 100 / math.sqrt(252)) < 0.01
        assert all((v * 4) == int(v * 4) for v in x["pivots"].values()), "pivots not on 0.25 ticks"
    img = render.render(lv, now, Path(__file__).resolve().parent.parent / "cards" / "sample.png")
    text = run.caption(lv, now)
    facets = post._facets(text)
    assert len(text) <= 300, len(text)
    assert "ESH7" in text or "ESM7" in text or "ESZ7" in text or "ESU7" in text, text
    assert any(f["features"][0]["$type"].endswith("#link") for f in facets)
    print(text)
    print("\nalt:", run.alt_text(lv)[:200], "...")
    print("\nimage:", img, img.stat().st_size, "bytes")
    print("OFFLINE TEST PASSED")


if __name__ == "__main__":
    main()
