# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Cardify: a FastAPI backend (`backend/`) and a Next.js frontend (`frontend/`), run together with Docker Compose alongside Postgres. The LLM layer (`backend/app/llm/`) is built, but generating cards from a term the user types is not; until then, cards come from demo JSON files.

## Commands

Everything runs through Docker Compose from the repo root. `docker compose` reads `.env` (copy from `.env.example`); it needs `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`. `LLM_MODEL` and `OPENAI_API_KEY` are optional: without a key, everything except LLM calls works.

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

# Demo cards: save backend/app/demo_cards/*.json for a registered user (skips titles they already have)
docker compose run --rm -v "$PWD/backend:/app" api python -m app.load_demo_cards you@example.com

# LLM: send one small real request to check the key and model (costs a fraction of a cent)
docker compose run --rm -v "$PWD/backend:/app" api python -m app.check_llm
```

`docker compose exec api ...` runs in the long-lived container, whose code is baked into the image: after adding a migration or code, it only sees the change after `docker compose up --build -d api`.

Frontend (Node 26 locally; `npm` only). Copy `frontend/.env.example` to `frontend/.env.local` for `npm run dev` (`API_URL=http://localhost:8000`):

```bash
cd frontend && npm run dev     # or: npm run lint / npm run build
npm test                       # Vitest unit tests (npm run test:watch to re-run on save)
npx tsc --noEmit               # type check
```

`docker compose up` also starts `web` on :3000, so `npm run dev` moves to :3001 unless you `docker compose stop web`. `npm run build` downloads Google Fonts, so it needs network access.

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
- `llm/`: text generation that isn't tied to one provider. Call `generate()` from `llm/factory.py` with a Pydantic `schema`; it returns a checked object or raises an `LLMError`, whose `code` is safe to store.
  - Models are named `provider/model` (e.g. `openai/gpt-6-luna`). `LLM_MODEL` is the default; a call can pass another.
  - Each provider has one module and turns its own errors into those in `base.py`. Nothing outside that module may import the provider's library.
  - To add a provider: add its key to `config.py`, `docker-compose.yml` and `.env.example`, write its module, and register it in `PROVIDERS`.

### Frontend (`frontend/src/`)

