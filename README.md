# SkyConnect Prototype

A prototype of crew scheduling with a mandatory rest-compliance check, using synthetic data only. The scope, architecture, and rules are in the [project brief](docs/SkyConnect_Project_Brief.md).

**Current state:** the database tables and demo data exist. The app has a health check and no features yet.

| Part | Technology | Address |
|---|---|---|
| Frontend | React + Vite | http://localhost:5173 |
| Backend | FastAPI | http://localhost:8000 (API docs at `/docs`) |
| Database | PostgreSQL 17 | Only reachable from inside Docker Compose |

## Start the app

You need Docker and Node 24.

```bash
cp .env.example .env
docker compose up --build
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. The page should show "Backend: ok" and "Database: connected".

## Run the tests

With `docker compose up` running:

```bash
docker compose exec backend pytest
```

## Check the health endpoint

```bash
curl -i http://localhost:8000/health
```

| Database | Status code | Body |
|---|---|---|
| Connected | 200 | `{"status":"ok","database":"connected"}` |
| Disconnected | 503 | `{"status":"ok","database":"disconnected"}` |

`status` describes the backend itself, so it is `ok` whenever the backend can answer.

## Stop

```bash
docker compose down      # keeps the database data
docker compose down -v   # also deletes the database data
```

## Database tables

The tables are in [db/schema.sql](db/schema.sql). Postgres loads that file only when it creates a new database, so reset the database after changing it. This deletes all data:

```bash
docker compose down -v
docker compose up --build
```

List the tables:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt"'
```

## Demo data

Set `SEED_PASSWORD` in `.env`, then load the data from section 11 of the brief:

```bash
docker compose up -d   # picks up the new .env value
docker compose exec backend python -m app.seed
```

This resets the database to the same starting point every time. It deletes everything else, including assignments made during a demo.

All logins use the password from `SEED_PASSWORD`: `scheduler1` (scheduler), `ana` and `ben` (pilots), `maria` and `david` (flight attendants). All flight times are local Miami time.

## Configuration

Settings live in `.env`, which git ignores. `.env.example` lists them with placeholder values.

Postgres only reads its username, password, and database name when it first creates its data. To change them later, update `.env` (including `DATABASE_URL`), then run `docker compose down -v`, which deletes the database data, and start again.

## Project structure

```
docker-compose.yml   PostgreSQL and the backend
db/schema.sql        Database tables
backend/app/         One folder per module: auth, crew_scheduling, alerts, audit, health
backend/tests/       pytest tests
frontend/            React app
docs/                Project brief and the original Assignment 3 schema
```

Each backend module has the same layers: `routes.py` (API) → `service.py` (logic) → `repository.py` (data access).
