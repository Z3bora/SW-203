"""Route tests for advisor override requests (FR-17, UC-17)."""
import csv
import os
import shutil

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app

SEED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "data")
IGNORED = shutil.ignore_patterns("audit_logs.csv", "notifications.csv", "email_outbox.csv",
                                 "draft_schedules.csv", "draft_schedule_items.csv")
HEADER = ("request_id,student_id,section_id,advisor_id,override_type,justification,"
          "status,submitted_at,decided_at,decision_comment\n")


@pytest.fixture
def data_dir(tmp_path) -> str:
    target = tmp_path / "data"
    shutil.copytree(SEED_DIR, target, ignore=IGNORED)
    (target / "override_requests.csv").write_text(HEADER, encoding="utf-8")
    return str(target)


@pytest.fixture
def app(data_dir: str) -> Flask:
    return create_app({"TESTING": True, "DATA_DIR": data_dir, "DEMO_STUDENT_ID": None})


def signed_in(app: Flask, email: str, password: str) -> FlaskClient:
    client = app.test_client()
    client.post("/login", data={"email": email, "password": password})
    return client


def first_section_id(data_dir: str) -> str:
    with open(os.path.join(data_dir, "sections.csv"), newline="", encoding="utf-8") as handle:
        return next(csv.DictReader(handle))["section_id"]


def rows(data_dir: str):
    with open(os.path.join(data_dir, "override_requests.csv"), newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def student(app):
    return signed_in(app, "student1001@planner.test", "Student-1001")


def advisor(app):
    return signed_in(app, "advisor2001@planner.test", "Advisor-2001")


def test_signed_out_visitor_gets_401(app: Flask) -> None:
    assert app.test_client().get("/overrides/").status_code == 401


def test_signed_out_visitor_cannot_submit(app: Flask) -> None:
    assert app.test_client().post("/overrides/submit", data={}).status_code == 401


def test_student_can_open_the_page(app: Flask) -> None:
    assert student(app).get("/overrides/").status_code == 200


def test_student_submits_a_request(app: Flask, data_dir: str) -> None:
    response = student(app).post("/overrides/submit", data={
        "section_id": first_section_id(data_dir),
        "override_type": "PREREQUISITE WAIVER",
        "justification": "Completed an equivalent course elsewhere.",
    })
    assert response.status_code == 200
    saved = rows(data_dir)
    assert len(saved) == 1 and saved[0]["status"] == "PENDING"


def test_non_numeric_section_is_a_bad_request(app: Flask, data_dir: str) -> None:
    response = student(app).post("/overrides/submit", data={
        "section_id": "abc", "override_type": "PREREQUISITE WAIVER", "justification": "x"})
    assert response.status_code == 400
    assert rows(data_dir) == []


def test_invalid_override_type_is_rejected(app: Flask, data_dir: str) -> None:
    response = student(app).post("/overrides/submit", data={
        "section_id": first_section_id(data_dir), "override_type": "NOT A TYPE", "justification": "x"})
    assert response.status_code == 400
    assert rows(data_dir) == []


def test_advisor_cannot_submit_a_request(app: Flask, data_dir: str) -> None:
    response = advisor(app).post("/overrides/submit", data={
        "section_id": first_section_id(data_dir), "override_type": "PREREQUISITE WAIVER", "justification": "x"})
    assert response.status_code == 403


def test_student_cannot_decide(app: Flask) -> None:
    assert student(app).post("/overrides/1/decide", data={"decision": "APPROVED"}).status_code == 403


def test_advisor_approves_a_request(app: Flask, data_dir: str) -> None:
    student(app).post("/overrides/submit", data={
        "section_id": first_section_id(data_dir),
        "override_type": "PREREQUISITE WAIVER", "justification": "Equivalent course."})
    request_id = rows(data_dir)[0]["request_id"]
    response = advisor(app).post(f"/overrides/{request_id}/decide",
                                 data={"decision": "APPROVED", "decision_comment": "Fine."})
    assert response.status_code == 200
    assert rows(data_dir)[0]["status"] == "APPROVED"


def test_advisor_sees_the_pending_list(app: Flask, data_dir: str) -> None:
    student(app).post("/overrides/submit", data={
        "section_id": first_section_id(data_dir),
        "override_type": "PREREQUISITE WAIVER", "justification": "Equivalent course."})
    assert advisor(app).get("/overrides/").status_code == 200


def test_invalid_decision_is_rejected(app: Flask, data_dir: str) -> None:
    student(app).post("/overrides/submit", data={
        "section_id": first_section_id(data_dir),
        "override_type": "PREREQUISITE WAIVER", "justification": "Equivalent course."})
    request_id = rows(data_dir)[0]["request_id"]
    response = advisor(app).post(f"/overrides/{request_id}/decide", data={"decision": "MAYBE"})
    assert response.status_code == 400
    assert rows(data_dir)[0]["status"] == "PENDING"
