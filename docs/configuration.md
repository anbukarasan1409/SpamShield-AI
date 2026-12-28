# Configuration

## Backend

The API, worker and migrations read these environment variables. In development they can also come from `backend/.env`. Every variable is optional except where noted.

| Variable | Default | Purpose |
|---|---|---|
| `SPAMSHIELD_ENVIRONMENT` | `development` | `development`, `test` or `production`. Production refuses to start with the default database address. |
| `SPAMSHIELD_DATABASE_URL` | Local PostgreSQL with development credentials | Required in production. Form: `postgresql+psycopg://user:password@host:5432/name` |
| `SPAMSHIELD_REDIS_URL` | `redis://localhost:6379/0` | Task queue and rate limits |
| `SPAMSHIELD_HOST` | `127.0.0.1` | Address the API listens on. The container image sets `0.0.0.0`. |
| `SPAMSHIELD_PORT` | `8000` | Port the API listens on |
| `SPAMSHIELD_TRUSTED_PROXIES` | `[]` | JSON list of proxy addresses or networks whose `X-Forwarded-For` header is believed |
| `SPAMSHIELD_CORS_ORIGINS` | `[]` | JSON list of other origins that may call the API from a browser. Wildcards are refused. |
| `SPAMSHIELD_DETECTION_REQUESTS_PER_MINUTE` | `30` | Analyses allowed per client address per minute |
| `SPAMSHIELD_MAX_REQUEST_BYTES` | `262144` | Largest accepted request body |
| `SPAMSHIELD_MODEL_PATH` | `models/spamshield_model.joblib` in the repository | Model file to load |
| `SPAMSHIELD_DOCS_ENABLED` | `true` | Serve the API documentation at `/api/docs` |
| `SPAMSHIELD_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `SPAMSHIELD_LOG_FORMAT` | `json` | `json`, or `text` for reading in a terminal |

### Client addresses and rate limits

Requests that arrive through the web application come from the web server's address. Until a proxy is trusted, all of those visitors share one limit. That is fine on one computer, but not for a public site.

For a public site, put a reverse proxy that sets `X-Forwarded-For` in front of the web application. Then list the address of the web server and any other internal proxy in `SPAMSHIELD_TRUSTED_PROXIES`. Do not list them without such a proxy: visitors could then send the header themselves and avoid the limit.

### Model files

A model file can run code when it is loaded. Only point `SPAMSHIELD_MODEL_PATH` at a file you built or trust. A file added while the API is running is picked up automatically. Restart the API after replacing one that is already loaded.

## Web application

| Variable | Default | Purpose |
|---|---|---|
| `SPAMSHIELD_API_URL` | `http://localhost:8000` | Address of the API, read at run time |

## Compose

| Variable | Default | Purpose |
|---|---|---|
| `POSTGRES_PASSWORD` | `spamshield` | Database password. It is set when the database volume is first created, and must be safe to use in a URL. |
| `POSTGRES_PORT`, `REDIS_PORT`, `API_PORT`, `WEB_PORT` | `5432`, `6379`, `8000`, `3000` | Ports on this computer |

## Legacy application

| Variable | Default | Purpose |
|---|---|---|
| `SPAMSHIELD_STATE_DIR` | The repository root | Where the legacy application keeps its database, datasets and model |
