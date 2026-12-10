"""Tests for the rest check and crew assignments (FR3-01, FR3-02, NFRRel-02)."""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app.crew_scheduling import repository, service
from app.database import engine
from tests.helpers import assign, assignment_id, make_client, replace, saved_rows

# Demo cases from section 11


@pytest.mark.parametrize("crew", ["ANA", "MARIA"])
def test_valid_assignment_is_saved_with_audit_and_event(scheduler, crew):
    assignments_before, _, _ = saved_rows()

    response = assign(scheduler, crew, "S101", reason="  Covering a sick call  ")

    assert response.status_code == 201
    assert response.json()["source"] == "override"
    crew_id, segment_id = f"TEST-{crew}", "TEST-S101"
    assignments, audits, events = saved_rows()
    assert assignments == assignments_before + [(crew_id, segment_id, "override", True, True)]
    assert audits == [(crew_id, segment_id, "test-scheduler", "Covering a sick call")]
    assert events == [("assignment_changed", crew_id, segment_id)]


@pytest.mark.parametrize(
    ("crew", "segment", "reason"),
    [
        ("BEN", "S101", "Only 8h rest since previous duty (S091); minimum is 10h"),
        ("ANA", "S401", "S401 already has a pilot (Ben)"),
        # Cases beyond the demo table
        ("BEN", "ALMOST-TEN", "Only 9h 59m rest since previous duty (S091); minimum is 10h"),
        ("LATER", "S201", "No recorded duty before this flight, so rest cannot be verified"),
        ("NEW", "S101", "No recorded duty before this flight, so rest cannot be verified"),
        ("BEN", "S301", "Overlaps with existing duty (S401)"),
        ("BEN", "S401", "Already assigned to S401"),
    ],
)
def test_failed_check_returns_409_and_saves_nothing(scheduler, crew, segment, reason):
    before = saved_rows()

    response = assign(scheduler, crew, segment)

    assert response.status_code == 409
    assert response.json()["detail"] == reason
    assert saved_rows() == before


def test_crew_member_gets_403(ana):
    before = saved_rows()
    assert assign(ana, "ANA", "S101").status_code == 403
    assert saved_rows() == before


# Other rules


def test_exactly_ten_hours_rest_passes(scheduler):
    assert assign(scheduler, "BEN", "TEN-HOURS").status_code == 201


def test_rest_after_the_new_segment_is_checked(scheduler):
    assert assign(scheduler, "MARIA", "S201").status_code == 201

    response = assign(scheduler, "MARIA", "S101")

    assert response.status_code == 409
    assert response.json()["detail"] == "Only 6h rest before next duty (S201); minimum is 10h"


def test_inactive_assignments_do_not_count(scheduler):
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE crew_assignment SET is_active = false"
                " WHERE crew_id = 'TEST-BEN' AND segment_id = 'TEST-S401'"
            )
        )
    assert assign(scheduler, "ANA", "S401").status_code == 201


def test_reason_is_required(scheduler):
    before = saved_rows()
    missing = scheduler.post(
        "/assignments", json={"crew_id": "TEST-ANA", "segment_id": "TEST-S101"}
    )
    assert missing.status_code == 400
    assert assign(scheduler, "ANA", "S101", reason="   ").status_code == 400
    assert assign(scheduler, "ANA", "S101", reason="x" * 256).status_code == 400
    assert saved_rows() == before


def test_unknown_crew_or_segment_returns_404(scheduler):
    assert assign(scheduler, "NOBODY", "S101").status_code == 404
    assert assign(scheduler, "ANA", "NOWHERE").status_code == 404


def test_save_that_breaks_halfway_saves_nothing(tokens, monkeypatch):
    def broken_publish(*args):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(service, "publish_event", broken_publish)
    client = make_client(tokens["test-scheduler"], raise_server_exceptions=False)
    before = saved_rows()

    assert assign(client, "ANA", "S101").status_code == 500
    assert saved_rows() == before


@pytest.mark.parametrize(
    "requests",
    [
        [("ANA", "S201"), ("BEN", "S201")],  # two pilots, one segment
        [("MARIA", "S101"), ("MARIA", "S201")],  # one person, only 6h between segments
    ],
)
def test_simultaneous_requests_cannot_both_pass(tokens, monkeypatch, requests):
    # Pause between the checks and the save, so both requests would pass without the locks.
    original = repository.insert_assignment

    def slow_insert(*args, **kwargs):
        time.sleep(0.3)
        return original(*args, **kwargs)

    monkeypatch.setattr(repository, "insert_assignment", slow_insert)

    with ThreadPoolExecutor() as pool:
        responses = pool.map(
            lambda request: assign(make_client(tokens["test-scheduler"]), *request), requests
        )
        assert sorted(response.status_code for response in responses) == [201, 409]


# Suggestion list


def suggested_crew(client, segment):
    response = client.get(f"/segments/TEST-{segment}/suggestions")
    assert response.status_code == 200
    # The list also includes any real crew in the database, which these tests ignore.
    return {
        crew["name"]: crew["role"]
        for crew in response.json()
        if crew["crew_id"].startswith("TEST-")
    }


