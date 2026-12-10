# SkyConnect Prototype – Project Brief (AI Context File)

> Paste or attach this file at the start of every AI session. Tell the AI: "Follow this brief. If a request conflicts with it, point out the conflict instead of guessing."
> All decisions are filled in. Update this file whenever a decision changes.

---

## 1. What we are building

SkyConnect Airlines' Smart Flight Operations Management System has crew scheduling problems: assignments are made by hand, and two FAA Part 117 crew rest violations were flagged this quarter. This prototype shows one slice of the full system: **creating and overriding crew assignments with a mandatory rest-compliance check.** It runs locally and uses **synthetic data only**.

## 2. The workflow (end to end)

1. Scheduler logs in and opens the crew assignment screen.
2. Scheduler assigns a crew member to a flight segment, either by accepting a crew member from the system's suggestion list (crew who currently pass the rest check) or by choosing manually.
3. The system runs the **single shared rest check** (FAA rules simplified, see section 7) on the assignment.
4. **If the check fails:** nothing is saved and the scheduler sees the specific reason on screen (e.g. "Only 7h rest since previous duty; minimum is 10h"). No alert record is created for a failed check.
5. Scheduler changes the assignment. An **override** is either (a) choosing crew manually instead of from the suggestion list, or (b) replacing the crew member already assigned to a segment. Both require a written reason. When (b) replaces someone, the old assignment is marked inactive, not deleted, so its audit history stays.
6. The override **also** goes through the rest check. Overrides can never skip it.
7. **If the check passes:** the assignment, its audit record, and an "assignment changed" event are saved in **one transaction** (all or nothing).
8. Crew member logs in and sees their active assignments and their alerts on **their own** schedule only. A crew member gets an alert when they are assigned to a segment. (Being removed by an override does not create an alert in this prototype.)

## 3. Roles and permissions

| Action | Scheduler | Crew Member |
|---|---|---|
| Log in | ✅ | ✅ |
| View all crew and assignments | ✅ | ❌ |
| View own schedule and alerts | n/a | ✅ |
| Create assignment | ✅ | ❌ (403 Forbidden) |
| Submit manual override (reason required) | ✅ | ❌ (403 Forbidden) |
| Acknowledge own alerts | ✅ | ✅ |
| View audit log | ✅ | ❌ |

The login check runs in the request middleware ("gateway") on every route that is not public. The role check runs on each route, just before the route's code, because routes need different roles. For sensitive actions the role check happens **twice**: once on the route and again inside the crew scheduling logic before an override (from ADR-11).

## 4. Requirements in scope

| ID | Requirement | What the prototype does |
|---|---|---|
| FR3-01 | Generate crew assignment | Scheduler creates assignments; system suggests crew for a segment who pass the rest check |
| FR3-02 | Manually override crew assignment | Scheduler-only override (manual pick or replacement) with a required reason; still passes the rest check; replaced assignment marked inactive; audited |
| FR3-03 | View schedule (crew app) | Crew member's schedule page (web page, standing in for the mobile app) |
| FR1-02 | Receive and respond to alerts | Crew member receives an alert when assigned to a segment and can acknowledge it |
| NFRRel-02 | FAA rest rules always enforced (simplified; see section 7) | No code path saves an assignment without passing the check |
| NFRReus-09 | Reused rest check | One rest-check function called by both create and override |
| NFRSec-06 | Authentication, role checks, logging | Login, hashed passwords, role checks, audit log |

**Out of scope:** passenger notification and rebooking, ACARS/MRO/Sabre integration, mobile apps, cloud deployment, multiple hubs, offline sync.

## 5. Architecture: Assignment 3 vs. the prototype

The prototype follows the Assignment 3 structure but is simplified to run on one machine. Each row below is a "change made during implementation" for Part 4.

