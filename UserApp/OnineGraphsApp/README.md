# Online Graphs App

Streamlit dashboard for browsing experiment metrics exported by the Step services.

## Architecture

- `app.py` — app bootstrap and page routing.
- `config.py` — environment-driven configuration (auth + storage settings).
- `data/` — storage adapters and data loading logic.
- `charts/` — plotting helpers.
- `views/` — UI pages/widgets.
- `docker-compose.yaml` — local/dev run.
- `docker-compose.prod.yaml` — production-style run profile.

## Data Source Model

The app expects JSON result files produced by experiment services.
Storage is read-only from the dashboard perspective (no write/delete operations are required).

## Configuration

Copy `.env.example` to `.env` and fill credentials/endpoints for your environment.

Important variables:

| Variable | Purpose |
|---|---|
| `APP_LOGIN` | Dashboard login username |
| `APP_PASSWORD` | Dashboard login password |
| `S3_ENDPOINT_URL` | Object storage endpoint (S3-compatible) |
| `S3_ACCESS_KEY_ID` | Access key |
| `S3_SECRET_ACCESS_KEY` | Secret key |
| `S3_BUCKET_NAME` | Bucket name |

## Run

```bash
cp .env.example .env
docker compose up -d --build
```

Open: `http://localhost:8501`

## Notes for Publication

Do not publish real credentials, endpoint URLs, or bucket names in tracked files.
