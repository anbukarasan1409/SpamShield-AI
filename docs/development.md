# Development guide

## Run everything with Docker

You need Docker with Compose. From the repository root:

```bash
docker compose up --build --detach --wait
```

```bash
docker compose run --rm api python -m spamshield.detection.demo_model
```

Then open <http://localhost:3000>. The API documentation is at <http://localhost:8000/api/docs>.

The second command builds the demo model. Without it, messages are checked with rules only. The demo model is trained on 70 messages and is not fit for real use.

To check the running stack:

```bash
scripts/smoke-test.sh
```

If a port is already in use, set `POSTGRES_PORT`, `REDIS_PORT`, `API_PORT` or `WEB_PORT` before starting.

`docker compose down` stops the stack and keeps its data. Adding `--volumes` also deletes the database and the model.

## Run the parts yourself

You need Python 3.12 or later, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or later, PostgreSQL and Redis. Compose can provide the last two:

```bash
docker compose up --detach postgres redis
```

### Backend

Run these in `backend/`. Settings can go in `backend/.env`; start from `.env.example`. See [configuration](configuration.md).

| Task | Command |
|---|---|
| Install | `uv sync` |
| Create or update the database | `uv run alembic upgrade head` |
| Build the demo model | `uv run python -m spamshield.detection.demo_model` |
| Start the API, restarting on changes | `uv run python -m spamshield --reload` |
| Start the worker and scheduler | `uv run celery -A spamshield.worker worker --beat` |

Start the API with `python -m spamshield`, not with the `uvicorn` command. Uvicorn trusts forwarded addresses from the local machine by default, which lets visitors avoid the rate limit.

### Web application

Run these in `web/`.

| Task | Command |
|---|---|
| Install | `npm ci` |
| Start, reloading on changes | `npm run dev` |

It expects the API at `http://localhost:8000`. Set `SPAMSHIELD_API_URL` to use another address.

### Legacy application

Run these in the repository root, in a separate virtual environment.

| Task | Command |
|---|---|
| Install | `pip install -r requirements-dev.txt` |
| Start Streamlit | `streamlit run app.py` |
| Start the legacy API | `uvicorn api.main:app --port 8001` |

The port differs from the default because the new API uses 8000.

## Tests and checks

CI runs all of these. The audits and the Compose smoke test are in `.github/workflows/ci.yml`.

| Part | Commands |
|---|---|
| Backend | `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`, `uv run lint-imports`, `uv run pytest` |
| Web | `npm run format:check`, `npm run typecheck`, `npm run lint`, `npm test`, `npm run build` |
| Legacy | `pytest` |

The backend tests need PostgreSQL and Redis. They use a database called `spamshield_test` and refuse to run migrations on one whose name does not end in `_test`. With the Compose database, create it once:

```bash
docker compose exec postgres createdb --username spamshield spamshield_test
```

`uv run pytest -m "not services"` runs most of the tests that need neither.

## Common changes

**Change the database.** Edit the models, then create a migration and review it before committing. Tests fail if models and migrations disagree, or if a migration cannot be undone.

```bash
uv run alembic revision --autogenerate --rev-id 0002 -m "describe the change"
```

New model modules must also be imported in `migrations/env.py`.

**Add a backend dependency.** Use `uv add`, and commit `pyproject.toml` with `uv.lock`.

**Update legacy dependencies.** Edit `requirements.in` or `requirements-dev.in`, then regenerate both lock files:

```bash
uv pip compile --universal --python-version 3.11 --no-header requirements.in -o requirements.txt
```

```bash
uv pip compile --universal --python-version 3.11 --no-header -c requirements.txt requirements-dev.in -o requirements-dev.txt
```

**Add a backend module.** Follow `system` and `detection`. Modules may use `core` but not each other, and only `detection/legacy.py` may import legacy code. `uv run lint-imports` checks this; add new modules to its rules in `pyproject.toml`.