| Assignment 3 design | Prototype version | Reason |
|---|---|---|
| Microservices (ADR-01) | One backend app split into separate modules: `auth`, `crew_scheduling` (contains `rest_check`), `alerts`, `audit` | Solo developer, local demo; module boundaries keep the same separation |
| Event streaming platform (ADR-02) | An `event` table written in the same transaction as the change, plus a simple in-process event handler that creates alerts in that same transaction | Keeps the "change and event never disagree" rule (ADR-08) without running an event broker |
| API Gateway (ADR-03) | Single backend entry point with login-check middleware and a role check on each route that needs one | Same "one controlled entry point" idea; no external systems in scope |
| Layered inside each service (ADR-04) | Kept: routes (API) → service logic (rest check lives here) → data access | Guarantees the rest check can't be skipped |
| MVC in apps (ADR-05) | Kept, as a web frontend: views for scheduler and crew | Mobile app is out of scope |
| Relational + NoSQL (ADR-08/09) | Relational only | Passenger data is out of scope |
| Hybrid cloud (ADR-06/07) | Runs locally | Cloud not required by the assignment |
| Identity & access service (ADR-11) | Auth module: login, hashed passwords, session/token, roles | Same responsibilities, in-process |

## 6. Database (from the Assignment 3 schema, plus additions)

**From Assignment 3 (keep these names):**

- `crew_member` (crew_id PK, name, role, base_location)
  - **Prototype addition:** a CHECK that `role` is 'pilot' or 'flight_attendant'.
- `flight_segment` (segment_id PK, flight_number, departure_airport, arrival_airport, departure_time, arrival_time)
- `crew_assignment` (assignment_id PK, crew_id FK, segment_id FK, source ['suggested' | 'override'], rest_check_passed BOOLEAN CHECK true, created_at, UNIQUE(crew_id, segment_id))
  - **Prototype addition:** `is_active` BOOLEAN default true. An override that replaces someone sets the old row to false. Because inactive rows stay, the UNIQUE(crew_id, segment_id) rule applies to **active rows only** (partial unique index); this is a documented change from Assignment 3.
- `assignment_audit` (audit_id PK, assignment_id FK, changed_by, change_reason, changed_at)

**Added for the prototype:**

- `app_user` (user_id PK, username UNIQUE, password_hash, role ['scheduler' | 'crew'], crew_id FK nullable). Links a crew login to their crew record.
- `alert` (alert_id PK, recipient_user_id FK, type, message, acknowledged BOOLEAN, created_at)
- `event` (event_id PK, type, payload, created_at). Written in the same transaction as the change.

**Rules:**
- The `CHECK (rest_check_passed)` constraint means the database itself refuses an assignment that did not pass.
- Assignment + audit + event are saved in one transaction.
- Prevent two overlapping assignments for the same crew member (concurrency rule from Assignment 3). Only active assignments count.
- At most **one pilot** per flight segment (active assignments); no limit on flight attendants.
- Replacing an assignment = mark the old row inactive + insert the new row + audit + event, all in one transaction. The audit is two rows with the same reason: one for the old assignment and one for the new.
- A replacement must have the same role as the crew member being replaced (a pilot for a pilot, a flight attendant for a flight attendant).

## 7. The rest rule (simplified)

- One function, `check_rest(crew_id, new_segment) → pass/fail + reason`, used by **every** path that saves an assignment (and by the suggestion list).
- **Duty period (simplified):** a segment's duty runs from its `departure_time` to its `arrival_time`. Each segment is its own duty period, so two flights on the same day count as two duties with the gap between them as rest. Report and release time are not modeled. (Known simplification: a same-day round trip is rejected. The portfolio must state this.)
- **The check looks both ways:** against the crew member's closest earlier active assignment (rest before the new segment) **and** their closest later active assignment (rest after it). Both gaps must be at least the minimum.
- Rule: minimum rest between any two of a crew member's duties = **10 consecutive hours**. Also reject overlapping duty.
  - Pilots: 14 CFR 117.25(e) requires at least 10 consecutive hours of rest immediately before a flight duty period.
  - Flight attendants: Part 117 covers only flightcrew (pilots). Flight attendants fall under 14 CFR 121.467, which since the 2022 amendment requires at least 10 consecutive hours of rest after a duty period of 14 hours or less.
  - Not modeled: the 8-hour sleep opportunity, the 30-hour weekly rest, cumulative limits, and the longer rest required after duty periods over 14 hours.
- If the crew member has no recorded duty history, the check refuses to approve (Assignment 3 risk mitigation). Crew whose only duties are after the new segment are also refused, because the rest before it cannot be verified. The seed data therefore gives every assignable crew member at least one past duty.
- The portfolio must state that this is a simplified version of 14 CFR Part 117 (pilots) and 14 CFR 121.467 (flight attendants).

