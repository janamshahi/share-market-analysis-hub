# Share Market Analysis Hub

A Django portal for Nepal stock-market news, NEPSE chart history, market analysis, IPO and dividend notices, member accounts, and staff publishing workflows.

## Run locally

1. Install Python 3.12 or newer, then install the dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Apply migrations and start the development server:

   ```powershell
   python manage.py migrate
   python manage.py runserver
   ```

3. Open `http://127.0.0.1:8000/`. Create a staff account with `python manage.py createsuperuser` to use the admin workspace.

## Configuration

Settings can be supplied through environment variables:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Secret key; set a unique secret outside local development. |
| `DJANGO_DEBUG` | Django debug mode; defaults to `True` for local development. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames; defaults to localhost addresses. |
| `NEPSE_API_TOKEN` | Authorized official NEPSE API token for current market summaries. |
| `NEPSE_API_BASE_URL` | Optional official NEPSE API base URL. |

The historical NEPSE chart and live top-gainer/top-loser lists use Merolagani market data; top movers are cached for 60 seconds. The homepage and Market News page show the latest Merolagani news feed, cached for 180 seconds, alongside editor-verified Market Desk articles. Official NEPSE summary metrics such as turnover require an authorized `NEPSE_API_TOKEN`. Demo database values are excluded from public market views.

## Daily verified poster

This repository also generates a real-data-only NEPSE Facebook poster and caption for review (it does not post to Facebook). See [poster_generator/README.md](poster_generator/README.md) for environment setup, commands, data validation, outputs, and the GitHub Actions schedule. Configure an authorized `NEPSE_API_TOKEN` secret for the daily workflow; no image is generated from missing, stale, or invalid data.

## Tests

```powershell
python manage.py test
python test_market_data.py
python test_poster.py
```
