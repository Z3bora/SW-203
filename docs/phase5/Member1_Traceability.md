# Phase 5 Traceability and Module Documentation: Member 1

**Member:** Beshoy Nader (202401658)
**Module:** Course Catalog, Prerequisites, GPA and Degree Audit
**Branch:** `member1-fr16-degree-audit`

This document traces each Member 1 requirement to the Phase 2 SRS, the Phase 3 design, the code
and the tests. All six requirements are implemented, tested and documented.

## 1. Status summary

| Req. | Requirement | SRS page | Use case | Status | Route | Automated tests |
|---|---|---|---|---|---|---|
| FR-01 | View Course Offerings | 6-7 | UC-01 | **Completed** | `GET /courses` | 32 (`test_course_model.py` 18, `test_course_controller.py` 14) |
| FR-06 | View Course/Section Details | 10-11 | UC-06 | **Completed** | `GET /sections/<id>` | 21 (`test_section_details.py`) |
| FR-02 | Verify Course Prerequisites | 7 | UC-02 | **Completed** | `GET /prerequisites` | 40 (`test_prerequisite_service.py` 26, `test_prerequisite_controller.py` 14) |
| FR-05 | Calculate GPA | 9-10 | UC-05 | **Completed** | `GET /gpa` | 23 (`test_gpa.py`) |
| FR-16 | Degree Progress Tracking & Degree Audit (new in Phase 5) | 14-15 | UC-16 | **Completed** | `GET /degree-progress`, `GET /degree-progress/pdf` | 60 (`test_degree_audit.py` 45, `test_degree_audit_controller.py` 15) |
| NFR-01 | Course Search Performance | 29 | - | **PASS** (100 of 100) | `GET /courses` | 5 (`test_nfr01_course_search.py`) + evidence |

Other Member 1 tests:
- Usability and accessibility: 185 tests in `test_usability_member1.py`.
- Seed data checks: 28 tests in `test_seed_data.py`.
- Home page: 2 tests in `test_app.py`.

Member 1 has **396 tests** in all, and all of them pass. The whole project has 550 passing
tests (`python -m pytest --ignore=tests/test_schedule_builder.py`). That file needs Python 3.10,
so it was left out of the local Python 3.8 run.

## 2. Design of the module (MVC)

| Layer | Files |
|---|---|
| Model | `course_model.py` (`CourseModel`: terms, catalog, offerings, keyword filter, section details), `prerequisite_service.py` (`PrerequisiteService`, `best_grades`), `history_model.py` (`HistoryModel`), `grade_scale.py` (4.0 scale), `gpa_model.py` (`GpaModel`), `program_model.py` (`ProgramModel`), `degree_audit_model.py` (`DegreeAuditModel`), `degree_audit_pdf.py` (`make_audit_pdf`), `csv_store.py` (shared CSV reading) |
| View | `courses/offerings.html`, `courses/section_details.html`, `courses/_macros.html`, `prerequisites/check.html`, `gpa/estimate.html`, `degree/progress.html`, `home.html` |
| Controller | `course_controller.py` (`offerings`, `section_details`), `prerequisite_controller.py` (`check_page`), `gpa_controller.py` (`estimate`), `degree_audit_controller.py` (`show_progress`, `download_pdf`), `home_controller.py` (`index`), `current_student.py` (`current_student_id`) |
| Data | `terms.csv`, `courses.csv`, `sections.csv`, `meeting_times.csv`, `prerequisites.csv`, `completed_courses.csv`; FR-16 adds `programs.csv`, `requirement_groups.csv`, `program_courses.csv`, `student_programs.csv` |

**Code reused from other members (no copies):**
- FR-16 reads saved schedules through `ScheduleRepository` (Member 3).
- FR-16 writes its PDF with `write_pdf` from `schedule_export_model.py` (Member 4).
- FR-16 is protected with `permission_required` and `get_signed_in_user` (Member 4, FR-19).
- FR-16 reuses FR-02 through `PrerequisiteService.check` and `best_grades`.

**Read-only (GR-3):** No Member 1 page changes a data file. Each page has a test that compares
the SHA-256 hash of every data file before and after the request, for example
`test_audit_never_changes_a_data_file`.

**Permissions:** FR-16 adds the permission `degree_audit/view` (id 16) for the STUDENT role only,
with scope OWN. A visitor who is not signed in gets 401, and any other role gets 403 plus an
audit entry. The student id comes from the session, never from the address.

## 3. Function documentation

Every public class and function in the Member 1 modules has a docstring: 84 of 84. The main
entry points are:

| Function | What it does | Returns / raises |
|---|---|---|
| `CourseModel.list_terms()` | All semesters by start date | `List[Term]`; `DataSourceError` if `terms.csv` is damaged |
| `CourseModel.get_offerings(term_id)` | Courses with at least one non-cancelled section in the term, sorted by code | `List[CourseOffering]` |
| `CourseModel.filter_offerings(offerings, keyword)` | Keeps courses whose code or name contains the keyword (case and extra spaces ignored) | `List[CourseOffering]` |
| `CourseModel.get_section_details(section_id)` | One section with its course, semester, meetings and prerequisites | `SectionDetails`, or `None` if unknown |
| `CourseModel.find_course(code)` | A catalog course by code, any letter case | `CourseSummary` or `None` |
| `PrerequisiteService.check(student_id, course_code)` | Classifies a course for a student: Satisfied, Not satisfied or Cannot be determined | `PrerequisiteResult`, or `None` if the course is not in the catalog |
| `best_grades(history)` | The best grade per course; shared by FR-02 and FR-16 | `Dict[int, str]` |
| `GpaModel.calculate(student_id)` | The weighted GPA estimate; the latest attempt of a repeated course counts | `GpaResult` (`gpa` is `None` with a message when no GPA can be shown) |
| `grade_points(grade)` / `meets_minimum(grade, minimum)` | The 4.0 scale | `float` / `bool`; `DataSourceError` for a grade not on the scale |
| `ProgramModel.find_student_program(student_id)` / `get_program(program_id)` | The student's program and advisor; a program with its groups | `StudentProgram` / `Program` or `None` |
| `DegreeAuditModel.audit(student_id, now)` | Builds the full degree audit (FR-16) | `DegreeAudit`; `DataSourceError` on damaged or missing data |
| `percent_of(part, total)` | Percent rounded half-up to 0.1 | `Decimal` |
| `make_audit_pdf(student_name, audit, created_at)` | The audit as a PDF file | `bytes`; `ValueError` if there is no program |

Each controller's docstring lists the HTTP statuses it returns:
- 200 for a result.
- 400 for invalid input.
- 401 or 403 when access is refused.
- 404 when the record is unknown.
- 500 with a Retry button when the data cannot be read (GR-1).

## 4. Requirements and how they are met

### FR-01 View Course Offerings (UC-01)

| SRS statement | Verified by |
|---|---|
| Selecting S1 shows only its courses (AC-01.1) | `test_offerings_are_limited_to_the_selected_term_and_sorted_by_code`, `test_selected_semester_lists_its_courses_and_sections` |
| Code, name, credits; meetings, capacity and status, or "not available" (AC-01.2) | `test_offering_shows_course_and_section_details`, `test_unrecorded_values_are_shown_as_not_available`, `test_unrecorded_values_stay_empty_instead_of_defaults` |
| Partial filter by code or name, case-insensitive; "no matching courses" (AC-01.3) | `test_filter_matches_code_or_name_case_insensitively`, `test_keyword_filter_shows_only_matching_courses`, `test_keyword_without_match_shows_no_matching_courses` |
| No semester: "select a semester"; an invalid filter shows a message and keeps the view (AC-01.4) | `test_page_without_semester_prompts_to_select_one`, `test_invalid_keyword_shows_validation_message`, `test_too_long_keyword_shows_validation_message`, `test_unknown_semester_asks_for_a_valid_one` |
| A semester with no offerings shows a notice (AC-01.5) | `test_semester_without_offerings_shows_notice`, `test_term_without_offerings_returns_empty_list` |
| A data failure shows an error and no stale data (AC-01.6, GR-1) | `test_data_failure_shows_error_with_retry_and_no_data`, `test_missing_data_file_raises_data_source_error`, `test_malformed_data_raises_data_source_error` |
| Cancelled sections are not offered | `test_cancelled_sections_are_not_offered`, `test_cancelled_status_is_matched_in_any_letter_case` |
| Read-only (GR-3) | `test_viewing_offerings_does_not_change_data_files` |

Keyword rule (from the design): letters, digits, spaces and hyphens, at most 50 characters.

### FR-06 View Course/Section Details (UC-06)

| SRS statement | Verified by |
|---|---|
| Selecting section S shows the details of S (AC-06.1) | `test_details_belong_to_the_selected_section`, `test_details_page_shows_course_section_and_prerequisites`, `test_offerings_page_links_each_section_to_its_details` |
| Unrecorded fields are marked "not available" (AC-06.2) | `test_unrecorded_section_values_stay_empty`, `test_details_page_marks_unrecorded_values`, `test_unrecorded_minimum_grade_shows_not_available` |
| Missing prerequisite data is never shown as "no prerequisites" (GR-1) | `test_prerequisite_missing_from_catalog_is_kept_with_unknown_code`, `test_missing_prerequisite_file_raises_data_source_error`, `test_course_without_prerequisites_says_none_recorded` |
| An unknown identifier shows an error and a way back to the results | `test_unknown_or_invalid_section_shows_error_with_link_back`, `test_back_link_returns_to_the_same_results` |
| A retrieval failure shows an error and no cached details | `test_data_failure_shows_error_with_retry` |
| Opening details changes nothing (AC-06.3) | `test_viewing_details_does_not_change_data_files` |

