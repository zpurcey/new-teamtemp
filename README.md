# TeamTemp

A lightweight Django application to gather a "team temperature" happiness score
and a one-word mood summary.

For privacy, very little information is stored. Each submitter is identified by
a random ID stored in a cookie to prevent accidental double submissions. Survey
results and admin controls are protected by that cookie and a survey password.

## Requirements

- Python 3.12 (compatible with Django 4.2)
- A Google Cloud project with billing enabled (for App Engine + Cloud SQL)
- `gcloud` CLI and `cloud-sql-proxy` installed locally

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

## Deploying from Scratch to Google Cloud (App Engine + Cloud SQL)

No custom domain or pre-existing database is required — your app will be served
at `https://<PROJECT_ID>.appspot.com`.

### Deployment Parameters

Keep generated secrets out of git (`app.yaml` is already in `.gitignore`).

| Parameter | How to set | Format / Length | Example |
|---|---|---|---|
| `PROJECT_ID` | Your GCP project ID | Lowercase letters, digits, hyphens (6–30 chars) | `my-teamtemp-2026` |
| `REGION` | Pick a GCP region supporting App Engine + Cloud SQL | Region ID | `us-central1`, `australia-southeast1` |
| `INSTANCE_NAME` | Pick a Cloud SQL instance name | Lowercase letters, digits, hyphens | `teamtemp-db` |
| `DB_NAME` | Pick a Postgres database name | Lowercase identifier | `teamtemp` |
| `DB_USER` | Pick a Postgres username | Lowercase identifier | `teamtemp` |
| `DB_PASS` | Auto-generated in Step 2 (or pick your own) | 24–32 random URL-safe chars | `k9xP2mQ7vR4nL8wZ1cB5tY3h` |
| `SECRET_KEY` | Auto-generated in Step 3 (Django `SECRET_KEY`) | 50+ random URL-safe chars | `v8Kp2mX9qR4nL7wZ1cB5tY3hJ6fD0sA2gE8uI4oP7rT1yU9iO` |
| `CRON_PIN` | Auto-generated in Step 3 (or pick your own) | Exactly 4 digits (`[0-9]{4}`) | `4829` |
| `XMASHAPEKEY` | Optional — key for `word-cloud-api.teamtempapp.com` | API key string | *(leave unset)* |

### 1. Clone the repo and select your GCP project

```bash
git clone https://github.com/zpurcey/new-teamtemp.git
cd new-teamtemp

PROJECT_ID="your-gcp-project-id"
REGION="us-central1"
INSTANCE_NAME="teamtemp-db"
DB_NAME="teamtemp"
DB_USER="teamtemp"

gcloud config set project "$PROJECT_ID"
gcloud services enable appengine.googleapis.com sqladmin.googleapis.com
gcloud app create --region="$REGION"
```

### 2. Create the Cloud SQL PostgreSQL database

```bash
DB_PASS="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"

gcloud sql instances create "$INSTANCE_NAME" \
  --database-version=POSTGRES_16 \
  --tier=db-f1-micro \
  --region="$REGION" \
  --project="$PROJECT_ID"

gcloud sql databases create "$DB_NAME" \
  --instance="$INSTANCE_NAME" \
  --project="$PROJECT_ID"

gcloud sql users create "$DB_USER" \
  --instance="$INSTANCE_NAME" \
  --password="$DB_PASS" \
  --project="$PROJECT_ID"

CONNECTION_NAME="$(gcloud sql instances describe "$INSTANCE_NAME" \
  --project="$PROJECT_ID" \
  --format='value(connectionName)')"
```

### 3. Generate app secrets and initialize the database (one-time)

```bash
SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')"
CRON_PIN="$(python3 -c 'import secrets; print(f"{secrets.randbelow(10000):04d}")')"
```

Start `cloud-sql-proxy` in a **separate terminal**:

```bash
cloud-sql-proxy "$CONNECTION_NAME"
```

Back in your **first terminal**, create the database tables:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export DJANGO_SETTINGS_MODULE=teamtemp.settings
export DATABASE_URL="postgres://${DB_USER}:${DB_PASS}@127.0.0.1:5432/${DB_NAME}"
export TEAMTEMP_SECRET_KEY="$SECRET_KEY"

python manage.py migrate --run-syncdb
python manage.py migrate
```

### 4. Create `app.yaml`

Never commit `app.yaml` — it contains secrets and is already in `.gitignore`.
Using the built-in Cloud SQL Unix socket means no VPC connector is needed:

```bash
cat > app.yaml <<EOF
runtime: python312

env_variables:
  DJANGO_SETTINGS_MODULE: teamtemp.settings
  TEAMTEMP_SECRET_KEY: "${SECRET_KEY}"
  DATABASE_URL: "postgres://${DB_USER}:${DB_PASS}@/${DB_NAME}?host=/cloudsql/${CONNECTION_NAME}"
  TEAM_TEMP_CRON_PIN: "${CRON_PIN}"
  STATIC_BASE_DIR: /var/www/teamtemp
  MEDIA_BASE_DIR: /tmp

entrypoint: gunicorn -b :\$PORT teamtemp.wsgi --workers 1 --timeout=90

handlers:
  - url: /static
    static_dir: teamtemp/static/
  - url: /.*
    script: auto
EOF
```

### 5. Deploy to App Engine

```bash
# Deploy a test version without shifting traffic
gcloud app deploy app.yaml --project="$PROJECT_ID" --no-promote

# Once verified, deploy with traffic promotion
gcloud app deploy app.yaml --project="$PROJECT_ID" --promote
```

Your app is now live at `https://<PROJECT_ID>.appspot.com`!

## Configuration Notes

- **`DJANGO_DEBUG`**: Intentionally omitted from `app.yaml` above for production
  safety (in `settings.py`, any non-empty string evaluates as truthy).
- **`XMASHAPEKEY`** *(optional)*: Authenticates against the hard-coded
  `word-cloud-api.teamtempapp.com` endpoint (`Word-Cloud-Key` header). Leave it
  unset to skip word-cloud image generation, or update `generate_wordcloud()` in
  `teamtemp/views.py` to point at your own word-cloud API.
- **Auto-archiving**: Point Cloud Scheduler or App Engine Cron at
  `/cron/<TEAM_TEMP_CRON_PIN>` on your preferred schedule (`CRON_PIN` must be
  exactly 4 digits).
- **Cloud SQL IAM**: App Engine's default service account usually already has
  `roles/cloudsql.client`. If you see a connection permission error, grant it
  `roles/cloudsql.client` on your project.
