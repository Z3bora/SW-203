"""Tests for Reset Student History (FR-15, UC-15)."""
import csv
import os
import shutil

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from models.history_reset_model import HistoryResetModel

SEED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "data")
IGNORED = shutil.ignore_patterns("audit_logs.csv", "notifications.csv", "email_outbox.csv")


@pytest.fixture
def data_dir(tmp_path) -> str:
    target = tmp_path / "data"
    shutil.copytree(SEED_DIR, target, ignore=IGNORED)
    return str(target)


@pytest.fixture
def app(data_dir: str) -> Flask:
    return create_app({"TESTING": True, "DATA_DIR": data_dir, "DEMO_STUDENT_ID": None})


def signed_in(app: Flask, email: str, password: str) -> FlaskClient:
    client = app.test_client()
    client.post("/login", data={"email": email, "password": password})
    return client


@pytest.fixture
def student(app: Flask) -> FlaskClient:
    return signed_in(app, "student1001@planner.test", "Student-1001")


def read_csv(data_dir: str, file_name: str):
    with open(os.path.join(data_dir, file_name), newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# ----- model -----


def test_reset_deletes_only_this_students_history(data_dir: str) -> None:
    model = HistoryResetModel(data_dir)
    other_before = model.count_history(1002)

    assert model.count_history(1001) == 7
    assert model.reset_history(1001) == 7
    assert model.count_history(1001) == 0
    assert model.count_history(1002) == other_before


def test_reset_with_no_history_deletes_nothing(data_dir: str) -> None:
    assert HistoryResetModel(data_dir).reset_history(1003) == 0


# ----- pages -----


def test_page_shows_count_and_button(student: FlaskClient) -> None:
    page = student.get("/history/reset").data.decode()
    assert "Completed courses in your history: <strong>7</strong>" in page and "Reset History" in page


def test_first_click_asks_for_confirmation(student: FlaskClient, data_dir: str) -> None:
    page = student.post("/history/reset").data.decode()
    assert "Delete all 7 completed courses" in page and "Yes, delete my history" in page
    assert HistoryResetModel(data_dir).count_history(1001) == 7


def test_cancel_deletes_nothing(student: FlaskClient, data_dir: str) -> None:
    page = student.get("/history/reset?cancelled=1").data.decode()
    assert "Reset cancelled. Nothing was deleted." in page
    assert HistoryResetModel(data_dir).count_history(1001) == 7


def test_confirmed_reset_deletes_history_and_clears_gpa(student: FlaskClient, data_dir: str) -> None:
    response = student.post("/history/reset", data={"confirm": "yes"}, follow_redirects=True)

    assert "Your course history was reset. 7 records were deleted." in response.data.decode()
    assert HistoryResetModel(data_dir).count_history(1001) == 0
    assert "No completed courses are recorded" in student.get("/gpa").data.decode()


def test_reset_is_audited_and_notified(student: FlaskClient, data_dir: str) -> None:
    student.post("/history/reset", data={"confirm": "yes"})

    assert read_csv(data_dir, "audit_logs.csv")[-1]["event_type"] == "STUDENT_HISTORY_RESET"
    notifications = read_csv(data_dir, "notifications.csv")
    assert notifications[0]["event_type"] == "HISTORY_RESET" and notifications[0]["user_id"] == "1001"


def test_empty_history_cannot_be_reset(app: Flask) -> None:
    client = signed_in(app, "student1003@planner.test", "Student-1003")
    assert "disabled" in client.get("/history/reset").data.decode()

    response = client.post("/history/reset", data={"confirm": "yes"})
    assert response.status_code == 400 and "no course history" in response.data.decode()


def test_unreadable_history_changes_nothing(student: FlaskClient, data_dir: str) -> None:
    os.remove(os.path.join(data_dir, "completed_courses.csv"))
    response = student.post("/history/reset", data={"confirm": "yes"})
    assert response.status_code == 500 and "Nothing was changed" in response.data.decode()


def test_reset_needs_sign_in(app: Flask) -> None:
    assert app.test_client().get("/history/reset").status_code == 401


def test_reset_is_denied_to_non_students(app: Flask, data_dir: str) -> None:
    admin = signed_in(app, "admin9001@planner.test", "Admin-9001")
    assert admin.post("/history/reset", data={"confirm": "yes"}).status_code == 403
    assert HistoryResetModel(data_dir).count_history(1001) == 7
