# Technical Documentation: System & Student Management (Member 4)

Academic Course & Schedule Planner, Team 7. Member 4: Kirolus Abd Nabil (202402088).

## 1. Overview

| FR | Name | Phase |
|---|---|---|
| FR-19 | Role-Based Access Control & Permission Management | 4 |
| FR-20 | Academic Term & Registration Window Management | 4 |
| FR-14 | Export Schedule Plan as PDF | 4 |
| FR-15 | Reset Student History | 5 |
| FR-18 | Notification / Alert Management | 5 |

The application uses Python 3 and Flask, with the Model-View-Controller pattern and CSV files as the data store (Design 4.4.2):
- **Models** (`src/models/`) read and write the CSV files and hold the business rules.
- **Views** (`src/views/templates/`) are Jinja HTML templates with no business rules.
- **Controllers** (`src/controllers/`) are Flask blueprints registered in `src/app.py`. Each route checks the permission, calls a model and renders a view.

A request goes through these steps: browser → `@permission_required` (`auth.py`) → controller → model → CSV files. The controller then renders the template for the browser.

## 2. Files

### Models
| File | Main functions | FR |
|---|---|---|
| `user_model.py` | `check_email_and_password`, `find_user_by_id`, `get_all_users` | 19 |
| `access_control_model.py` | `find_allowed_scope`, `give_permission_to_role`, `take_permission_from_role`, `get_role_permissions` | 19 |
| `audit_log_model.py` | `add_entry` (append-only) | 15, 18, 19, 20 |
| `term_model.py` | `change_term_dates`, `add_registration_window`, `remove_registration_window`, `check_registration`, `count_earned_credits` | 20 |
| `schedule_export_model.py` | `get_schedule_rows`, `make_schedule_pdf`, `write_pdf` | 14 |
| `history_reset_model.py` | `count_history`, `reset_history` | 15 |
| `notification_model.py` | `notify`, `send_email`, `get_inbox`, `mark_as_read`, `is_email_enabled`, `set_email_enabled` | 18 |
| `csv_store.py` (shared) | `write_rows` (atomic replace), `append_row` | all |

### Controllers
| File | Routes | Permission |
|---|---|---|
| `auth.py` | the `permission_required` decorator, `get_signed_in_user`, `save_audit_entry` | none |
| `auth_controller.py` | `GET/POST /login`, `POST /logout` | none |
| `access_controller.py` | `GET /admin/access`, `POST /admin/access/add`, `POST /admin/access/remove` | access_control/manage |
| `term_controller.py` | `GET /admin/terms`, `POST /admin/terms/<id>/dates`, `POST /admin/terms/windows/add`, `POST /admin/terms/windows/<id>/remove` | terms/manage |
| | `GET /registration` | registration/check |
| `schedule_controller.py` | `GET /schedule/export`, `GET /schedule/export/pdf` | schedule/export |
| `history_controller.py` | `GET /history/reset`, `POST /history/reset` | history/reset |
| `notification_controller.py` | `GET /notifications`, `POST /notifications/<id>/read`, `POST /notifications/preferences`; also the helper `send_event` | notifications/view |

### Views
| Template | FR |
|---|---|
| `auth/login.html`, `auth/access_error.html` | 19 |
| `access/manage.html` | 19 |
| `terms/manage.html`, `terms/registration.html` | 20 |
| `schedule/export.html` | 14 |
| `history/reset.html` | 15 |
| `notifications/list.html` | 18 |

`base.html` shows each menu link only to the roles that may use it. Hiding a link is for convenience; the real protection is on the route.

## 3. Data files (`src/data/`)

