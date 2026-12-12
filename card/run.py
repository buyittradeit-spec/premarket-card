"""python -m card.run  — build today's card, save it, and post it."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

from . import data, levels, post, render

ROOT = Path(__file__).resolve().parent.parent
ET = levels.ET


def caption(lv: dict, now: datetime, target=None) -> str:
    es, nq = lv["ES"], lv["NQ"]
    target = target or now.date()
    day = target.strftime("%a %b %-d")
    head = f"premarket levels, {day}" if target == now.date() else f"levels for {day}"
    ce, cn = es.get("contract", {}).get("code"), nq.get("contract", {}).get("code")
    head += f" ({ce}/{cn})" if ce and cn else ""
    return (f"ES & NQ {head}\n\n"
            f"ES 1σ ±{es['sd']:.0f} pts (VIX {es['vol']:.1f}), {es['position']}\n"
            f"NQ 1σ ±{nq['sd']:.0f} pts (VXN {nq['vol']:.1f}), {nq['position']}\n\n"
            f"buyittradeit.com/expected-move\n"
            f"#ES_F #NQ_F #futures #daytrading")


def alt_text(lv: dict) -> str:
    parts = ["Premarket levels card."]
    for sym in ("ES", "NQ"):
        x = lv[sym]
        sds = ", ".join(f"{k} {v:,.2f}" for k, v in x["sd_levels"].items())
        pv = ", ".join(f"{k} {v:,.2f}" for k, v in x["pivots"].items())
        on = f" Overnight high {x['on_high']:,.2f}, low {x['on_low']:,.2f}." if x["on_high"] else ""
        parts.append(f"{sym}: last {x['last']:,.2f}, settlement {x['settle']:,.2f}. Std dev levels: {sds}. "
                     f"Pivots: {pv}.{on}")
    parts.append("Not financial advice.")
    return " ".join(parts)


def main() -> int:
    now = datetime.now(ET)
    force = os.getenv("FORCE") == "1"
    if not force and not levels.is_trading_day(now.date()):
        print(f"{now:%a %Y-%m-%d} is not a trading day — skipping.")
        return 0
    hm = now.hour * 60 + now.minute
    if not force and not (7 * 60 + 40 <= hm < 9 * 60 + 25):
        print(f"{now:%H:%M} ET is outside the 7:40-9:25 premarket window — skipping.")
        return 0
    marker = ROOT / "cards" / f"{now:%Y-%m-%d}.posted"
    if not force and marker.exists():
        print("Already posted today — skipping (second DST cron).")
        return 0

    snap = data.snapshot(now)
    lv = {sym: levels.compute(snap[sym], now) for sym in ("ES", "NQ")}
    target = levels.target_day(now)
    stem = target.strftime("%Y-%m-%d")
    marker = ROOT / "cards" / f"{stem}.posted"
    img = render.render(lv, now, ROOT / "cards" / f"{stem}.png", target)
    text, alt = caption(lv, now, target), alt_text(lv)
    (ROOT / "cards" / f"{stem}.json").write_text(json.dumps({"levels": lv, "caption": text, "alt": alt}, indent=2))
    # Fixed file the website (buyittradeit.com/levels/) and the app read every morning.
    (ROOT / "cards" / "latest.json").write_text(json.dumps({
        "date": stem, "generated": now.isoformat(timespec="minutes"),
        "image": f"{stem}.png", "levels": lv}, indent=2))
    print(text, "\n")

    dry = os.getenv("DRY_RUN") == "1"
    results = {}
    for name, fn in (("Bluesky", post.bluesky), ("Mastodon", post.mastodon)):
        if dry:
            results[name] = "dry run"
            continue
        try:
            results[name] = fn(text, img, alt)
        except Exception as e:  # one failure shouldn't block the other
            results[name] = f"FAILED: {e}"
    if any(v.startswith("http") or v == "posted" for v in results.values()):
        marker.write_text(json.dumps(results, indent=2))
    summary = "\n".join(f"- {k}: {v}" for k, v in results.items())
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(f"## Premarket card {stem}\n\n![card](../blob/main/cards/{img.name}?raw=1)\n\n```\n{text}\n```\n\n{summary}\n")
    return 1 if any(v.startswith("FAILED") for v in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
