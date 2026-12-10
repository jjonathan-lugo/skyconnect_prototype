"""Tests for the schedule, scheduler views, and audit log (FR3-03, NFRSec-06)."""

import pytest

from tests.helpers import assign, assignment_id, replace

# The scheduler views also show any real data in the database, so these tests look
# only at the rows they created.


def own_rows(response, key="crew_id"):
    assert response.status_code == 200
    return [row for row in response.json() if row[key].startswith("TEST-")]


def test_crew_member_sees_own_active_assignments_with_flight_details(scheduler, ana):
    assign(scheduler, "ANA", "S101")

    schedule = ana.get("/crew/TEST-ANA/assignments")

    assert [row["segment_id"] for row in own_rows(schedule)] == ["TEST-S090", "TEST-S101"]
    flight = schedule.json()[1]
    assert flight["flight_number"] == "S101"
    assert (flight["departure_airport"], flight["arrival_airport"]) == ("MIA", "ATL")
    assert flight["departure_time"] == "2027-01-15T06:00:00"
    assert flight["arrival_time"] == "2027-01-15T08:00:00"


def test_replaced_assignment_leaves_the_schedule(scheduler, ben):
    replace(scheduler, assignment_id("BEN", "S401"), "ANA")
    schedule = own_rows(ben.get("/crew/TEST-BEN/assignments"))
    assert [row["segment_id"] for row in schedule] == ["TEST-S091"]


def test_only_the_crew_member_or_a_scheduler_can_see_a_schedule(scheduler, ben):
    assert ben.get("/crew/TEST-ANA/assignments").status_code == 403
    assert scheduler.get("/crew/TEST-ANA/assignments").status_code == 200
    assert scheduler.get("/crew/TEST-NOBODY/assignments").status_code == 404


def test_scheduler_sees_all_crew_segments_and_active_assignments(scheduler):
    old_id = assignment_id("BEN", "S401")
    replace(scheduler, old_id, "ANA")

    crew = own_rows(scheduler.get("/crew"))
    assert {row["name"]: row["role"] for row in crew}["Ana"] == "pilot"
    assert len(crew) == 5

    segments = own_rows(scheduler.get("/segments"), "segment_id")
    assert "TEST-S101" in {row["segment_id"] for row in segments}  # has no crew

    assignments = own_rows(scheduler.get("/assignments"))
    assert old_id not in {row["assignment_id"] for row in assignments}
    assert ("Ana", "S401") in {(row["crew_name"], row["flight_number"]) for row in assignments}


def test_audit_log_shows_who_changed_what_and_why_newest_first(scheduler):
    replace(scheduler, assignment_id("BEN", "S401"), "ANA", reason="Ben is sick")

    new, old = own_rows(scheduler.get("/audit-log"))

    assert (new["crew_name"], new["is_active"]) == ("Ana", True)
    assert (old["crew_name"], old["is_active"]) == ("Ben", False)
    for entry in (new, old):
        assert entry["changed_by"] == "test-scheduler"
        assert entry["change_reason"] == "Ben is sick"
        assert entry["flight_number"] == "S401"


@pytest.mark.parametrize("path", ["/crew", "/segments", "/assignments", "/audit-log"])
def test_crew_members_get_403_on_scheduler_views(ana, path):
    assert ana.get(path).status_code == 403
