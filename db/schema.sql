-- SkyConnect prototype schema.
-- Postgres runs this file once, when the database is first created.
-- After changing it, reset the database: docker compose down -v

-- ============================================================
-- PART 1: FROM ASSIGNMENT 3 (same as docs/assignment3_schema.sql)
-- ============================================================

-- Crew assignment schema from Assignment 3, Part 3 (page 17).
-- Copied from the screenshot with two syntax fixes so it runs:
--   1. Added the missing comma after "REFERENCES flight_segment(segment_id)".
--   2. Added the closing ");" of assignment_audit, which the screenshot cuts off.

CREATE TABLE crew_member (
    crew_id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    role VARCHAR(50) NOT NULL,
    base_location VARCHAR(100) NOT NULL
);

CREATE TABLE flight_segment (
    segment_id VARCHAR(100) PRIMARY KEY,
    flight_number VARCHAR(20) NOT NULL,
    departure_airport VARCHAR(100) NOT NULL,
    arrival_airport VARCHAR(100) NOT NULL,
    departure_time TIMESTAMP NOT NULL,
    arrival_time TIMESTAMP NOT NULL
);

CREATE TABLE crew_assignment (
    assignment_id SERIAL PRIMARY KEY,
    crew_id VARCHAR(100) NOT NULL REFERENCES crew_member(crew_id),
    segment_id VARCHAR(100) NOT NULL REFERENCES flight_segment(segment_id),
    source VARCHAR(100) NOT NULL,
    rest_check_passed BOOLEAN NOT NULL CHECK (rest_check_passed),
    created_at TIMESTAMP NOT NULL,
    UNIQUE (crew_id, segment_id)
);

CREATE TABLE assignment_audit (
    audit_id SERIAL PRIMARY KEY,
    assignment_id INT NOT NULL REFERENCES crew_assignment(assignment_id),
    changed_by VARCHAR(100) NOT NULL,
    change_reason VARCHAR(255),
    changed_at TIMESTAMP NOT NULL
);

-- ============================================================
-- PART 2: PROTOTYPE ADDITIONS (NOT from Assignment 3)
-- ============================================================

-- Prototype addition, not from Assignment 3: only these two crew roles exist.
-- The one-pilot rule depends on the exact value 'pilot'.
ALTER TABLE crew_member
    ADD CONSTRAINT crew_member_role_check
    CHECK (role IN ('pilot', 'flight_attendant'));

-- Prototype addition, not from Assignment 3: an override that replaces
-- someone sets the old row to false instead of deleting it.
ALTER TABLE crew_assignment
    ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT true;

-- Prototype change, not from Assignment 3: UNIQUE(crew_id, segment_id) now
-- applies to active rows only, because replaced rows stay in the table.
ALTER TABLE crew_assignment
    DROP CONSTRAINT crew_assignment_crew_id_segment_id_key;
CREATE UNIQUE INDEX crew_assignment_active_unique
    ON crew_assignment (crew_id, segment_id)
    WHERE is_active;

-- Prototype addition, not from Assignment 3: logins.
-- crew_id links a crew login to its crew record; it is null for schedulers.
CREATE TABLE app_user (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('scheduler', 'crew')),
    crew_id VARCHAR(100) REFERENCES crew_member(crew_id)
);

-- Prototype addition, not from Assignment 3: alerts shown to a user.
CREATE TABLE alert (
    alert_id SERIAL PRIMARY KEY,
    recipient_user_id INT NOT NULL REFERENCES app_user(user_id),
    type VARCHAR(50) NOT NULL,
    message VARCHAR(255) NOT NULL,
    acknowledged BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMP NOT NULL
);

-- Prototype addition, not from Assignment 3: stands in for the event stream.
-- Written in the same transaction as the change it describes.
CREATE TABLE event (
    event_id SERIAL PRIMARY KEY,
    type VARCHAR(50) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMP NOT NULL
);
