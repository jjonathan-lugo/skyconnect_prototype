"""Tests for assignment alerts (FR1-02)."""

from app.alerts import repository
from tests.helpers import assign, assignment_id, make_client, replace, saved_rows

S101_MESSAGE = "You have been assigned to S101, departing 2027-01-15 06:00 (Miami time)"


def test_assigned_crew_member_gets_one_alert_and_can_acknowledge_it(scheduler, ana):
    assert ana.get("/alerts").json() == []
    assign(scheduler, "ANA", "S101")

    (alert,) = ana.get("/alerts").json()
    assert alert["message"] == S101_MESSAGE
    assert alert["acknowledged"] is False

    for _ in range(2):  # acknowledging again changes nothing
        response = ana.post(f"/alerts/{alert['alert_id']}/acknowledge")
        assert response.status_code == 200
        assert response.json() == alert | {"acknowledged": True}
    assert ana.get("/alerts").json() == [alert | {"acknowledged": True}]


def test_suggested_assignment_creates_an_alert(scheduler, ana):
    body = {"crew_id": "TEST-ANA", "segment_id": "TEST-S101"}
    assert scheduler.post("/assignments/suggested", json=body).status_code == 201
    assert [alert["message"] for alert in ana.get("/alerts").json()] == [S101_MESSAGE]


def test_replacement_alerts_only_the_new_crew_member(scheduler, ana, ben):
    assert replace(scheduler, assignment_id("BEN", "S401"), "ANA").status_code == 201
    assert len(ana.get("/alerts").json()) == 1
    assert ben.get("/alerts").json() == []


def test_failed_assignment_creates_no_alert(scheduler, ben):
    assert assign(scheduler, "BEN", "S101").status_code == 409
    assert ben.get("/alerts").json() == []


def test_nobody_else_can_see_or_acknowledge_an_alert(scheduler, ana, ben):
    assign(scheduler, "ANA", "S101")
    (alert,) = ana.get("/alerts").json()

    for other in (ben, scheduler):
        assert other.get("/alerts").json() == []
        assert other.post(f"/alerts/{alert['alert_id']}/acknowledge").status_code == 404
    assert ana.get("/alerts").json() == [alert]  # still not acknowledged


def test_assignment_is_not_saved_if_its_alert_fails(tokens, monkeypatch):
    def broken_insert(*args):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(repository, "insert_alert_for_crew", broken_insert)
    client = make_client(tokens["test-scheduler"], raise_server_exceptions=False)
    before = saved_rows()

    assert assign(client, "ANA", "S101").status_code == 500
    assert saved_rows() == before


def test_crew_member_without_a_login_can_still_be_assigned(scheduler):
    assert assign(scheduler, "MARIA", "S101").status_code == 201
