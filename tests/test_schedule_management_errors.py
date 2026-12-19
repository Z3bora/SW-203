"""Review additions for Member 3: error paths of every schedule route.

FR-09 / FR-10 (page), FR-11 (save), FR-12 (load), FR-13 (clear). Each route must
(a) answer 500 with an error and no results when the terms cannot be read, and
(b) answer 400 for a term that does not exist (GR-1: never show a false success).
"""
import os
import shutil

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app

SEED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "data")


@pytest.fixture
def data_dir(tmp_path) -> str:
    target = tmp_path / "data"
    shutil.copytree(SEED_DIR, target, ignore=shutil.ignore_patterns("audit_logs.csv"))
    return str(target)


@pytest.fixture
def student(data_dir: str) -> FlaskClient:
    app: Flask = create_app({"TESTING": True, "DATA_DIR": data_dir, "DEMO_STUDENT_ID": None})
    client = app.test_client()
    client.post("/login", data={"email": "student1001@planner.test", "password": "Student-1001"})
    return client


ROUTES = [
    ("get", "/schedule/manage"),
    ("post", "/schedule/workspace"),
    ("post", "/schedule/save"),
    ("post", "/schedule/load"),
    ("post", "/schedule/clear"),
]


def call(client: FlaskClient, method: str, url: str, data=None):
    if method == "get":
        return client.get(url)
    return client.post(url, data=data or {})


@pytest.mark.parametrize("method,url", ROUTES)
def test_unreadable_terms_give_an_error_and_no_results(student: FlaskClient, data_dir: str, method: str, url: str) -> None:
    os.remove(os.path.join(data_dir, "terms.csv"))
    response = call(student, method, url, {"term_id": "3"})
    page = response.data.decode()
    assert response.status_code == 500
    assert "could not be loaded" in page
    assert "No issues detected" not in page and "Saved your schedule" not in page


@pytest.mark.parametrize("method,url", ROUTES[1:])
def test_unknown_term_is_a_bad_request(student: FlaskClient, method: str, url: str) -> None:
    response = call(student, method, url, {"term_id": "99"})
    assert response.status_code == 400
    assert "Select a valid term" in response.data.decode()
