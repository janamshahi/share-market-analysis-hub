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
| `NEPSE_API_TOKEN` | Optional authorized official NEPSE API token for current market summaries. |
| `NEPSE_API_BASE_URL` | Optional official NEPSE API base URL. |

The historical NEPSE chart uses sourced daily index data from Merolagani. Official summary metrics such as turnover are only displayed when supplied by the configured official feed; demo database values are excluded from public views.

## Tests

```powershell
python manage.py test
```
