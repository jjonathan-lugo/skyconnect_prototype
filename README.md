# SkyConnect Prototype

A prototype of crew scheduling with a mandatory rest-compliance check, using synthetic data only. The scope, architecture, and rules are in the [project brief](docs/SkyConnect_Project_Brief.md).

Schedulers assign, override, and replace crew, and every assignment must pass the rest check. Crew members see their schedule and acknowledge their alerts.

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

In a third terminal, from the project folder, load the demo data:

```bash
docker compose exec backend python -m app.seed
```

Open http://localhost:5173 and log in.

## Demo walkthrough

All logins use your `SEED_PASSWORD`.

1. Log in as `scheduler1` and open flight **SC101**.
2. Under **Assign manually**, choose Ben Carter and give a reason. It is refused: "Only 8h rest since previous duty (SC091); minimum is 10h". Nothing is saved.
3. Under **Suggested crew**, select **Assign** next to Ana Torres.
4. Open flight **SC401** and replace Ben Carter with Ana Torres, giving a reason.
5. Open the **Audit log** to see who changed what, and why.
6. Log out, then log in as `ana`. Her schedule shows the new flights, and she can acknowledge her alerts.

Run the seed command again to start over. Each browser holds one login at a time, so use a private window to show the scheduler and a crew member side by side. Screens do not update by themselves; refresh to see changes made in another window.

## Run the tests

With `docker compose up` running:

```bash
docker compose exec backend pytest
```

## Test the API with Postman

[postman/SkyConnect.postman_collection.json](postman/SkyConnect.postman_collection.json) has a request for each demo case. Each name ends with the expected status code, and each request checks its own result.

1. In Postman, select **Import** and choose that file.
2. Open the collection's **Variables** tab and set `password` to your `SEED_PASSWORD`. Do not export the collection with your password in it.
3. Reset the data: `docker compose exec backend python -m app.seed`
4. Run the requests in order, one at a time or with **Run collection**.

Reset the data again before another full run.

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

Load the demo data first. `POST /auth/login` sets a cookie that keeps you logged in for 8 hours. `GET /auth/me` shows who is logged in, and `POST /auth/logout` logs out.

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
postman/             API test collection
docs/                Project brief and the original Assignment 3 schema
```

Each backend module has the same layers: `routes.py` (API) → `service.py` (logic) → `repository.py` (data access).
