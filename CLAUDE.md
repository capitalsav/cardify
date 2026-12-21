# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Cardify: a FastAPI backend (`backend/`) and a Next.js frontend (`frontend/`), run together with Docker Compose alongside Postgres. LLM integration (generating cards from text) is planned but not built yet.

## Commands

Everything runs through Docker Compose from the repo root. `docker compose` reads `.env` (copy from `.env.example`); it needs `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`.

```bash
docker compose up --build -d          # web :3000, api :8000, db (internal only)
docker compose ps                     # all three should be (healthy)
```

Backend commands use a one-off container with `backend/` mounted, so they see current files without a rebuild. `--user` makes files they write (pytest cache, migrations) belong to the host user:

```bash
# Tests
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/backend:/app" api pytest
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/backend:/app" api pytest tests/test_auth.py
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/backend:/app" api pytest tests/test_auth.py::test_login_returns_the_user
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/backend:/app" api pytest -k logout

# Migrations (Alembic)
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/backend:/app" api alembic revision --autogenerate -m "message"
docker compose run --rm -v "$PWD/backend:/app" api alembic upgrade head
docker compose run --rm -v "$PWD/backend:/app" api alembic check   # models match the DB?
```

`docker compose exec api ...` runs in the long-lived container, whose code is baked into the image: after adding a migration or code, it only sees the change after `docker compose up --build -d api`.

Frontend (Node 26 locally; `npm` only):

```bash
cd frontend && npm run dev     # or: npm run lint / npm run build
```

There is no backend linter or formatter configured.

## Architecture

### Docker

- `backend/Dockerfile` has stages `base` → `dev` (adds `requirements-dev.txt`: pytest, httpx2) and `prod` (last stage, so the default build target). Compose builds `target: dev` for local work; production images must not contain test tools.
- `frontend/Dockerfile` is a multi-stage build of Next.js `output: "standalone"`.
- `web` reaches the API server-side at `API_URL=http://api:8000`. Postgres is not published to the host.

### Backend (`backend/app/`)

- `config.py`: pydantic-settings `Settings`, read once from the environment on first import. Secrets and token lifetime have no defaults on purpose.
- `db.py`: engine, `SessionLocal`, `Base` (with a constraint naming convention that Alembic relies on), `get_db`.
- `models/` (SQLAlchemy) and `schemas/` (Pydantic) are separate layers: models are tables, schemas are API request/response shapes. Each is a package with one module per resource; every model must be imported in `models/__init__.py` so `alembic/env.py` (which imports `app.models`) sees it for autogenerate.
- `dependencies.py`: shared FastAPI dependencies. `DbSession` and `CurrentUser`; add `user: CurrentUser` to an endpoint to require login.
- `routers/`: one `APIRouter` per area, mounted in `main.py`.
- `security.py`: Argon2 hashing (pwdlib) and HS256 JWTs (PyJWT).

### Auth flow

- Login sets the JWT in an **httpOnly cookie** `access_token` (`SameSite=Lax`, `Secure` unless `COOKIE_SECURE=false`). There is no Bearer-token flow; the frontend can't read the token and calls `GET /auth/me` to learn who is logged in.
- `get_current_user` reads the cookie, decodes the token, and loads the user from the DB on every request, so deleted/inactive users lose access immediately. All its failures return the same 401 `"Not authenticated"`.
- Login returns one 401 `"Invalid email or password"` for every failure and always runs exactly one password check (against `DUMMY_HASH` for unknown emails), so neither the message nor timing reveals registered emails. Keep both properties when changing login.
- Emails are trimmed and lowercased by the `NormalizedEmail` schema type, so lookups compare normalized values. `users.hashed_password` is nullable for planned external sign-in (e.g. Google).
- Logout only deletes the browser cookie (attributes must match those set at login); tokens are not revoked server-side.

### Tests (`backend/tests/`)

- `conftest.py` **forcibly overrides** `DATABASE_URL` (DB name + `_test`, e.g. `cardify_test`), `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` and `COOKIE_SECURE=false` at import time, before anything imports `app`. Never import `app` at the top of `conftest.py`. It aborts if the DB name doesn't end in `_test`.
- Fixtures: `test_database` (session scope) drops and recreates the test DB and runs `alembic upgrade head`, so migrations are tested too; `db_session` wraps each test in a transaction joined with `join_transaction_mode="create_savepoint"` and rolls it back, so `commit()` in app code is safe; `client` is a `TestClient` with `get_db` overridden to `db_session`.
- Tests that don't request these fixtures never touch Postgres.

## Workflow

- The maintainer writes and applies Alembic migrations themselves; don't generate migration files unless asked. A model change must match its migration exactly (`alembic check` should report no changes).
- Branches: `feature/<name>` off `development`, merged into `development` via pull request.
- `frontend/AGENTS.md` applies to frontend work: this Next.js version (16.5) differs from older ones, so read the bundled docs in `frontend/node_modules/next/dist/docs/` before writing frontend code.
