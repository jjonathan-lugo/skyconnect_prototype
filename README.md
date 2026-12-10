# SkyConnect Prototype

A prototype of crew scheduling with a mandatory rest-compliance check, using synthetic data only. The scope, architecture, and rules are in the [project brief](docs/SkyConnect_Project_Brief.md).

**Current state:** the whole backend works through the API: login, crew assignments, alerts, schedules, and the audit log. There are no screens for this yet.

| Part | Technology | Address |
|---|---|---|
| Frontend | React + Vite | http://localhost:5173 |
| Backend | FastAPI | http://localhost:8000 (API docs at `/docs`) |
| Database | PostgreSQL 17 | Only reachable from inside Docker Compose |

## Start the app

You need Docker and Node 24.

Create your settings file and a random secret key:

```bash
cp .env.example .env
openssl rand -hex 32
```

In `.env`, set `SECRET_KEY` to that random value and `SEED_PASSWORD` to a password of your choice. Then start the database and backend:

```bash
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

With the backend running, load the data from section 11 of the brief:

```bash
docker compose exec backend python -m app.seed
```

This resets the database to the same starting point every time. It deletes everything else, including assignments made during a demo.

All logins use the password from `SEED_PASSWORD`: `scheduler1` (scheduler), `ana` and `ben` (pilots), `maria` and `david` (flight attendants). All flight times are local Miami time.

## Log in

Load the demo data first. `POST /auth/login` sets a cookie that keeps you logged in for 8 hours. `GET /auth/me` shows who is logged in.

In Postman, send `POST http://localhost:8000/auth/login` with this JSON body. Postman saves the cookie and sends it with later requests.

```json
{ "username": "scheduler1", "password": "<your SEED_PASSWORD>" }
```

| Response | Meaning |
|---|---|
| 400 | Invalid input, such as a missing password |
| 401 | Wrong username or password, or not logged in |
| 403 | Logged in, but not allowed |

Every route needs a login except `/auth/login`, `/health`, and the API docs (`/docs` and `/openapi.json`), which are public for local development only.

## View schedules, alerts, and the audit log

| Route | Who can use it | What it shows |
|---|---|---|
| `GET /crew/C001/assignments` | That crew member, or a scheduler | Their active assignments with flight details |
| `GET /alerts` | Anyone logged in | Their own alerts, newest first |
| `POST /alerts/1/acknowledge` | The alert's owner | Marks alert 1 as acknowledged |
| `GET /crew` | Scheduler | All crew |
| `GET /segments` | Scheduler | All flights, including ones with no crew |
| `GET /assignments` | Scheduler | All active assignments |
| `GET /audit-log` | Scheduler | Who changed what, when, and why, newest first |

Crew members get an alert each time they are assigned to a flight. Asking for another crew member's schedule returns 403, and using someone else's alert returns 404.

## Assign crew

Log in as `scheduler1` first. Only schedulers can use these routes.

| Route | JSON body | What it does |
|---|---|---|
| `GET /segments/S101/suggestions` | none | Lists crew who can be assigned right now |
| `POST /assignments/suggested` | `{"crew_id": "C001", "segment_id": "S101"}` | Assigns someone from that list |
| `POST /assignments` | `{"crew_id": "C001", "segment_id": "S101", "reason": "Covering a sick call"}` | Assigns a hand-picked person (an override) |
| `POST /assignments/5/replace` | `{"crew_id": "C001", "reason": "Ben is sick"}` | Replaces the person on assignment 5 (an override) |

Every assignment goes through the same rest check and one-pilot rule. A replacement must also have the same role as the person they replace.

| Response | Meaning |
|---|---|
| 201 | Saved, with its audit record, event, and alert |
| 400 | Invalid input, such as a missing reason |
| 403 | Only schedulers can assign crew |
| 404 | The crew member, segment, or assignment does not exist |
| 409 | The assignment breaks a rule; the response gives the reason |

A failed request changes nothing.

## Configuration

Settings live in `.env`, which git ignores. `.env.example` lists them with placeholder values. After changing `.env`, run `docker compose up -d` to apply it.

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
