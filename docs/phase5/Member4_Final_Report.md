# Final Report: System & Student Management (Member 4)

Academic Course & Schedule Planner · CSAI 203 Fall 2026 · Team 7
Member 4: Kirolus Abd Nabil (202402088)

## 1. Introduction

Member 4 owns the System & Student Management module: who may use the planner, when students may register, and the services around a student's record. Over Phases 4 and 5 the module delivered five functional requirements from the SRS:

| FR | Name | Phase | Status |
|---|---|---|---|
| FR-19 | Role-Based Access Control & Permission Management | 4 | Completed |
| FR-20 | Academic Term & Registration Window Management | 4 | Completed |
| FR-14 | Export Schedule Plan (PDF) | 4 | Completed |
| FR-15 | Reset Student History | 5 | Completed |
| FR-18 | Notification / Alert Management | 5 | Completed |

All five are implemented in Python Flask with the MVC structure of the design document (Section 4.4.2): models in `src/models`, Jinja templates in `src/views/templates`, and Flask blueprints in `src/controllers`, with CSV files as the data store. All 317 tests of the project pass, 102 of them for this module.

## 2. Requirements and how they are met

### 2.1 FR-19 Role-Based Access Control & Permission Management

**SRS:**
- Every protected action is checked against the role's permissions (per action, with scope own, advisees, department or all) and is denied by default.
- Unauthenticated requests receive HTTP 401; unauthorized ones receive HTTP 403.
- The administrator manages the mappings; invalid mappings are rejected.
- Every change and every denied access is audited.

**Implementation:**
- `user_model.py` checks the email and password against salted scrypt hashes; only ACTIVE accounts sign in.
- `access_control_model.py` stores roles, permissions (resource, action, scope) and role-permission pairs. `find_allowed_scope` returns the widest scope a role holds, or `None` (deny by default).
- The decorator `@permission_required` in `auth.py` protects every page:
  - 401 when nobody is signed in
  - 403 plus an `ACCESS_DENIED` audit entry when not allowed
  - 500 (fail safe) when the permission data can't be read
- The Access Control page (`access_controller.py`, `access/manage.html`) grants and removes permissions. It rejects unknown roles, unknown permissions and duplicates. It also refuses to remove the last manage-access permission, so the administrators can't be locked out.
- Session safety:
  - the session is cleared at sign-in
  - redirects only go to paths on this site
  - cookies are `HttpOnly` and `SameSite=Lax`
  - sign-out uses POST

**Tests:** `test_auth.py` (19) and `test_access_control.py` (18).

### 2.2 FR-20 Academic Term & Registration Window Management

**SRS:**
- An administrator sets term dates, the add/drop deadline and registration windows with credit ranges.
- The system validates the date order and overlaps, opens and closes windows by server time, and checks earned credits.
- An invalid input gets a reason, and a blocked student gets an explanation.
- A scheduling failure fails safely.

**Implementation:**
- `term_model.py` checks the term rules: start before end, deadline inside the term, no overlapping terms.
- It also checks the window rules:
  - the window opens before it closes
  - it closes by the deadline
  - the minimum credits are not above the maximum
  - no overlap in both time and credits for the same term
- `check_registration` gives one of four results, each with its reason: no window, closed (with the next opening time), open and the student fits, or open for other credit ranges.
- Time comes from the server.
- `count_earned_credits` counts each passed course once.
- The Terms page (admin and chair) and the My Registration page (students) are in `term_controller.py`.
- If the data can't be read, registration is shown as not allowed.

**Tests:** `test_terms.py` (30).

### 2.3 FR-14 Export Schedule Plan (PDF)

**SRS:**
- Generates a downloadable PDF of the schedule with the section details, credit totals and disclaimers.
- Export is disabled when the workspace is empty.
- An error is shown if generation fails.

**Implementation:**
- `schedule_export_model.py` reads the sections from Member 1's catalog.
- It builds the PDF content: title, student, term, date, the planning disclaimer, the table and the total credit hours.
- It writes a valid PDF with a small hand-written writer, with page breaks and an xref table, so no external library is needed.
- `schedule_controller.py`:
  - disables the button and returns 400 for an empty schedule
  - returns 500 with a message, and never a broken file, when generation fails
- NFR-04 is checked by a test: 95 of 100 exports of 6 sections finish within 1.5 s.

**Tests:** `test_schedule_export.py` (12).

### 2.4 FR-15 Reset Student History (Phase 5)

**SRS (FR-15, UC-15):**
- Deletes all of a student's completed courses and grades.
- Input: the student, the reset command and the confirmation.
- The system displays a confirmation dialog, deletes the entries and clears the GPA.
- Output: a success message and the reset screen.
- If the student cancels, nothing is deleted.

**Implementation:**
- `history_reset_model.py`:
  - `count_history` counts the student's records
  - `reset_history` rewrites `completed_courses.csv` without the student's rows, using the atomic `write_rows`, and returns how many were deleted
- `history_controller.py` follows UC-15 step by step:
  1. `GET /history/reset` shows the number of records and the **Reset History** button.
  2. The first POST shows the confirmation question; **Cancel** deletes nothing.
  3. The POST with `confirm=yes` deletes the records.
- After a confirmed reset, the student gets the success message, a `STUDENT_HISTORY_RESET` audit entry is written, and a notification is sent (FR-18).
- The GPA page (FR-05) reads the same file, so the GPA estimate is cleared at once.
- Rules:
  - the permission `history/reset` has scope OWN and is held only by students
  - the student id always comes from the signed-in user, so no one can reset another student's history
  - an empty history gives 400 and a disabled button
  - a data failure gives 500 and deletes nothing

