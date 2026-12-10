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
