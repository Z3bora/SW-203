# Data files

The application stores its data in CSV files (Design Document, Section 4.4.2).
Each file has a header row. Column names follow the Phase 3 data dictionary.

## Format rules

- Dates use `YYYY-MM-DD`. Times use 24-hour `HH:MM`.
- Days use `SUN`, `MON`, `TUE`, `WED`, `THU` (the Sunday-Thursday week).
- An empty cell means the value is **not recorded**. The application shows it as
  "not available" and never replaces it with a default (SRS GR-1).
- To change columns, open a Pull Request so every team member sees the change.

## Files (owner: Member 1)

| File | Columns | Purpose |
|---|---|---|
| `terms.csv` | term_id, name, start_date, end_date, status | Academic terms. Status is COMPLETED, ACTIVE or PLANNED. |
| `courses.csv` | course_id, code, name, credit_hours | Course catalog. |
| `sections.csv` | section_id, course_id, term_id, section_number, max_capacity, enrolled_count, status | Course offerings per term. Status is OPEN, FULL or CANCELLED. |
| `meeting_times.csv` | meeting_id, section_id, day_of_week, start_time, end_time | Weekly time slots of a section. Used by conflict detection (FR-04). |
| `prerequisites.csv` | course_id, prerequisite_course_id, min_grade | A course requires **all** of its listed prerequisites, each at the minimum letter grade. |
| `completed_courses.csv` | student_id, course_id, term_id, grade | Completed-course history with letter grades. Used by FR-02, FR-05 and FR-16. |
| `programs.csv` | program_id, code, name | Degree programs (FR-16). |
| `requirement_groups.csv` | program_id, category, required_credits | Credits a program requires per category. Category is CORE, GENERAL_EDUCATION or ELECTIVE; at most one row per program and category. |
| `program_courses.csv` | program_id, course_id, category | Which courses count toward which group. A course is in at most one group of a program. |
| `student_programs.csv` | student_id, program_id, advisor_id | Each student's program and advisor (`advisor_id` is a `users.csv` id). An empty `program_id` means no program is recorded. |

## Files (owner: Member 4, FR-19 and FR-20)

| File | Columns | Purpose |
|---|---|---|
| `users.csv` | user_id, email, password_hash, first_name, last_name, status, role_code | Accounts. Status is ACTIVE, INACTIVE or LOCKED; only ACTIVE accounts can sign in. Passwords are stored only as salted hashes (`werkzeug.security`). |
| `roles.csv` | role_code, role_name, description | STUDENT, ADVISOR, INSTRUCTOR, CHAIR, ADMIN. |
| `permissions.csv` | permission_id, resource, action, scope, description | What can be done. Scope is OWN, ADVISEES, DEPARTMENT or ALL. |
| `role_permissions.csv` | role_code, permission_id | Which role holds which permission. Changed from the Access Control page. Anything not listed is denied. |
| `audit_logs.csv` | occurred_at, user_id, event_type, entity_type, entity_id, details | Created on first write and not committed (`.gitignore`). Rows are only added. `occurred_at` is UTC ISO 8601. |
| `add_drop_deadlines.csv` | term_id, add_drop_deadline | The add/drop deadline of each term (FR-20). Kept apart from `terms.csv` so Member 1's columns stay unchanged. |
| `registration_windows.csv` | window_id, term_id, opens_at, closes_at, min_earned_credits, max_earned_credits | When registration opens and closes (`YYYY-MM-DD HH:MM`, server time) and for which earned credits. An empty maximum means no limit. |

Term start and end dates are edited on the Terms page, which rewrites those two columns of
`terms.csv` and keeps every other column as it is.

## Files (owner: Member 4, FR-15 and FR-18)

| File | Columns | Purpose |
|---|---|---|
| `notification_preferences.csv` | user_id, email_enabled | `yes` sends notifications by email as well as in the app. A user with no row gets in-app notifications only. |
| `notifications.csv` | notification_id, user_id, event_type, event_key, channel, subject, message, created_at, sent_at, delivery_status, retry_count, is_read | One row per channel (IN_APP or EMAIL). Status is DELIVERED, SENT or FAILED. Created on first write and not committed. |
| `email_outbox.csv` | sent_at, to, subject, message | Stand-in email gateway: each sent email is written here. Created on first write and not committed. |

FR-15 (Reset Student History) deletes the student's rows from `completed_courses.csv`.
`permissions.csv` lists `history/reset` (id 17, students) and `notifications/view` (id 18, every role); id 16 is Member 1's `degree_audit/view`.

## Files (owner: Member 3, FR-11 and FR-12)

| File | Columns | Purpose |
|---|---|---|
| `draft_schedules.csv` | draft_id, student_id, term_id, name, created_at, updated_at | The saved schedule of a student for a term. At most one row per student and term. Created on the first save and not committed (`.gitignore`). |
| `draft_schedule_items.csv` | draft_id, section_id | The sections of a saved schedule. Created on the first save and not committed. |

Saving replaces the sections of the existing row. A missing file means nothing is saved yet;
a damaged file is a data failure. `src/data/permissions.csv` also lists the student permissions
`schedule/view`, `schedule/save`, `schedule/load` and `schedule/clear` (ids 12 to 15).

