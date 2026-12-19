"""Tests for Notification / Alert Management (FR-18, UC-18)."""
import csv
import os
import shutil
from datetime import datetime

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from models.notification_model import NotificationModel

SEED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "data")
IGNORED = shutil.ignore_patterns("audit_logs.csv", "notifications.csv", "email_outbox.csv")
NOW = datetime(2026, 12, 2, 12, 0)
VALUES = {"count": 3}


@pytest.fixture
def data_dir(tmp_path) -> str:
    target = tmp_path / "data"
    shutil.copytree(SEED_DIR, target, ignore=IGNORED)
    return str(target)


@pytest.fixture
def app(data_dir: str) -> Flask:
    return create_app({"TESTING": True, "DATA_DIR": data_dir, "DEMO_STUDENT_ID": None, "FIXED_NOW": NOW})


def signed_in(app: Flask, email: str, password: str) -> FlaskClient:
    client = app.test_client()
    client.post("/login", data={"email": email, "password": password})
    return client


def read_csv(data_dir: str, file_name: str):
    with open(os.path.join(data_dir, file_name), newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def broken_gateway(*args):
    raise ConnectionError("email gateway down")


# ----- sending -----


def test_event_is_sent_in_app_and_by_email(data_dir: str) -> None:
    sent = NotificationModel(data_dir).notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW)

    assert [(item.channel, item.delivery_status) for item in sent] == [("IN_APP", "DELIVERED"), ("EMAIL", "SENT")]
    assert read_csv(data_dir, "email_outbox.csv")[0]["to"] == "student1001@planner.test"


def test_email_turned_off_sends_in_app_only(data_dir: str) -> None:
    sent = NotificationModel(data_dir).notify("HISTORY_RESET", 1002, "event-1", VALUES, NOW)
    assert [item.channel for item in sent] == ["IN_APP"]


def test_same_event_is_not_sent_twice(data_dir: str) -> None:
    model = NotificationModel(data_dir)
    model.notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW)

    assert model.notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW) == []
    assert len(model.get_all()) == 2


def test_invalid_recipient_is_recorded_as_failed(data_dir: str) -> None:
    sent = NotificationModel(data_dir).notify("HISTORY_RESET", 4242, "event-1", VALUES, NOW)

    assert sent[0].delivery_status == "FAILED" and "Invalid recipient" in sent[0].message
    assert read_csv(data_dir, "audit_logs.csv")[-1]["event_type"] == "NOTIFICATION_FAILED"


def test_failed_email_is_retried_then_marked_failed(data_dir: str) -> None:
    sent = NotificationModel(data_dir, broken_gateway).notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW)

    email = sent[1]
    assert email.delivery_status == "FAILED" and email.retry_count == 2
    assert sent[0].delivery_status == "DELIVERED"  # the in-app notice still arrives
    assert read_csv(data_dir, "audit_logs.csv")[-1]["event_type"] == "NOTIFICATION_FAILED"


def test_email_that_works_on_retry_is_sent(data_dir: str) -> None:
    tries = []

    def flaky_gateway(*args):
        tries.append(1)
        if len(tries) == 1:
            raise ConnectionError("first try fails")

    sent = NotificationModel(data_dir, flaky_gateway).notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW)
    assert sent[1].delivery_status == "SENT" and sent[1].retry_count == 1


# ----- pages -----


def test_user_sees_unread_notifications(app: Flask, data_dir: str) -> None:
    NotificationModel(data_dir).notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW)
    page = signed_in(app, "student1001@planner.test", "Student-1001").get("/notifications").data.decode()

    assert "Your course history was reset" in page and "Unread: <strong>1</strong>" in page


def test_mark_as_read(app: Flask, data_dir: str) -> None:
    NotificationModel(data_dir).notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW)
    client = signed_in(app, "student1001@planner.test", "Student-1001")
    client.post("/notifications/1/read")

    assert NotificationModel(data_dir).count_unread(1001) == 0


def test_cannot_read_another_users_notification(app: Flask, data_dir: str) -> None:
    NotificationModel(data_dir).notify("HISTORY_RESET", 1001, "event-1", VALUES, NOW)
    other = signed_in(app, "student1002@planner.test", "Student-1002")
    page = other.post("/notifications/1/read", follow_redirects=True).data.decode()

    assert "Unknown notification." in page
    assert NotificationModel(data_dir).count_unread(1001) == 1


def test_email_preference_is_saved(app: Flask, data_dir: str) -> None:
    client = signed_in(app, "student1001@planner.test", "Student-1001")
    page = client.post("/notifications/preferences", data={}, follow_redirects=True).data.decode()

    assert "Email notifications are now off." in page
    assert NotificationModel(data_dir).is_email_enabled(1001) is False


def test_notifications_need_sign_in(app: Flask) -> None:
    assert app.test_client().get("/notifications").status_code == 401


def test_new_window_notifies_eligible_students_only(app: Flask, data_dir: str) -> None:
    admin = signed_in(app, "admin9001@planner.test", "Admin-9001")
    form = {"term_id": "4", "opens_at": "2026-11-20T09:00", "closes_at": "2026-12-20T23:59",
            "min_earned_credits": "0", "max_earned_credits": "14"}
    admin.post("/admin/terms/windows/add", data=form)

    model = NotificationModel(data_dir)
    assert model.count_unread(1002) == 1   # 8 credits fits 0 to 14
    assert model.count_unread(1003) == 1   # 0 credits fits
    assert model.count_unread(1001) == 0   # 21 credits does not fit
    assert "0 to 14 earned credits" in model.get_inbox(1002)[0].message