- The browser only talks to Next.js. Server Actions and Server Components call FastAPI server-side at `API_URL`; Next copies FastAPI's `access_token` cookie to the browser on login and deletes it on logout.
- `lib/` (server-only modules import `"server-only"`):
  - `api.ts`: `apiFetch` (no-store, 10 s timeout, throws `ApiError` with the API's `detail`).
  - `session.ts`: reads, copies and deletes the token cookie; `COOKIE_SECURE` is parsed like the backend's.
  - `dal.ts`: `getCurrentUser()` (asks `GET /auth/me`, cached per render; 401 → null) and `requireUser()` (redirects to `/login`).
  - `validation/`: zod schemas mirroring the backend's rules.
  - `types/`: one module per API resource.
  - `cards.ts`: `getCards()` and `getCard(id)`; both redirect to `/login` without a valid session, and `getCard` returns null for a missing card.
  - `format-fact.ts`: turns a fact's value into text ("up to 5 kg").
- `components/cards/`: `CardTile` (dashboard: photo, title, one category), `CardView` (full card on `/dashboard/cards/[id]`), `CardMessage` (pending, failed, loading) and `CardPhoto` (shows `/card-placeholder.svg` if a photo is missing or fails to load). Photos use `unoptimized`, because they can come from any website and `next/image` would otherwise need each one listed in `next.config.ts`.
- `app/actions/auth.ts`: `register`, `login`, `logout` Server Actions. Forms use `useActionState`; the action returns the email (never the password) so the field can be refilled.
- Cache Components is on: anything reading cookies (e.g. `getCurrentUser`) must sit inside `<Suspense>`, and `redirect()` must be called outside `try`.
- `proxy.ts` (must live in `src/`) only does an optimistic check: no cookie on `/dashboard/*` → `/login`. It must never redirect away from `/login` or `/register` based on the cookie (an expired cookie would loop); those pages redirect real users via `RedirectIfLoggedIn`.
- UI: Tailwind v4 through the `@tailwindcss/turbopack` loader (no PostCSS) and shadcn/ui (`radix-nova`). Add components with `npx shadcn@latest add <name>` from `frontend/`; files in `components/ui/` are generated, so leave their style as is. `shadcn init` can rewrite `globals.css`: the `@theme inline` fonts must point at `--font-geist-sans` / `--font-geist-mono` from `layout.tsx`.
- Unit tests: Vitest in the node environment, `src/**/*.test.ts` next to the code. `server-only` is aliased to its empty module. Fake only the edges (`next/headers`, `next/navigation`, `fetch`) and let the real `api`/`session`/validation code run between them.

### Auth flow

- Login sets the JWT in an **httpOnly cookie** `access_token` (`SameSite=Lax`, `Secure` unless `COOKIE_SECURE=false`). There is no Bearer-token flow; the frontend can't read the token and calls `GET /auth/me` to learn who is logged in.
- `get_current_user` reads the cookie, decodes the token, and loads the user from the DB on every request, so deleted/inactive users lose access immediately. All its failures return the same 401 `"Not authenticated"`.
- Login returns one 401 `"Invalid email or password"` for every failure and always runs exactly one password check (against `DUMMY_HASH` for unknown emails), so neither the message nor timing reveals registered emails. Keep both properties when changing login.
- Emails are trimmed and lowercased by the `NormalizedEmail` schema type, so lookups compare normalized values. `users.hashed_password` is nullable for planned external sign-in (e.g. Google).
- Logout only deletes the browser cookie (attributes must match those set at login); tokens are not revoked server-side.
- Since logout doesn't revoke tokens, a stolen cookie works until it expires. The frontend's logout still calls `POST /auth/logout` (best-effort) so server-side revocation can be added later without frontend changes.

### Cards

- Each card has one owner (`cards.owner_id`; deleting a user deletes their cards). The same term can have many cards.
- `status` is `pending`, `ready` or `failed`. The row is meant to be created as `pending` before the LLM answers, so `title` and `content` are nullable. `error_code` holds only a short code; error details belong in the server logs.
- `content` is JSONB, checked by `CardContent` in `schemas/card.py` before saving (save `model_dump(mode="json")`). Postgres doesn't check it. The title is only in its own column, never in `content`.
- Fact labels are free text, but values must be one of four types: `text`, `number`, `range` (one end may be missing), `list`. A new type needs changes in `schemas/card.py`, `lib/types/card.ts` and `lib/format-fact.ts`.
- The first image is the primary one. Images are links to other websites; check each license and fill in the credit fields, which the card page shows under the photo.
- `GET /cards` and `GET /cards/{id}` return only the user's own cards. Someone else's card gives the same 404 as a missing one.
- `GeneratedCard` (title + content) is the shape of a demo file, and later of the LLM's answer.

### Tests (`backend/tests/`)

- `conftest.py` **forcibly overrides** `DATABASE_URL` (DB name + `_test`, e.g. `cardify_test`), `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` and `COOKIE_SECURE=false` at import time, before anything imports `app`. Never import `app` at the top of `conftest.py`. It aborts if the DB name doesn't end in `_test`.
- Fixtures: `test_database` (session scope) drops and recreates the test DB and runs `alembic upgrade head`, so migrations are tested too; `db_session` wraps each test in a transaction joined with `join_transaction_mode="create_savepoint"` and rolls it back, so `commit()` in app code is safe; `client` is a `TestClient` with `get_db` overridden to `db_session`.
- Tests that don't request these fixtures never touch Postgres.
- `test_load_demo_cards.py` reads the real files in `app/demo_cards/`, so a broken demo card fails the tests.
- `conftest.py` also sets a fake LLM model and key. Tests must never call a real provider: `test_llm_openai.py` runs the real library with a fake network (`httpx2.MockTransport`).

## Workflow

- The maintainer writes and applies Alembic migrations themselves; don't generate migration files unless asked. A model change must match its migration exactly (`alembic check` should report no changes).
- Branches: `feature/<name>` off `development`, merged into `development` via pull request.
- `frontend/AGENTS.md` applies to frontend work: this Next.js version (16.5) differs from older ones, so read the bundled docs in `frontend/node_modules/next/dist/docs/` before writing frontend code.
- The root `.gitignore` is a Python template whose `lib/` rule would hide `frontend/src/lib/`; it's re-included with `!frontend/src/lib/`. Check `git status` when adding new top-level folder names.
- The maintainer runs `npm install` / `npx` commands that change dependencies themselves; suggest the exact commands instead of running them.
- Work in small steps (one file or one feature at a time) and wait for approval before the next; the maintainer commits, so suggest commit messages.