### Test accounts (sample data only)

| User id | Email | Password | Role |
|---|---|---|---|
| 1001 | student1001@planner.test | Student-1001 | STUDENT |
| 1002 | student1002@planner.test | Student-1002 | STUDENT |
| 1003 | student1003@planner.test | Student-1003 | STUDENT |
| 2001 | advisor2001@planner.test | Advisor-2001 | ADVISOR |
| 3001 | chair3001@planner.test | Chair-3001 | CHAIR |
| 4001 | instructor4001@planner.test | Instructor-4001 | INSTRUCTOR |
| 9001 | admin9001@planner.test | Admin-9001 | ADMIN |

Student ids match `completed_courses.csv`. Signing in sets `session["user_id"]` to the user id (an int).

### Protecting a page

```python
from controllers.auth import permission_required

@my_bp.route("/my-page")
@permission_required("resource", "action")   # e.g. ("terms", "manage")
def my_page():
    scope = g.permission_scope   # "OWN", "ADVISEES", "DEPARTMENT" or "ALL"
```

Not signed in gives HTTP 401, a missing permission gives HTTP 403 and an audit-log entry.
Add a row to `permissions.csv` and `role_permissions.csv` for each new resource/action.

## Rules for prerequisites and grades (team decisions for SRS FR-02)

- Grades use the 4.0 scale: A 4.0, A- 3.7, B+ 3.3, B 3.0, B- 2.7, C+ 2.3, C 2.0,
  C- 1.7, D+ 1.3, D 1.0, F 0.0 (`src/models/grade_scale.py`). Any other grade is a data error.
- A prerequisite is met when the student's **best** grade in that course is at or above
  `min_grade`. A repeated course counts with its highest grade.
- A student with no rows in `completed_courses.csv` gets "cannot be determined", because the
  file cannot tell "no courses taken" from "history not entered" (SRS AC-02.4).
- An empty `min_grade`, or a prerequisite pointing to a course missing from `courses.csv`,
  makes that prerequisite "cannot be determined".

## Rules for the GPA estimate (team decisions for SRS FR-05)

- GPA = sum(grade points x credit hours) / sum(credit hours), using the scale above and the
  course's `credit_hours` from `courses.csv`.
- For a repeated course only the **latest** attempt (by term start date) counts. Earlier
  attempts are listed as "not included". (The prerequisite check uses the best grade instead,
  because it asks whether the student ever passed the course.)
- The displayed GPA is rounded half-up to 2 decimal places: 3.125 shows as 3.13.
- If any record has a grade off the scale, credit hours that are missing or not above 0, an
  unknown course or term, a course with no code or name, or the same course twice in one
  semester, no GPA is shown and those records are listed.
- Damage to a file's structure (a missing column, or an id that is not a whole number) is a
  data failure: the page shows an error with Retry and no result.

## Rules for the degree audit (team decisions for SRS FR-16)

- A course is **Complete** when the student's best grade is D or better; F is not passed.
- A course in the saved schedule (FR-11) of the ACTIVE term is **In progress**; one in the
  saved schedule of a PLANNED term is **Planned**. There is no enrollment file, so the saved
  schedule stands in for the "current position" named in the SRS.
- Completed credits count toward a group only up to its required credits. Total = sum of the
  groups. Percent complete = counted / total, rounded half-up to 1 decimal place (21/33 = 63.6%).
- A course is **available** when it is Remaining (not complete and in no saved schedule) and
  the FR-02 check says "satisfied". Passed courses that belong to no group are listed but not
  counted.
- The courses of a group must add up to at least its required credits; otherwise the program
  data is a data failure (the student could never reach 100%).
- No program recorded: the advisor's contact is shown instead of an audit (UC-16 2a).
- There is no UIS connection in this project. The record date is the last change of
  `completed_courses.csv`; older than 24 hours shows that date with a notice, and the audit
  still uses the data (UC-16 2b).
- Damaged program data (unknown category, credits not above 0, a course in two groups, an
  unknown course or program) is a data failure: error with Retry and no audit (GR-1).

## Test cases built into the sample data

| Case | Where |
|---|---|
| Two sections of one course, one full | sections 101 (OPEN) and 102 (FULL) |
| Time conflict | sections 101 and 103 overlap on SUN 10:00-10:30 |
| Back-to-back classes (no conflict) | section 101 ends TUE 10:30, section 108 starts TUE 10:30 |
| Capacity not recorded | section 105 |
| Meeting time not recorded | section 106 |
| Cancelled section | section 107 |
| Term with no offerings | term 5 (Summer 2027) |
| Course with two prerequisites | CSAI202 (needs CSAI201 and MATH101), CSAI301 |
| Student with history | 1001 (prerequisites met for CSAI201) |
| Student with weak grades | 1002 (CSAI101 grade D, below the C needed for CSAI102) |
| Student with no history | 1003 (GPA cannot be calculated) |
| Degree audit in progress | 1001: 21 of 33 credits (63.6%), CSAI201 and CSAI203 available |
| Grade D counts as complete | 1002: CSAI101 (D) complete, 8 of 33 credits (24.2%) |
| No program recorded | 1003: the advisor's contact is shown instead of an audit |
