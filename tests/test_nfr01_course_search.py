"""NFR-01 Course Search Performance in the automated suite (SRS section 3.4).

Runs the same 100 searches as tests/nfr01_course_search.py on the same generated dataset,
through Flask's test client, so every push checks that search stays correct and fast.
The full evidence report (real HTTP server) comes from running that script directly.
"""
from collections import Counter
from typing import Tuple

import pytest
from flask.testing import FlaskClient

from app import create_app
from nfr01_course_search import (
    REQUIRED_PASSES,
    ExpectedResults,
    build_dataset,
    build_queries,
    check_page,
    dataset_size,
    run_queries,
)


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory) -> str:
    return build_dataset(str(tmp_path_factory.mktemp("nfr01")))


@pytest.fixture(scope="module")
def client(data_dir: str) -> FlaskClient:
    return create_app({"TESTING": True, "DATA_DIR": data_dir, "DEMO_STUDENT_ID": None}).test_client()


def fetch_with(client: FlaskClient):
    def fetch(url: str) -> Tuple[int, str]:
        response = client.get(url)
        return response.status_code, response.get_data(as_text=True)
    return fetch


def test_dataset_is_realistic_in_size(data_dir: str) -> None:
    sizes = dataset_size(data_dir)

    assert sizes["courses"] == 300
    assert sizes["sections"] >= 800
    assert sizes["meeting_times"] >= 1600


def test_there_are_100_queries_of_every_required_kind(data_dir: str) -> None:
    kinds = Counter(query.category for query in build_queries(data_dir))

    assert sum(kinds.values()) == 100
    for kind in ("exact code", "partial code", "name word", "semester only", "no match",
                 "semester with no offerings"):
        assert kinds[kind] > 0, kind


def test_no_match_queries_really_have_no_match(data_dir: str) -> None:
    oracle = ExpectedResults(data_dir)
    no_match = [q for q in build_queries(data_dir) if q.category == "no match"]

    assert all(oracle.codes(q.term_id, q.keyword) == [] for q in no_match)


def test_checker_rejects_a_page_with_a_missing_course() -> None:
    page = '<section class="course"><h2>CSAI201 - Data Structures</h2></section>'

    assert check_page(200, page, ["CSAI201"])[0] is True
    assert check_page(200, page, ["CSAI201", "CSAI204"])[0] is False
    assert check_page(500, page, ["CSAI201"])[0] is False


def test_100_searches_meet_nfr01(client: FlaskClient, data_dir: str) -> None:
    results = run_queries(fetch_with(client), data_dir)

    wrong = [(r.number, r.query.url, r.detail) for r in results if not r.correct]
    assert wrong == []
    assert sum(r.passed for r in results) >= REQUIRED_PASSES  # the SRS pass rule: 95 of 100