| File | Columns | Written by |
|---|---|---|
| `users.csv` | user_id, email, password_hash, first_name, last_name, status, role_code | seed only |
| `roles.csv` | role_code, role_name, description | seed only |
| `permissions.csv` | permission_id, resource, action, scope, description | seed only |
| `role_permissions.csv` | role_code, permission_id | Access Control page |
| `audit_logs.csv` | occurred_at, user_id, event_type, entity_type, entity_id, details | every audited action (runtime) |
| `add_drop_deadlines.csv` | term_id, add_drop_deadline | Terms page |
| `registration_windows.csv` | window_id, term_id, opens_at, closes_at, min_earned_credits, max_earned_credits | Terms page |
| `notification_preferences.csv` | user_id, email_enabled | Notifications page |
| `notifications.csv` | notification_id, user_id, event_type, event_key, channel, subject, message, created_at, sent_at, delivery_status, retry_count, is_read | `notify` (runtime) |
| `email_outbox.csv` | sent_at, to, subject, message | stand-in email gateway (runtime) |
| `completed_courses.csv` (Member 1) | student_id, course_id, term_id, grade | FR-15 deletes a student's rows |

The runtime files (`audit_logs.csv`, `notifications.csv`, `email_outbox.csv`) are created on first write and listed in `.gitignore`.
- **Dates:** `YYYY-MM-DD`.
- **Times:** `YYYY-MM-DD HH:MM` (server time). The audit log uses UTC ISO 8601.
- **Writing:** every full rewrite goes through `write_rows`, which writes a temporary file and then swaps it in with `os.replace`. A failed write never leaves a half-written file.

## 4. Role-based access control (FR-19)

- **Permissions:** each permission is a *resource + action + scope*. The scopes go from narrowest to widest: OWN, ADVISEES, DEPARTMENT, ALL.
- **Deny by default:** `find_allowed_scope(role, resource, action)` returns the widest scope the role holds, or `None` (denied).
- **`@permission_required(resource, action)`** runs before the page:
  - nobody signed in → 401
  - the permission file can't be read → 500, and nobody gets in (fail safe)
  - no permission → 403, plus an `ACCESS_DENIED` audit entry
  - allowed → the scope goes into `g.permission_scope` and the page runs
- **Passwords** are stored only as salted scrypt hashes (werkzeug).
- **Sign-in protections:**
  - the old session is cleared at sign-in
  - the `next` redirect only goes to paths on this site
  - cookies are `HttpOnly` and `SameSite=Lax`
  - sign-out uses POST
- The last `access_control/manage` mapping can't be removed.

Permissions held by each role:

| Role | Permission ids |
|---|---|
| Student | 1, 2, 4, 10, 11, 12–15 (Member 3), 16 (Member 1), 17, 18 |
| Advisor | 1, 3, 5, 18 |
| Instructor | 1, 18 |
| Chair | 1, 7, 18 |
| Admin | 1, 6, 8, 9, 18 |

## 5. Terms and registration windows (FR-20)

**Rules for term dates:**
1. The start is before the end.
2. The add/drop deadline is inside the term.
3. The term doesn't overlap another term.

**Rules for windows:**
1. The window opens before it closes.
2. It closes by the add/drop deadline.
3. The minimum credits are not above the maximum.
4. No two windows of the same term overlap in both time and credit range (`windows_overlap`).

`check_registration(term, credits, now)` has four outcomes:
1. no window set
2. closed now (with the next opening time when one fits the student)
3. open and the credits fit
4. open, but not for these credits

The clock is the server time; tests fix it with the `FIXED_NOW` setting. If the data can't be read, the student sees "not allowed" (fail safe).

Earned credits are the credit hours of passed courses (grade points above 0), each course counted once.

## 6. Export schedule as PDF (FR-14)

- **Input:** section ids in the address (`?section=101&section=108`).
- **Content:** `get_schedule_rows` reads Member 1's catalog. `make_schedule_pdf` builds the title, student, term, date, the "not an official registration" note, the table and the total.
- **Writer:** `write_pdf` is a small hand-written PDF writer: Helvetica fonts, US Letter, page breaks by line height, and an xref table of byte offsets.
- **Errors:** an empty schedule gives 400 and a disabled button. Any failure while building gives 500 with a message, and no file is sent.
- **Speed (NFR-04):** 95 of 100 exports of 6 sections take under 1.5 s (test `test_export_is_fast_enough`).

## 7. Reset student history (FR-15)