def test_suggestions_list_only_crew_who_pass(scheduler):
    assert suggested_crew(scheduler, "S101") == {"Ana": "pilot", "Maria": "flight_attendant"}


def test_suggestions_leave_out_pilots_when_the_flight_has_one(scheduler):
    assert suggested_crew(scheduler, "S401") == {"Maria": "flight_attendant"}


def test_suggestions_for_unknown_segment_return_404(scheduler):
    assert scheduler.get("/segments/TEST-NOWHERE/suggestions").status_code == 404


def test_assigning_from_the_list_saves_suggested_without_a_reason(scheduler):
    body = {"crew_id": "TEST-ANA", "segment_id": "TEST-S101"}
    response = scheduler.post("/assignments/suggested", json=body)

    assert response.status_code == 201
    assert response.json()["source"] == "suggested"
    assignments, audits, events = saved_rows()
    assert assignments[-1] == ("TEST-ANA", "TEST-S101", "suggested", True, True)
    assert audits == [("TEST-ANA", "TEST-S101", "test-scheduler", None)]
    assert events == [("assignment_changed", "TEST-ANA", "TEST-S101")]


def test_suggested_route_still_runs_the_full_check(scheduler):
    before = saved_rows()
    for crew, segment in [("BEN", "S101"), ("ANA", "S401")]:  # too little rest; second pilot
        body = {"crew_id": f"TEST-{crew}", "segment_id": f"TEST-{segment}"}
        assert scheduler.post("/assignments/suggested", json=body).status_code == 409
    assert saved_rows() == before


# Replacement


def test_replacement_deactivates_the_old_row_and_saves_the_new_one(scheduler):
    old_id = assignment_id("BEN", "S401")

    response = replace(scheduler, old_id, "ANA", reason="Ben is sick")

    assert response.status_code == 201
    assert response.json()["source"] == "override"
    assignments, audits, _ = saved_rows()
    assert ("TEST-BEN", "TEST-S401", "suggested", True, False) in assignments
    assert assignments[-1] == ("TEST-ANA", "TEST-S401", "override", True, True)
    assert audits == [
        ("TEST-BEN", "TEST-S401", "test-scheduler", "Ben is sick"),
        ("TEST-ANA", "TEST-S401", "test-scheduler", "Ben is sick"),
    ]
    with engine.connect() as connection:
        payloads = connection.execute(
            text("SELECT payload FROM event WHERE payload->>'crew_id' LIKE 'TEST-%'")
        ).scalars()
        assert list(payloads) == [
            {
                "assignment_id": response.json()["assignment_id"],
                "crew_id": "TEST-ANA",
                "segment_id": "TEST-S401",
                "flight_number": "S401",
                "departure_time": "2027-01-16T08:00:00",
                "replaced_assignment_id": old_id,
                "replaced_crew_id": "TEST-BEN",
            }
        ]


@pytest.mark.parametrize(
    ("old_crew", "segment", "new_crew", "reason"),
    [
        (
            "MARIA",
            "S090",
            "NEW",
            "No recorded duty before this flight, so rest cannot be verified",
        ),
        ("BEN", "S401", "MARIA", "Maria does not have the same role as Ben"),
        ("BEN", "S401", "BEN", "Ben is already the person on this assignment"),
    ],
)
def test_failed_replacement_changes_nothing(scheduler, old_crew, segment, new_crew, reason):
    before = saved_rows()

    response = replace(scheduler, assignment_id(old_crew, segment), new_crew)

    assert response.status_code == 409
    assert response.json()["detail"] == reason
    assert saved_rows() == before


def test_replaced_crew_member_can_return_to_the_flight(scheduler):
    old_id = assignment_id("BEN", "S401")
    new_id = replace(scheduler, old_id, "ANA").json()["assignment_id"]

    assert replace(scheduler, old_id, "ANA").status_code == 409  # no longer active
    assert replace(scheduler, new_id, "BEN").status_code == 201


def test_replacement_input_is_validated(scheduler):
    old_id = assignment_id("BEN", "S401")
    assert replace(scheduler, old_id, "ANA", reason=" ").status_code == 400
    assert replace(scheduler, old_id, "NOBODY").status_code == 404
    assert replace(scheduler, 999999999, "ANA").status_code == 404


def test_same_assignment_cannot_be_replaced_twice_at_once(tokens):
    old_id = assignment_id("BEN", "S401")
    with ThreadPoolExecutor() as pool:
        responses = pool.map(
            lambda _: replace(make_client(tokens["test-scheduler"]), old_id, "ANA"), range(2)
        )
        assert sorted(response.status_code for response in responses) == [201, 409]


def test_crew_members_get_403_on_every_scheduler_route(ana):
    before = saved_rows()
    body = {"crew_id": "TEST-ANA", "segment_id": "TEST-S101"}

    assert ana.get("/segments/TEST-S101/suggestions").status_code == 403
    assert ana.post("/assignments/suggested", json=body).status_code == 403
    assert replace(ana, assignment_id("BEN", "S401"), "ANA").status_code == 403
    assert saved_rows() == before
