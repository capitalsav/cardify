# Cardify

A web app for cards about any topic: a summary, facts and images. It has a
FastAPI backend, a Next.js frontend and a Postgres database.

## Getting started

You need Docker with Docker Compose. Run all commands from the repo root.

1. Create your settings file:

   ```bash
   cp .env.example .env
   ```

   Then replace the example values in `.env`:

   | Setting | Value |
   |---|---|
   | `POSTGRES_USER`, `POSTGRES_DB` | Any name, e.g. `cardify` |
   | `POSTGRES_PASSWORD` | Any password of letters and digits |
   | `SECRET_KEY` | A long random string, e.g. from `openssl rand -hex 32` |
   | `ACCESS_TOKEN_EXPIRE_MINUTES` | How long a login lasts, e.g. `60` |

2. Start the app:

   ```bash
   docker compose up --build -d
   ```

3. Create the database tables. Repeat this when you pull new migrations:

   ```bash
   docker compose run --rm -v "$PWD/backend:/app" api alembic upgrade head
   ```

4. Open http://localhost:3000/register and create an account. No emails are
   sent, so a made-up address such as `demo@example.com` works.

5. Add the demo cards to your account, using the email you registered with:

   ```bash
   docker compose run --rm -v "$PWD/backend:/app" api python -m app.load_demo_cards demo@example.com
   ```

   You can run this again at any time: it only adds cards you don't have yet.

The app runs at http://localhost:3000 and the API docs are at
http://localhost:8000/docs.

## Tests

```bash
# Backend
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/backend:/app" api pytest

# Frontend (needs Node.js; run `npm install` in frontend/ first)
cd frontend && npm test
```

## Demo cards

Each demo card is a JSON file in `backend/app/demo_cards/`. To add one, put a
new file there and run the command from step 5. The format is defined in
`backend/app/schemas/card.py`, and the backend tests check every file.