## 8. Validation and error handling

- Every input is validated on the server: required fields, IDs that exist, arrival after departure, override reason required (and length-limited).
- Errors return clear messages and the correct status codes (400 invalid input, 401 not logged in, 403 wrong role, 404 not found, 409 rest conflict, overlap, or pilot conflict).
- A failed save leaves the database unchanged.
- The UI shows the reason; it never shows a raw stack trace.

## 9. Security rules

- Passwords hashed (never stored or logged in plain text).
- No secrets hardcoded; use a `.env` file excluded from git.
- Every route except login and `/health` requires authentication. `/docs` and `/openapi.json` are also public (dev only; disable in production).
- Crew members can only read their own data (check ownership, not just role).
- Parameterized queries only (no string-built SQL).

## 10. Tech stack

- AI tool: Claude Code (run locally)
- Dev environment: local machine with Docker Desktop and Node 24; Docker Compose and pinned package versions keep the setup reproducible
- Running the app: Docker Compose (PostgreSQL + backend); the frontend runs with the Vite dev server
- Backend: Python + FastAPI (Pydantic models for input validation)
- Database: PostgreSQL (matches the Assignment 3 schema syntax, CHECK constraints, transactions, row locking)
- Frontend: React + Vite (scheduler view + crew view)
- Testing: pytest + FastAPI TestClient (automated) and a Postman collection (manual API tests, screenshots for Part 6)

## 11. Seed data (synthetic)

All data is fake. Dates: Day 0 = 2027-01-14 (history only), Day 1 = 2027-01-15, Day 2 = 2027-01-16. Times are local MIA time.

**Crew roles:** `crew_member.role` is exactly `pilot` or `flight_attendant`. The one-pilot rule checks for `pilot`.

**Logins:** `scheduler1` (scheduler) plus one crew login per crew member below. All seed accounts share one demo password read from `.env` (`SEED_PASSWORD`), never written in the code.

| crew_id | Name | Role | Base | Login |
|---|---|---|---|---|
| C001 | Ana Torres | pilot | MIA | ana |
| C002 | Ben Carter | pilot | MIA | ben |
| C003 | Maria Lopez | flight_attendant | MIA | maria |
| C004 | David Kim | flight_attendant | MIA | david |

**Flight segments:**

| segment_id | Flight | Route | Day | Departs | Arrives |
|---|---|---|---|---|---|
| S090 | SC090 | MIA→MCO | Day 0 | 10:00 | 11:00 |
| S091 | SC091 | MCO→MIA | Day 0 | 21:00 | 22:00 |
| S101 | SC101 | MIA→ATL | Day 1 | 06:00 | 08:00 |
| S201 | SC201 | MIA→JFK | Day 1 | 14:00 | 17:00 |
| S301 | SC301 | MIA→ORD | Day 2 | 05:00 | 08:30 |
| S401 | SC401 | MIA→DFW | Day 2 | 08:00 | 11:00 |

**Existing active assignments** (all valid, `rest_check_passed` true, `source` = 'suggested'):

- S090: Ana (C001) and Maria (C003)
- S091: Ben (C002) and David (C004)
- S401: Ben (C002)

**Demo and test cases this data creates:**

| Action | Expected result | Why |
|---|---|---|
| Scheduler assigns Ben to S101 | 409 rest conflict | Last arrival Day 0 22:00 → departure 06:00 = 8h rest |
| Scheduler assigns Ana to S101 | Saved | 19h rest |
| Scheduler assigns Maria to S101 | Saved | 19h rest (flight attendant rule) |
| Scheduler assigns Ana to S401 | 409 conflict | S401 already has a pilot (Ben) |
| Crew member tries to create an assignment | 403 Forbidden | Wrong role |

## 12. Instructions for the AI

- Build one layer at a time; don't build features I didn't ask for.
- Before writing code, explain your plan and list any assumptions.
- Tag functions and routes with the requirement ID they implement (e.g. `# FR3-02`).
- Don't change the database schema or architecture above without saying so explicitly.
- After each step, tell me how to run it and how to test it.
