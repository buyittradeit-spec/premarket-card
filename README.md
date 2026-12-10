# Premarket Levels Card

At 7:45 AM Eastern every trading day, this makes an ES and NQ levels card and posts it to Bluesky
and Mastodon. Each card is also saved in `cards/` (as PNG and JSON), so you can reuse it on
Pinterest, YouTube Community posts or anywhere else.

**Levels on the card**
- **Settlement:** close of the 16:10–16:15 ET bar, 15 minutes after the cash close.
- **Standard deviations:** ±½σ, ±1σ and ±2σ from settlement. 1σ = settlement × VIX (VXN for NQ) ÷ 100 ÷ √252.
- **Classic pivots:** P, R1, R2, S1 and S2 from the prior regular session (9:30–16:15 ET).
- **Ranges:** prior-day high/low and overnight high/low (from 6 PM ET).
- **NOW:** where price sits at 7:45 AM.

Market data comes from Yahoo Finance's public chart data, so no key is needed. Weekends and
exchange holidays are skipped automatically.

## Setup: repo Settings → Secrets and variables → Actions

| Secret | Where to get it |
|---|---|
| `BLUESKY_HANDLE` | your handle, e.g. `buyittradeit.bsky.social` (update this if you switch to `buyittradeit.com`) |
| `BLUESKY_APP_PASSWORD` | Bluesky → Settings → Privacy and security → App passwords → Add |
| `MASTODON_TOKEN` | Mastodon → Preferences → Development → New application (scopes: `write:statuses`, `write:media`) → "Your access token" |
| `MASTODON_INSTANCE` | optional, defaults to `mastodon.social` |

If a secret isn't set, that platform is skipped and the card is still made and saved.

## Running it by hand
Actions → Premarket Levels Card → Run workflow.
- **dry_run** (on by default): makes the card and saves it to `cards/` without posting anything.
- **force**: makes the card even outside 7:00–9:25 AM or on a holiday. It will post if the keys are set.

## Holidays
Exchange closures are listed in `card/levels.py` under `HOLIDAYS`. Add next year's dates each December.

## Test offline
`python -m tests.test_offline` writes `cards/sample.png` from made-up prices.
