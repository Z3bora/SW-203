"""Unit and Flask Test Client integration tests for Member 3 Bonus (FR-21 to FR-25)."""
import pytest

from models.config_singleton import AppConfigSingleton
from models.sorting_strategy import get_sort_strategy
from models.watchlist_repository import CsvWatchlistRepository


def test_config_singleton_returns_same_instance():
    """FR-23: Singleton returns identical object reference."""
    first = AppConfigSingleton()
    second = AppConfigSingleton()
    assert first is second


def test_credit_load_policy_classification():
    """FR-24: Credit load evaluates UNDERLOAD, NORMAL, and OVERLOAD."""
    cfg = AppConfigSingleton()
    assert cfg.evaluate_credit_load(9)["status"] == "UNDERLOAD"
    assert cfg.evaluate_credit_load(15)["status"] == "NORMAL"
    assert cfg.evaluate_credit_load(21)["status"] == "OVERLOAD"
    with pytest.raises(ValueError):
        cfg.evaluate_credit_load(-3)


def test_sorting_strategies_code_credits_title():
    """FR-21: Strategy pattern sorts courses correctly and rejects invalid keys."""
    sample = [
        {"code": "CSAI 203", "title": "Software Engineering", "credits": "3"},
        {"code": "MATH 101", "title": "Calculus", "credits": "4"},
        {"code": "CSAI 101", "title": "Intro to Computing", "credits": "3"},
    ]
    assert [c["code"] for c in get_sort_strategy("code").sort(sample)] == [
        "CSAI 101", "CSAI 203", "MATH 101"
    ]
    assert get_sort_strategy("credits").sort(sample)[0]["code"] == "MATH 101"
    assert get_sort_strategy("title").sort(sample)[0]["title"] == "Calculus"
    with pytest.raises(ValueError):
        get_sort_strategy("invalid")


def test_watchlist_repository_crud(tmp_path):
    """FR-22: Repository pattern supports add, list, duplicate check, and remove."""
    repo = CsvWatchlistRepository(str(tmp_path))
    assert repo.list_by_student(1001) == []
    repo.add(1001, 10)
    assert repo.list_by_student(1001) == [10]
    with pytest.raises(ValueError):
        repo.add(1001, 10)
    assert repo.remove(1001, 10) is True
    assert repo.remove(1001, 10) is False


def test_flask_integration_health_and_sorted_courses(client):
    """FR-21, FR-24, FR-25: Flask Test Client integration tests."""
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    bad_sort = client.get("/api/courses/sorted?sort=unknown")
    assert bad_sort.status_code == 400

    load = client.get("/api/credit-load?credits=15")
    assert load.status_code == 200
    assert load.get_json()["status"] == "NORMAL"


def test_flask_integration_watchlist_lifecycle(client, tmp_path):
    """FR-22: Full watchlist add/list/delete cycle via Flask Test Client."""
    client.application.config["DATA_DIR"] = str(tmp_path)
    add_resp = client.post("/api/watchlist", json={"section_id": 42})
    assert add_resp.status_code == 201

    list_resp = client.get("/api/watchlist")
    assert list_resp.status_code == 200
    assert 42 in list_resp.get_json()["section_ids"]

    del_resp = client.delete("/api/watchlist/42")
    assert del_resp.status_code == 200