### FR-02 Verify Course Prerequisites (UC-02)

| SRS statement | Verified by |
|---|---|
| A and B met: "satisfied", with both listed as met (AC-02.1) | `test_all_prerequisites_met_is_satisfied`, `test_satisfied_result_lists_met_prerequisites` |
| B missing: "not satisfied", with B unmet and A met (AC-02.2) | `test_one_missing_prerequisite_is_not_satisfied`, `test_grade_below_minimum_is_not_satisfied`, `test_not_satisfied_result_lists_unmet_prerequisites` |
| No prerequisites: "satisfied (none required)" (AC-02.3) | `test_course_without_prerequisites_is_satisfied`, `test_course_without_prerequisites_says_none_required` |
| Missing history or rule: "cannot be determined", never satisfied or not satisfied (AC-02.4) | `test_student_without_history_cannot_be_determined`, `test_unrecorded_minimum_grade_cannot_be_determined`, `test_prerequisite_missing_from_catalog_cannot_be_determined`, `test_minimum_grade_not_on_the_scale_cannot_be_determined`, `test_conflicting_duplicate_rules_cannot_be_determined`, `test_student_without_history_sees_cannot_be_determined_with_notice` |
| Read-only (AC-02.5, GR-3) | `test_checking_prerequisites_does_not_change_data_files` |
| A data failure shows an error and no result (AC-02.6, GR-1) | `test_data_failure_shows_error_and_no_result`, `test_missing_history_file_raises_data_source_error` |
| A repeated course counts with its best grade | `test_best_grade_counts_when_a_course_was_repeated` |

### FR-05 Calculate GPA (UC-05)

| SRS statement | Verified by |
|---|---|
| GPA = Σ(g × c) / Σc; SRS test cases T1 to T4 | `test_weighted_gpa_matches_srs_test_cases`, `test_gpa_of_student_with_history` |
| The displayed value is rounded half-up to 2 places | `test_gpa_rounds_half_up` |
| No eligible courses or 0 credits: a message, no division by zero (SRS test case T5) | `test_no_entries_gives_no_gpa_without_dividing_by_zero`, `test_student_without_history_gets_message_and_no_gpa`, `test_gpa_page_for_student_without_history` |
| An invalid record: no GPA, and the failing record is named (GR-1) | `test_invalid_record_gives_no_gpa_and_names_the_record`, `test_two_attempts_in_the_same_semester_are_invalid`, `test_record_for_unknown_course_or_term_is_invalid`, `test_gpa_page_lists_invalid_records_without_a_gpa` |
| Courses included and excluded are listed, with the estimate notice (GR-2) | `test_repeated_course_counts_only_the_latest_attempt`, `test_gpa_page_shows_estimate_courses_and_notice` |
| Signed out: asks to sign in; a data failure shows Retry | `test_gpa_page_without_student_asks_to_sign_in`, `test_gpa_page_data_failure_shows_retry` |
| Read-only (GR-3) | `test_calculating_gpa_does_not_change_data_files` |

### FR-16 Degree Progress Tracking & Degree Audit (UC-16, new in Phase 5)

