# TeamTemp

A lightweight Django application to gather a "team temperature" happiness score
and a one-word mood summary.

For privacy, very little information is stored. Each submitter is identified by
a random ID stored in a cookie to prevent accidental double submissions. Survey
results and admin controls are protected by that cookie and a survey password.

## Requirements

- Python 3.12 (compatible with Django 4.2)
- PostgreSQL database (recommended for production)
- Google Cloud project with App Engine Standard enabled (for deployment)

## Running Tests Locally

Tests run against an in-memory SQLite database — no PostgreSQL setup or secrets
needed:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export DJANGO_SETTINGS_MODULE=teamtemp.settings
export DATABASE_URL=sqlite:///:memory:
export TEAMTEMP_SECRET_KEY=local-dev-secret-not-for-prod
export STATIC_BASE_DIR="$(mktemp -d)"

python manage.py check
python manage.py test
```

> **Note:** On minimal Linux containers without `/usr/share/zoneinfo`, install
> the OS `tzdata` package so Django can resolve `TIME_ZONE = 'Australia/Brisbane'`.

## Deploying to Google App Engine (Standard)

1. **Create `app.yaml` from the template** (never commit `app.yaml` — it is
   already listed in `.gitignore`):

   ```bash
   cp app.yaml.template app.yaml
   ```

2. **Fill in the values in `app.yaml`:**
   - `APPENGINE_URL` — your public App Engine URL
   - `TEAMTEMP_SECRET_KEY` — a strong random Django secret key
   - `DATABASE_URL` — PostgreSQL connection string (e.g. via Cloud SQL)
   - `TEAM_TEMP_CRON_PIN` — 4-digit PIN for `/cron/<pin>` auto-archiving
   - `XMASHAPEKEY` — optional API key for word-cloud image generation
   - `vpc_access_connector` — update with your project/connector name, or
     remove this block if your database does not require Serverless VPC Access
   - `DJANGO_DEBUG` — remove this line for public deployments (note: in
     `settings.py`, any non-empty string evaluates as truthy)

3. **Deploy to App Engine:**

   ```bash
   # Deploy a candidate version without shifting traffic
   gcloud app deploy app.yaml --project=YOUR_PROJECT_ID --no-promote

   # Once verified, promote traffic in Cloud Console or redeploy with --promote
   gcloud app deploy app.yaml --project=YOUR_PROJECT_ID --promote
   ```

   App Engine serves `/static` directly via `static_dir: teamtemp/static/` and
   runs `teamtemp.wsgi` with Gunicorn.
