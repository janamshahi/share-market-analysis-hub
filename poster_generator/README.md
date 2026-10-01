# Verified Daily NEPSE Poster Generator

This module adds an automated 1080 x 1350 PNG poster and Facebook caption generator to the Share Market Analysis Hub repository. It does not publish to Facebook. Financial values come only from the configured official NEPSE API and same-day Merolagani security quotes. If either feed is unavailable, the date is stale, the session has not reached the configured close time, or required values fail validation, generation stops and writes an error report instead of an image.

## Requirements and setup (Windows PowerShell)

Python 3.12+ is recommended. From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-poster.txt
Copy-Item .env.example .env
notepad .env
```

Set `NEPSE_API_TOKEN` to an authorized official API token in `.env`. Do not commit `.env`. `NEPSE_API_BASE_URL` defaults to the base URL used by this repository's official NEPSE integration.

## Run and test

```powershell
python test_market_data.py
python test_poster.py
python generate_daily_poster.py
```

Generation is permitted only at/after `RUN_AT` (default 15:15) in `TIMEZONE` (default `Asia/Kathmandu`), on Sunday–Thursday, and only when Merolagani quotes are dated today in Nepal. The script also requires the official API summary/index values and both valid movers. The SQLite table has a unique market-date constraint; repeat runs skip a date already generated. `python generate_daily_poster.py --check` checks only schedule eligibility and duplicate state.

## Outputs and logs

- `posters/YYYY/MM/NEPSE_Daily_Update_YYYY-MM-DD.png`
- `data/daily/YYYY-MM-DD.json`
- `captions/NEPSE_Daily_Update_YYYY-MM-DD.txt`
- `data/nepse_market.sqlite3`
- `logs/nepse_poster.log` and `logs/errors/YYYY-MM-DD.json` on failure

Configure `TIMEZONE`, `RUN_AT`, `POSTER_OUTPUT_DIR`, `DAILY_DATA_DIR`, `CAPTION_OUTPUT_DIR`, `DATABASE_PATH`, `NEPSE_API_BASE_URL`, `NEPSE_API_TOKEN`, `RETRIES`, and `RETRY_DELAY_SECONDS` through environment variables. Relative output paths are resolved from the repository root.

## GitHub Actions

`.github/workflows/daily_nepse_poster.yml` schedules daily at 09:30 UTC, corresponding to 15:15 Nepal Time. GitHub's schedule can be delayed; the Python program independently checks Nepal time, weekday, live quote date, source data, and duplicates. Add `NEPSE_API_TOKEN` under repository **Settings → Secrets and variables → Actions → New repository secret** before expecting an automated image. Optionally set repository variable `NEPSE_API_BASE_URL`. On success, the workflow commits poster, JSON and caption outputs; on validation failure it exits without committing a poster. GitHub scheduled workflows use the default branch and can be delayed or disabled by GitHub after repository inactivity.

## Design and sources

The poster layout is generated in `poster_generator/renderer.py` using Pillow; no chart or financial value is invented. Merolagani's public SignalR stock snapshot supplies security quotes and timestamps. The official API supplies the NEPSE index and daily summary; it must be authorized using the secret token. Field aliases are isolated in `poster_generator/market.py`; update them only against a verified current official response. Missing required data deliberately raises an error.

The poster shows “Not reported” for optional statistics not supplied by the official feed; it does not estimate them. The number of traded companies is counted from valid, dated, non-index security records. Gainer/loser ties are sorted by symbol for repeatable results.

## Facebook publishing

This version intentionally only creates local/repository files for review and does not call Facebook. To publish in a future version, use Meta's official Graph API with its approved app, permissions and access token in GitHub Secrets; never use browser automation or put credentials in code.

## Troubleshooting

- **Missing token:** set `NEPSE_API_TOKEN` locally or as a repository Actions secret.
- **Official API errors:** confirm the token is authorized, the base URL is correct, and the official response still contains expected fields.
- **No poster:** inspect `logs/nepse_poster.log` and `logs/errors/YYYY-MM-DD.json`; stale dates, missing gainers/losers, out-of-range values, weekends and pre-close execution are intentionally rejected.
- **Duplicate skipped:** SQLite already has a generated row for that market date. The unique constraint prevents duplicate daily posters.
- **Changed source structure:** update the source-specific parsing/aliases only after verifying the source's current real payload; do not replace missing fields with defaults.