| SRS statement | Verified by |
|---|---|
| Fetches the requirements, grades and saved schedules of the student | `test_program_groups_follow_the_seed_data`, `test_student_1001_progress_and_credits` |
| Marks each course Complete, In progress or Planned | `test_course_status_and_grade_are_shown`, `test_saved_schedule_of_the_active_term_is_in_progress`, `test_saved_schedule_of_a_planned_term_is_planned`, `test_completed_course_stays_complete_when_also_planned`, `test_in_progress_wins_over_planned`, `test_removed_section_in_a_saved_schedule_is_ignored` |
| Assigns courses to Core, General Education and Elective; sums the credits | `test_extra_elective_credits_are_not_counted_twice`, `test_completed_course_outside_the_program_is_listed_not_counted` |
| Remaining credits and percent complete | `test_student_1001_progress_and_credits` (21 of 33, 63.6%), `test_percent_is_rounded_half_up_to_one_place`, `test_percent_of_zero_total_is_zero` |
| Courses available through the FR-02 check («include» Validate Prerequisites) | `test_available_courses_use_the_fr02_check`, `test_low_grades_keep_follow_up_courses_unavailable`, `test_planned_course_is_not_listed_as_available` |
| Passing grades | `test_grade_d_counts_as_complete`, `test_failed_course_is_not_complete`, `test_repeated_course_uses_the_best_grade` |
| Export to PDF («include» Export Audit to PDF) | `test_pdf_download`, `test_no_program_pdf_is_refused` |
| No program: the advisor's contact instead of an audit (UC-16 2a) | `test_no_program_shows_the_advisor_contact`, `test_no_program_shows_advisor_contact`, `test_unknown_advisor_id_shows_no_advisor`, `test_student_with_no_row_has_no_program_and_no_advisor` |
| Data older than 24 h: show its date and use the data available (UC-16 2b) | `test_recent_record_is_not_stale`, `test_record_older_than_24_hours_is_stale_but_still_used`, `test_stale_record_shows_its_date_and_the_audit`, `test_recent_record_has_no_stale_notice` |
| A data failure shows an error and no audit (GR-1) | `test_damaged_program_data_is_a_data_failure` (several cases), `test_group_that_cannot_reach_its_credits_is_a_data_failure`, `test_missing_program_file_is_a_data_failure`, `test_grade_off_the_scale_is_a_data_failure`, `test_data_failure_shows_retry_and_no_audit` |
| Only the student's own audit (401, 403, the id comes from the session) | `test_signed_out_visitor_gets_401`, `test_advisor_without_the_permission_gets_403`, `test_page_ignores_a_student_id_in_the_address` |
| Read-only (GR-3) | `test_audit_never_changes_a_data_file`, `test_viewing_and_exporting_change_no_data_file` |

### NFR-01 Course Search Performance and Usability

| Requirement | Evidence |
|---|---|
| NFR-01: at least 95 of 100 searches show the correct result within 2.0 s | [NFR-01_course_search_results.md](evidence/NFR-01_course_search_results.md): **PASS**, 100 of 100. The median was about 20 ms and the slowest about 51 ms, on 300 courses and 913 sections. Every request is listed in the CSV file. |
| SRS 2.2: baseline WCAG accessibility; SRS 3.5.2: desktop and mobile | [Usability_Member1.md](evidence/Usability_Member1.md): **PASS** with 185 automated checks, a phone-size check and a keyboard check. Five problems were found and fixed. |

## 5. Evidence

| Evidence | Where |
|---|---|
| 24 screenshots of every FR state, phone size, the PDF and the tests passing | [screenshots/member1/README.md](screenshots/member1/README.md) |
| NFR-01 report and raw timings | `evidence/NFR-01_course_search_results.md`, `evidence/NFR-01_course_search_results.csv` |
| Usability report | `evidence/Usability_Member1.md` |
| Rules and test students of the seed data | `src/data/README.md` |

Regenerate the evidence with these commands:

```
python tests/nfr01_course_search.py
python docs/phase5/screenshots/capture_member1.py
python -m pytest tests/test_usability_member1.py -v
```

## 6. Team decisions and known limits

- **No UIS:** there is no live University Information System. The record date in FR-16 is the
  last-modified time of `completed_courses.csv`. That time belongs to the whole file, so a change
  for one student refreshes the date for everybody.
- **Enrollment:** the planner has no enrollment records. The saved schedule (FR-11) of the
  ACTIVE term stands for "In progress", and the saved schedule of a PLANNED term stands for
  "Planned".
- **Passing grade:** D or better counts as complete in the degree audit; F does not.
- **Repeated courses:** the prerequisite check and the degree audit use the best grade. The GPA
  uses the latest attempt, and lists the earlier attempts as excluded. Both rules are written in
  `src/data/README.md`.
- **Credit cap:** extra credits in a group never count toward another group, so the percent
  complete can never pass 100%.
- **"Available now":** this lists Remaining courses whose FR-02 result is Satisfied. A course
  that is already planned or in progress is not listed.
- **Damaged data:** an audit is never built from inconsistent data. Examples are a group whose
  courses cannot reach its required credits, or a course that is in two groups. These raise
  `DataSourceError`, and the page shows Retry (GR-1).
- **FR-02 and FR-05 sign-in:** these pages use `current_student_id()`, which reads the signed-in
  user from the session. A demo student is off unless `PLANNER_DEMO_STUDENT_ID` is set.
- **Performance limit:** the NFR-01 time is measured until the whole HTML page arrives. The
  browser's drawing time is not included.
- **Usability limit:** this is an expert check against WCAG. There was no study with real users
  and no real screen reader.
