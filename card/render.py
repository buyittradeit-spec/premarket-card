"""Draw the 1080x1350 premarket card (amber pit-board theme)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent.parent / "fonts"
W, H = 1080, 1350
BG, PANEL, LINE = "#0c0e11", "#151a20", "#232a33"
AMBER, GREEN, RED, BLUE, GRAY, TEXT, WHITE = "#ffb000", "#3fb950", "#f85149", "#58a6ff", "#8b949e", "#e6edf3", "#ffffff"


def f(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


BLACK, BOLD, SEMI, REG, MONO = (lambda s: f("Inter-Black.otf", s), lambda s: f("Inter-Bold.otf", s),
                                lambda s: f("Inter-SemiBold.otf", s), lambda s: f("Inter-Regular.otf", s),
                                lambda s: f("DejaVuSansMono-Bold.ttf", s))


def fmt(x):
    return f"{x:,.2f}"


def ladder(lv: dict) -> list[tuple[str, float, str]]:
    rows = [(k, v, AMBER) for k, v in lv["sd_levels"].items()]
    rows += [(k, v, BLUE) for k, v in lv["pivots"].items()]
    rows.append(("Settle", lv["settle"], WHITE))
    if lv["on_high"] is not None:
        rows += [("ON High", lv["on_high"], GRAY), ("ON Low", lv["on_low"], GRAY)]
    rows += [("Prior High", lv["prior_high"], GRAY), ("Prior Low", lv["prior_low"], GRAY)]
    rows.sort(key=lambda r: r[1], reverse=True)
    return rows


def panel(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, sym: str, lv: dict, vol_name: str):
    d.rounded_rectangle([x, y, x + w, y + h], 22, fill=PANEL, outline=LINE, width=2)
    pad = 28
    d.text((x + pad, y + 22), sym, font=BLACK(64), fill=WHITE)
    c = lv.get("contract") or {}
    d.text((x + pad + 118, y + 44), f"{c['code']} · {c['label']}" if c.get("code") else "futures", font=REG(26), fill=GRAY)
    chg_col = GREEN if lv["change"] >= 0 else RED
    sign = "+" if lv["change"] >= 0 else ""
    d.text((x + pad, y + 102), fmt(lv["last"]), font=BOLD(44), fill=TEXT)
    d.text((x + pad, y + 156), f"{sign}{lv['change']:,.2f} ({sign}{lv['change_pct']:.2f}%) vs settle",
           font=SEMI(22), fill=chg_col)
    d.text((x + pad, y + 190), f"{vol_name} {lv['vol']:.2f}  ·  1σ ±{lv['sd']:,.2f}", font=SEMI(22), fill=AMBER)
    d.line([x + pad, y + 236, x + w - pad, y + 236], fill=LINE, width=2)

    rows = ladder(lv)
    top, bottom = y + 252, y + h - 24
    row_h = min(52, (bottom - top) / (len(rows) + 1))
    now_drawn = False
    ry = top
    for label, val, col in rows:
        if not now_drawn and lv["last"] >= val:
            _now_row(d, x, ry, w, row_h, lv["last"])
            ry += row_h
            now_drawn = True
        d.text((x + pad, ry + row_h / 2), label, font=SEMI(25), fill=col, anchor="lm")
        d.text((x + w - pad, ry + row_h / 2), fmt(val), font=MONO(26), fill=TEXT, anchor="rm")
        ry += row_h
    if not now_drawn:
        _now_row(d, x, ry, w, row_h, lv["last"])


def _now_row(d, x, ry, w, row_h, last):
    d.rounded_rectangle([x + 14, ry + 4, x + w - 14, ry + row_h - 4], 10, fill="#2a2108", outline=AMBER, width=2)
    d.text((x + 28, ry + row_h / 2), "▶ NOW", font=BOLD(24), fill=AMBER, anchor="lm")
    d.text((x + w - 28, ry + row_h / 2), fmt(last), font=MONO(26), fill=AMBER, anchor="rm")


def render(levels: dict, now: datetime, out: Path, target=None) -> Path:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # header
    d.rectangle([0, 0, W, 8], fill=AMBER)
    target = target or now.date()
    d.text((48, 44), "PREMARKET LEVELS" if target == now.date() else f"LEVELS FOR {target:%a %b %-d}".upper(), font=BLACK(58), fill=AMBER)
    if target == now.date():
        sub = now.strftime("%A · %b %-d, %Y  ·  %-I:%M %p ET")
    else:
        sub = f"For {target:%A · %b %-d, %Y}  ·  as of {now:%a %-I:%M %p} ET"
    d.text((48, 118), sub, font=SEMI(28), fill=TEXT)
    d.text((W - 48, 58), "BUYITTRADEIT", font=BLACK(30), fill=WHITE, anchor="ra")
    d.text((W - 48, 98), "free trader tools", font=REG(22), fill=GRAY, anchor="ra")

    pw, gap, py, ph = (W - 48 * 2 - 24) // 2, 24, 182, 1000
    panel(d, 48, py, pw, ph, "ES", levels["ES"], "VIX")
    panel(d, 48 + pw + gap, py, pw, ph, "NQ", levels["NQ"], "VXN")

    # legend + footer
    ly = py + ph + 24
    lx = 48
    for txt, col in (("■ σ from settlement", AMBER), ("■ Pivots", BLUE), ("■ Overnight / prior day", GRAY)):
        d.text((lx, ly), txt, font=SEMI(22), fill=col)
        lx += d.textlength(txt, font=SEMI(22)) + 34
    d.text((48, ly + 46), "Live calculators: buyittradeit.com/expected-move", font=BOLD(30), fill=WHITE)
    d.text((48, ly + 92), "Math, not predictions. Not financial advice.", font=REG(22), fill=GRAY)
    d.rectangle([0, H - 8, W, H], fill=AMBER)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    if out.stat().st_size > 950_000:          # Bluesky limit ~976 KB
        jpg = out.with_suffix(".jpg")
        img.save(jpg, "JPEG", quality=90, optimize=True)
        out.unlink()
        return jpg
    return out
