"""Route tests for the degree audit page and its PDF export (FR-16, UC-16).

The sample accounts and passwords come from src/data/README.md (test data only).
"""
import os
import shutil
from datetime import datetime, timedelta

import pytest
from flask import Flask
from flask.testing import FlaskClient

import controllers.degree_audit_controller as controller
from app import create_app

SEED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "data")
RECORD_TIME = datetime(2026, 12, 15, 9, 0)


@pytest.fixture
def data_dir(tmp_path) -> str:
    target = tmp_path / "data"
    shutil.copytree(SEED_DIR, target, ignore=shutil.ignore_patterns(
        "audit_logs.csv", "draft_schedules.csv", "draft_schedule_items.csv"))
    stamp = RECORD_TIME.timestamp()
    os.utime(str(target / "completed_courses.csv"), (stamp, stamp))
    return str(target)


@pytest.fixture
def app(data_dir: str, monkeypatch) -> Flask:
    monkeypatch.setattr(controller, "get_server_time", lambda: RECORD_TIME + timedelta(hours=1))
    return create_app({"TESTING": True, "DATA_DIR": data_dir, "DEMO_STUDENT_ID": None})


def signed_in(app: Flask, email: str, password: str) -> FlaskClient:
    client = app.test_client()
    client.post("/login", data={"email": email, "password": password})
    return client


@pytest.fixture
def student(app: Flask) -> FlaskClient:
    return signed_in(app, "student1001@planner.test", "Student-1001")


@pytest.fixture
def student_without_program(app: Flask) -> FlaskClient:
    return signed_in(app, "student1003@planner.test", "Student-1003")


def text(response) -> str:
    return response.data.decode()


# ----- access (FR-19): own audit only, students only -----


@pytest.mark.parametrize("url", ["/degree-progress", "/degree-progress/pdf"])
def test_signed_out_visitor_gets_401(app: Flask, url: str) -> None:
    assert app.test_client().get(url).status_code == 401


@pytest.mark.parametrize("url", ["/degree-progress", "/degree-progress/pdf"])
def test_advisor_without_the_permission_gets_403(app: Flask, url: str) -> None:
    advisor = signed_in(app, "advisor2001@planner.test", "Advisor-2001")

    assert advisor.get(url).status_code == 403


def test_page_ignores_a_student_id_in_the_address(student: FlaskClient) -> None:
    page = text(student.get("/degree-progress?student_id=1002"))

    assert "63.6%" in page  # still 1001's own audit (1002 would be 24.2%)


# ----- normal flow -----


def test_page_shows_progress_groups_and_available_courses(student: FlaskClient) -> None:
    response = student.get("/degree-progress")
    page = text(response)

    assert response.status_code == 200
    assert "BSc Computer Science and Artificial Intelligence" in page
    assert "63.6%" in page
    assert "21 of 33" in page
    for heading in ("Core", "General Education", "Elective"):
        assert heading in page
    assert "CSAI201 - Data Structures" in page
    assert "Export audit as PDF" in page


def test_navigation_shows_the_link_for_students(student: FlaskClient) -> None:
    assert 'href="/degree-progress"' in text(student.get("/"))


def test_recent_record_has_no_stale_notice(student: FlaskClient) -> None:
    page = text(student.get("/degree-progress"))

    assert "2026-12-15 09:00" in page
    assert "more than 24 hours old" not in page


def test_stale_record_shows_its_date_and_the_audit(student: FlaskClient, monkeypatch) -> None:
    monkeypatch.setattr(controller, "get_server_time", lambda: RECORD_TIME + timedelta(days=3))

    page = text(student.get("/degree-progress"))

    assert "more than 24 hours old" in page
    assert "2026-12-15 09:00" in page
    assert "63.6%" in page


# ----- no program (UC-16 2a) -----


def test_no_program_shows_advisor_contact(student_without_program: FlaskClient) -> None:
    response = student_without_program.get("/degree-progress")
    page = text(response)

    assert response.status_code == 200
    assert "No degree program is recorded" in page
    assert "Mona Youssef" in page
    assert "advisor2001@planner.test" in page
    assert "Export audit as PDF" not in page


def test_no_program_pdf_is_refused(student_without_program: FlaskClient) -> None:
    response = student_without_program.get("/degree-progress/pdf")

    assert response.status_code == 400
    assert response.mimetype == "text/html"


# ----- PDF export (UC-16 step 5) -----


def test_pdf_download(student: FlaskClient) -> None:
    response = student.get("/degree-progress/pdf")

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert "attachment; filename=degree-audit.pdf" == response.headers["Content-Disposition"]
    assert response.headers["Cache-Control"] == "no-store"
    assert response.data.startswith(b"%PDF-1.4")
    for expected in (b"Degree Audit", b"Sara Ahmed", b"63.6%", b"CSAI201", b"Available now"):
        assert expected in response.data


# ----- data failure (GR-1) -----


@pytest.mark.parametrize("url", ["/degree-progress", "/degree-progress/pdf"])
def test_data_failure_shows_retry_and_no_audit(student: FlaskClient, data_dir: str, url: str) -> None:
    os.remove(os.path.join(data_dir, "requirement_groups.csv"))

    response = student.get(url)
    page = text(response)

    assert response.status_code == 500
    assert "Retry" in page
    assert "%" not in page.split("<main", 1)[1]  # no progress numbers are shown


# ----- read-only (GR-3) -----


def test_viewing_and_exporting_change_no_data_file(student: FlaskClient, data_dir: str) -> None:
    def snapshot() -> dict:
        return {
            name: open(os.path.join(data_dir, name), "rb").read()
            for name in sorted(os.listdir(data_dir)) if name != "audit_logs.csv"
        }

    before = snapshot()
    student.get("/degree-progress")
    student.get("/degree-progress/pdf")

    assert snapshot() == before