**Tests:** `test_history_reset.py` (11):
- only the right rows are deleted
- the confirmation step deletes nothing
- cancel deletes nothing
- a confirmed reset clears the GPA
- the audit entry and the notification are written
- an empty history is refused
- a data failure changes nothing
- 401 and 403

### 2.5 FR-18 Notification / Alert Management (Phase 5)

**SRS (FR-18, UC-18):**
- When a business event occurs, the system selects the template and recipient, checks the channel preferences, creates an in-app notification and/or sends an email, and stores the delivery status and time.
- Failed emails are retried, then set to FAILED.
- When email is disabled, only the in-app notice is stored.
- An invalid recipient is recorded as a failure.
- Duplicate notifications for the same event key are not sent.

**Implementation:** `notification_model.py`, with `NotificationModel.notify` following UC-18:
1. Select the template from `TEMPLATES` and fill in the values.
2. Skip the event if the user already has its `event_key` (no duplicates).
3. Check the recipient: an unknown or inactive user is stored as `FAILED` and audited (`NOTIFICATION_FAILED`).
4. Store the in-app notification (`IN_APP / DELIVERED`).
5. If the user's preference says email: try the gateway, retry up to two times, then store `SENT` or `FAILED` with the retry count. A final failure is audited, and the in-app notice still arrives.

Every notification stores its created time, sent time, status, retry count and read flag. These are the fields of the Notification entity in the data dictionary.

**The notification page:** `notification_controller.py` gives every role a Notifications page. It lists the user's in-app notices, newest first, with the unread count. The user can mark a notice as read (only their own) and turn email on or off.

**Events sent now:**
- When an admin or chair adds a registration window, every active student whose earned credits fit gets a notice (the "registration window opens" event in the SRS).
- When a student resets their history, they get a notice.

The helper `send_event` lets the other modules raise events. A notification failure never stops the main action.

**Tests:** `test_notifications.py` (12):
- in-app plus email
- email turned off
- duplicate event
- invalid recipient
- failure after retries
- success on a retry
- unread list
- mark as read, and not someone else's
- saving the preference
- 401
- window notifications only for eligible students

## 3. Testing summary

All tests run with `python -m pytest`. Each test works on a temporary copy of `src/data`, so the real data never changes.

| Test file | Tests | FR | Result |
|---|---|---|---|
| test_auth.py | 19 | FR-19 | Pass |
| test_access_control.py | 18 | FR-19 | Pass |
| test_terms.py | 30 | FR-20 | Pass |
| test_schedule_export.py | 12 | FR-14, NFR-04 | Pass |
| test_history_reset.py | 11 | FR-15 | Pass |
| test_notifications.py | 12 | FR-18 | Pass |
| **Member 4 total** | **102** | | **Pass** |
| Whole project | 317 | all modules | Pass |

The tests are both unit tests of the models (rules, counts, file contents) and page tests through Flask's test client (status codes, messages, roles, audit entries).

Every requirement is tested for:
- the success path
- each error path the SRS names
- the role checks: 401 when signed out, and 403 for the wrong role

The new pages were also checked by hand in the browser on a copy of the data: the reset confirmation, the reset result, and the notification that followed it.

## 4. Design decisions and changes from the design

| Topic | Decision | Reason |
|---|---|---|
| Data store | CSV files instead of PostgreSQL | Allowed by Design 4.4.2; same columns as the data dictionary |
| Email gateway | A stand-in gateway writes emails to `email_outbox.csv`; a real SMTP sender can be plugged in with the `EMAIL_SENDER` setting | No mail server in the course environment; the retry and failure logic is still real and tested |
| Channel preference | `notification_preferences.csv`; a user with no row gets in-app only | In-app notices are always available; email is opt-in |
| Retry policy | One try plus up to two retries, then FAILED | The SRS asks for a configured policy; kept small and visible as `MAX_EMAIL_RETRIES` |
| Window event | Sent when the window is added, to students whose credits fit | There is no background scheduler; the notice says when the window opens |
| Reset history | Deletes the student's rows from `completed_courses.csv`; only the student may reset their own history | Matches FR-15; the OWN scope prevents resetting another student's data |
| Confirmation | A server-side confirmation page instead of a JavaScript dialog | Works without JavaScript, and the delete needs an explicit `confirm=yes` |
| Audit log | Append-only CSV, also used for history resets and failed notifications | One place to review sensitive actions |

## 5. Known limitations and future work

- **Email** is written to an outbox file. Connecting a real mail server only needs an `EMAIL_SENDER` function.
- **Registration window events** are sent when a window is created. A scheduler could also send a notice at the moment a window opens.
- **The ADVISEES and DEPARTMENT scopes** are checked and passed to the pages, but there is no advisor-assignment or department data yet to filter by.
- **Other modules** (for example FR-17 override decisions) can send notifications with `send_event` once they are built.

## 6. Conclusion

The System & Student Management module meets all five of its requirements:
- FR-19 controls who can do what.
- FR-20 controls when students can register.
- FR-14 exports the plan.
- FR-15 lets a student safely reset their history.
- FR-18 informs users about important events.

Each requirement is traced to its model, view, controller and tests, and the whole project passes 317 tests.

User documentation: `docs/phase5/Member4_User_Guide.md`. Technical documentation: `docs/phase5/Member4_Technical_Documentation.md`.
