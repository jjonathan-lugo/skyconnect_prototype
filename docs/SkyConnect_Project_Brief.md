# SkyConnect Prototype – Project Brief (AI Context File)

> Paste or attach this file at the start of every AI session. Tell the AI: "Follow this brief. If a request conflicts with it, point out the conflict instead of guessing."
> All decisions are filled in. Update this file whenever a decision changes.

---

## 1. What we are building

SkyConnect Airlines' Smart Flight Operations Management System has crew scheduling problems: assignments are made by hand, and two FAA Part 117 crew rest violations were flagged this quarter. This prototype shows one slice of the full system: **creating and overriding crew assignments with a mandatory rest-compliance check.** It runs locally and uses **synthetic data only**.

## 2. The workflow (end to end)

1. Scheduler logs in and opens the crew assignment screen.
2. Scheduler assigns a crew member to a flight segment (automated suggestion or manual choice).
3. The system runs the **single shared FAA 117 rest check** on the assignment.
4. **If the check fails:** nothing is saved, the scheduler sees the specific reason (e.g. "Only 7h rest since previous duty; minimum is X h"), and a conflict alert is created for the scheduler.
5. Scheduler changes the assignment (different crew member, or an override with a written reason).
6. The override **also** goes through the rest check. Overrides can never skip it.
7. **If the check passes:** the assignment, its audit record, and an "assignment changed" event are saved in **one transaction** (all or nothing).
8. Crew member logs in and sees the updated assignment and any alerts on **their own** schedule only.

## 3. Roles and permissions

| Action | Scheduler | Crew Member |
|---|---|---|
| Log in | ✅ | ✅ |
| View all crew and assignments in their base | ✅ | ❌ |
| View own schedule and alerts | n/a | ✅ |
| Create assignment | ✅ | ❌ (403 Forbidden) |
| Submit manual override (reason required) | ✅ | ❌ (403 Forbidden) |
| Acknowledge own alerts | ✅ | ✅ |
| View audit log | ✅ | ❌ |

Role checks happen **twice** for sensitive actions: once in the request middleware ("gateway") and again inside the crew scheduling logic before an override (from ADR-11).

## 4. Requirements in scope

| ID | Requirement | What the prototype does |
|---|---|---|
| FR3-01 | Generate crew assignment | Scheduler creates assignments; system can suggest crew who pass the rest check |
| FR3-02 | Manually override crew assignment | Scheduler-only override with a required reason; still passes the rest check; audited |
| FR3-03 | View schedule (crew app) | Crew member's schedule page (web page, standing in for the mobile app) |
| FR1-02 | Receive and respond to alerts | Conflict alert created on a failed check; user can acknowledge it |
| NFRRel-02 | FAA 117 rest always enforced | No code path saves an assignment without passing the check |
| NFRReus-09 | Reused rest check | One rest-check function called by both create and override |
| NFRSec-06 | Authentication, role checks, logging | Login, hashed passwords, role checks, audit log |

**Out of scope:** passenger notification and rebooking, ACARS/MRO/Sabre integration, mobile apps, cloud deployment, multiple hubs, offline sync.

## 5. Architecture: Assignment 3 vs. the prototype

The prototype follows the Assignment 3 structure but is simplified to run on one machine. Each row below is a "change made during implementation" for Part 4.

| Assignment 3 design | Prototype version | Reason |
|---|---|---|
| Microservices (ADR-01) | One backend app split into separate modules: `auth`, `crew_scheduling` (contains `rest_check`), `alerts`, `audit` | One developer, local demo; module boundaries keep the same separation |
| Event streaming platform (ADR-02) | An `events` table written in the same transaction as the change, plus a simple in-process event handler that creates alerts | Keeps the "change and event never disagree" rule (ADR-08) without running an event broker |
| API Gateway (ADR-03) | Single backend entry point with auth and role-check middleware on every route | Same "one controlled entry point" idea; no external systems in scope |
| Layered inside each service (ADR-04) | Kept: routes (API) → service logic (rest check lives here) → data access | Guarantees the rest check can't be skipped |
| MVC in apps (ADR-05) | Kept, as a web frontend: views for scheduler and crew | Mobile app is out of scope |
| Relational + NoSQL (ADR-08/09) | Relational only | Passenger data is out of scope |
| Hybrid cloud (ADR-06/07) | Runs locally | Cloud not required by the assignment |
| Identity & access service (ADR-11) | Auth module: login, hashed passwords, session/token, roles | Same responsibilities, in-process |

