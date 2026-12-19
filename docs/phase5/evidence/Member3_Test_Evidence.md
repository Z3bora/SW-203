# Test Evidence: Member 3 (Schedule Management & Validation)

**Features:** FR-09 Review Conflict Results, FR-10 Review Validation Summary, FR-11 Save Proposed Schedule, FR-12 Load Saved Schedule, FR-13 Clear Schedule Plan
**Run on:** 2026-12-18, Windows, Python 3.14.6, pytest 8.3.4

## Result: PASS

| Run | Tests | Result |
|---|---:|---|
| Member 3 files (4 files) | 84 | all passed |
| Whole project | 300 | all passed |
## Tests per requirement

| FR | Test file(s) | Tests |
|---|---|---|
| FR-09 | `test_conflict_detector.py` | 17 |
| FR-10 | `test_schedule_validation.py` | 15 |
| FR-11, FR-12, FR-13 (and the page, FR-09/FR-10 display, access control) | `test_schedule_management.py` | 43 |
| Error paths of all five routes (added in this review) | `test_schedule_management_errors.py` | 9 |
| **Total** | | **84** |

Requirement-to-test mapping, sentence by sentence, is in [Member3_Traceability.md](../Member3_Traceability.md).

## Coverage of the Member 3 code

Measured locally using `pytest-cov 7.1.0` with the full test suite.

| File | Coverage |
|---|---:|
| `controllers/schedule_management_controller.py` | 98% |
| `controllers/workspace.py` | 100% |
| `models/conflict_detector.py` | 100% |
| `models/schedule_repository.py` | 97% |
| `models/schedule_service.py` | 97% |
| `models/schedule_validation_service.py` | 98% |

## Review of the tests

| # | Finding | Action |
|---|---|---|
| 1 | The error paths "terms cannot be read" (500) and "term does not exist" (400) were untested on most routes (controller at 90%). | Added `test_schedule_management_errors.py` (9 tests, all five routes). |
| 2 | GitHub Actions was not set up, so tests only ran on a developer's machine. | Added `.github/workflows/tests.yml`; it uploads JUnit XML and coverage as evidence. |
| 3 | Access control (401 not signed in, 403 other roles) is covered by `test_pages_need_sign_in` and the role tests in `test_schedule_management.py`. | No change. |
| 4 | Remaining uncovered lines are defensive branches (2 in the controller, 1-2 in each service/repository file). | Accepted. |

## How to reproduce

```
pip install -r requirements.txt
python -m pytest -v tests/test_conflict_detector.py tests/test_schedule_validation.py tests/test_schedule_management.py tests/test_schedule_management_errors.py
python -m pytest
```
