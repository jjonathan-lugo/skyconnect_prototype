# SkyConnect Prototype

A prototype of crew scheduling with a mandatory rest-compliance check, using synthetic data only. The scope, architecture, and rules are in the [project brief](docs/SkyConnect_Project_Brief.md).

**Current state:** project skeleton only. The app has a health check and no features yet.

| Part | Technology | Address |
|---|---|---|
| Frontend | React + Vite | http://localhost:5173 |
| Backend | FastAPI | http://localhost:8000 (API docs at `/docs`) |
| Database | PostgreSQL 17 | Only reachable from inside Docker Compose |

## Start in GitHub Codespaces

1. On GitHub, select **Code > Codespaces > Create codespace**. Setup installs the frontend packages and creates `.env`.
2. Start the database and backend:

   ```bash
   docker compose up --build
   ```

3. In a second terminal, start the frontend:

   ```bash
   cd frontend
   npm run dev
   ```

4. Open port **5173** from the **Ports** tab. Ports can stay private, because the page reaches the backend through the Vite server.

## Start on your own machine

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

## Configuration

Settings live in `.env`, which git ignores. `.env.example` lists them with placeholder values.

Postgres only reads its username, password, and database name when it first creates its data. To change them later, update `.env` (including `DATABASE_URL`), then run `docker compose down -v`, which deletes the database data, and start again.

## Project structure

```
.devcontainer/       Codespaces setup (Python, Node, Docker)
docker-compose.yml   PostgreSQL and the backend
backend/app/         One folder per module: auth, crew_scheduling, alerts, audit, health
backend/tests/       pytest tests
frontend/            React app
docs/                Project brief
```

Each backend module has the same layers: `routes.py` (API) → `service.py` (logic) → `repository.py` (data access).