## 6. Database (from the Assignment 3 schema, plus additions)

**From Assignment 3 (keep these names):**

- `crew_member` (crew_id PK, name, role, base_location)
- `flight_segment` (segment_id PK, flight_number, departure_airport, arrival_airport, departure_time, arrival_time)
- `crew_assignment` (assignment_id PK, crew_id FK, segment_id FK, source, rest_check_passed BOOLEAN CHECK true, created_at, UNIQUE(crew_id, segment_id))
- `assignment_audit` (audit_id PK, assignment_id FK, changed_by, change_reason, changed_at)

**Added for the prototype:**

- `app_user` (user_id PK, username UNIQUE, password_hash, role ['scheduler' | 'crew'], crew_id FK nullable). Links a crew login to their crew record.
- `alert` (alert_id PK, recipient_user_id FK, type, message, acknowledged BOOLEAN, created_at)
- `event` (event_id PK, type, payload, created_at). Written in the same transaction as the change.

**Rules:**
- The `CHECK (rest_check_passed)` constraint means the database itself refuses an assignment that did not pass.
- Assignment + audit + event are saved in one transaction.
- Prevent two overlapping assignments for the same crew member (concurrency rule from Assignment 3).

## 7. The rest rule (simplified)

- One function, `check_rest(crew_id, new_segment) → pass/fail + reason`, used by **every** path that saves an assignment.
- Rule: minimum rest between the end of the crew member's previous duty and the start of the new one = **10 consecutive hours**. Also reject overlapping duty.
  - Pilots: 14 CFR 117.25(e) requires at least 10 consecutive hours of rest immediately before a flight duty period.
  - Flight attendants: Part 117 covers only flightcrew (pilots). Flight attendants fall under 14 CFR 121.467, which since the 2022 amendment requires at least 10 consecutive hours of rest after a duty period of 14 hours or less.
  - Not modeled: the 8-hour sleep opportunity, the 30-hour weekly rest, cumulative limits, and the longer rest required after duty periods over 14 hours.
- If the crew member has no recorded duty history, the check refuses to approve (Assignment 3 risk mitigation).
- The portfolio must state that this is a simplified version of Part 117.

## 8. Validation and error handling

- Every input is validated on the server: required fields, IDs that exist, arrival after departure, override reason required (and length-limited).
- Errors return clear messages and the correct status codes (400 invalid input, 401 not logged in, 403 wrong role, 404 not found, 409 rest conflict or overlap).
- A failed save leaves the database unchanged.
- The UI shows the reason; it never shows a raw stack trace.

## 9. Security rules

- Passwords hashed (never stored or logged in plain text).
- No secrets hardcoded; use a `.env` file excluded from git.
- Every route except login requires authentication.
- Crew members can only read their own data (check ownership, not just role).
- Parameterized queries only (no string-built SQL).

## 10. Tech stack

- AI tool: Claude Code (run in the Codespace terminal)
- Dev environment: GitHub Codespaces, defined by a `.devcontainer/` config so every teammate gets the same setup
- Running the app: Docker Compose inside the Codespace (PostgreSQL + backend); ports forwarded for the frontend and API
- Backend: Python + FastAPI (Pydantic models for input validation)
- Database: PostgreSQL (matches the Assignment 3 schema syntax, CHECK constraints, transactions, row locking)
- Frontend: React + Vite (scheduler view + crew view)
- Testing: pytest + FastAPI TestClient (automated) and a Postman collection (manual API tests, screenshots for Part 6)

## 11. Seed data (synthetic)

- 1 scheduler login, 3–4 crew member logins (mix of pilots and flight attendants), each with a linked `crew_member` record.
- 6–8 flight segments out of MIA over two days.
- Existing assignments set up so that at least one new assignment **will fail** the rest check and one **will pass**. These are your demo and test cases.

## 12. Instructions for the AI

- Build one layer at a time; don't build features I didn't ask for.
- Before writing code, explain your plan and list any assumptions.
- Tag functions and routes with the requirement ID they implement (e.g. `# FR3-02`).
- Don't change the database schema or architecture above without saying so explicitly.
- After each step, tell me how to run it and how to test it.