The reset has three steps (UC-15):
1. `GET /history/reset` shows how many completed courses the student has, and the **Reset History** button.
2. `POST /history/reset` without `confirm=yes` shows the confirmation question. **Cancel** goes to `?cancelled=1`, and nothing is deleted.
3. `POST /history/reset` with `confirm=yes`:
   - `HistoryResetModel.reset_history(student_id)` removes **only** that student's rows from `completed_courses.csv`
   - it writes a `STUDENT_HISTORY_RESET` audit entry
   - it sends a `HISTORY_RESET` notification
   - it redirects with "N records were deleted."

Other rules:
- The GPA page reads the same file, so the GPA estimate is cleared at once.
- An empty history gives 400 and a disabled button.
- A read or write failure gives 500 and "Nothing was deleted".
- The student id always comes from the signed-in user (scope OWN), so one student can never reset another student's history.

## 8. Notifications (FR-18)

`NotificationModel.notify(event_type, user_id, event_key, values, now)` follows UC-18:
1. **Template:** `TEMPLATES[event_type]` gives the subject and message, filled with `values`.
2. **Duplicate check:** if this user already has a notification with the same `event_key`, nothing is sent.
3. **Recipient check:** an unknown or inactive user gets a `FAILED` row and a `NOTIFICATION_FAILED` audit entry.
4. **In-app:** always stored as `IN_APP / DELIVERED`.
5. **Email:** only if `notification_preferences.csv` says `yes`. The gateway is tried once and retried up to `MAX_EMAIL_RETRIES` (2) times.
   - Success: `EMAIL / SENT`, with the number of retries used.
   - Failure after all retries: `EMAIL / FAILED` plus an audit entry. The in-app notice is still delivered.

**The email gateway** is a stand-in: `write_to_outbox` writes each email to `email_outbox.csv`. The model takes any `email_sender(email, subject, message, time)` function. The app setting `EMAIL_SENDER` can replace it with a real SMTP sender, and the tests use it to simulate a failing gateway.

**Events used now:**

| Event type | Sent when | Recipients | Event key |
|---|---|---|---|
| `REGISTRATION_WINDOW_ADDED` | an admin or chair adds a window | every active student whose earned credits fit | `window-<id>` |
| `HISTORY_RESET` | a student resets their history | that student | `history-reset-<student>-<time>` |

Other modules send a notification with `send_event(event_type, user_id, event_key, values)` from `notification_controller.py`. A notification failure is logged and never stops the main action. To add an event, add a template to `TEMPLATES` and call `send_event`.

## 9. Audit events

| Event | Written by |
|---|---|
| `ACCESS_DENIED` | `permission_required` |
| `ROLE_PERMISSION_ADDED`, `ROLE_PERMISSION_REMOVED` | Access Control page |
| `TERM_DATES_CHANGED`, `REGISTRATION_WINDOW_ADDED`, `REGISTRATION_WINDOW_REMOVED` | Terms page |
| `STUDENT_HISTORY_RESET` | Reset History page |
| `NOTIFICATION_FAILED` | `NotificationModel` |

## 10. Settings

| Setting | Use |
|---|---|
| `DATA_DIR` | Folder of the CSV files (`PLANNER_DATA_DIR` environment variable) |
| `SECRET_KEY` | Session signing key (`SECRET_KEY` environment variable; random if missing) |
| `FIXED_NOW` | Tests only: a fixed server time |
| `EMAIL_SENDER` | Optional function that replaces the stand-in email gateway |

## 11. Running and testing

```
pip install -r requirements.txt
python -m pytest          # all 576 tests
python src/app.py         # http://127.0.0.1:5000
```

Every test copies `src/data` to a temporary folder (`tmp_path`), so tests never change the real data.

| Test file | Tests | FR |
|---|---|---|
| `tests/test_auth.py` | 19 | 19 |
| `tests/test_access_control.py` | 18 | 19 |
| `tests/test_terms.py` | 30 | 20 |
| `tests/test_schedule_export.py` | 12 | 14, NFR-04 |
| `tests/test_history_reset.py` | 11 | 15 |
| `tests/test_notifications.py` | 12 | 18 |
| **Member 4 total** | **102** | |
