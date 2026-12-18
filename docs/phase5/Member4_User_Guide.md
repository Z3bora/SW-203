# User Guide: System & Student Management (Member 4)

Academic Course & Schedule Planner, Team 7. Member 4: Kirolus Abd Nabil (202402088).

This guide shows how each user uses the Member 4 pages:

| FR | Feature |
|---|---|
| FR-19 | Sign in and roles |
| FR-20 | Terms and registration windows |
| FR-14 | Export schedule as PDF |
| FR-15 | Reset history |
| FR-18 | Notifications |

## 1. Starting the application

1. Open a terminal in the project folder (`SW-203`).
2. Install the libraries once: `pip install -r requirements.txt`
3. Start the app: `python src/app.py`
4. Open `http://127.0.0.1:5000` in a browser.

Test accounts (sample data only):

| Role | Email | Password |
|---|---|---|
| Student (21 credits) | student1001@planner.test | Student-1001 |
| Student (8 credits) | student1002@planner.test | Student-1002 |
| Student (no history) | student1003@planner.test | Student-1003 |
| Academic Advisor | advisor2001@planner.test | Advisor-2001 |
| Department Chair | chair3001@planner.test | Chair-3001 |
| Instructor | instructor4001@planner.test | Instructor-4001 |
| System Administrator | admin9001@planner.test | Admin-9001 |

## 2. Signing in and out (FR-19)

1. Click **Sign in** in the top menu.
2. Enter your email and password and click **Sign in**.
3. The menu now shows your name, the links your role may use, and **Sign out**.

- **Wrong email or password:** the page says "The email or password is incorrect." For security, it doesn't say which of the two is wrong.
- **Locked accounts** can't sign in.
- **Sign out:** click **Sign out** to end your session.

### What the error pages mean

| Page | Why you see it | What to do |
|---|---|---|
| **Sign In Required** (401) | You opened a protected page without signing in | Click **Sign in**; you return to the page afterwards |
| **Access Denied** (403) | Your role does not have permission for this page | Use a page from your menu; the attempt is recorded |
| **Not Available** (500) | The system could not read its data | Try again later |

## 3. Student pages

### 3.1 My Registration (FR-20)
**Menu → My Registration.** For each upcoming term, the page shows:
- your **earned credits** (credits of the courses you passed)
- the add/drop deadline
- **Can I register now?**: **Yes** or **No**, with the reason, for example:
  - "Registration is open until 2026-12-31 23:59."
  - "Registration is open only for students with 15 or more earned credits. You have 8."
  - "Registration is closed. It opens on 2027-05-02 09:00."

Windows open and close by the **server time** shown on the page.

### 3.2 Export Schedule (FR-14)
1. **Menu → Export Schedule.**
2. Under **Choose sections**, tick the sections of your plan and click **Show schedule**.
3. Check the table and the total credit hours.
4. Click **Download PDF**. You get the file `schedule-plan.pdf`.

If no section is chosen, the schedule is empty and **Download PDF** is disabled. If the PDF can't be created, a message tells you to try again; a broken file is never downloaded. The PDF is a planning document, not an official registration.

### 3.3 Reset History (FR-15)
This deletes **all** your completed courses and grades from the planner, and clears your GPA estimate.

1. **Menu → Reset History.** The page shows how many completed courses you have.
2. Click **Reset History**.
3. The system asks: "Delete all N completed courses and grades from your history?"
   - Click **Yes, delete my history** to delete them. You see "Your course history was reset. N records were deleted." and you get a notification.
   - Click **Cancel** to stop. You see "Reset cancelled. Nothing was deleted."

If your history is already empty, the button is disabled. The reset cannot be undone.

### 3.4 Notifications (FR-18)
**Menu → Notifications** (every role has this page).
- The table lists your notifications, newest first. Unread ones are in **bold**, and "Unread" shows how many there are.
- Click **Mark as read** on a notification once you have read it.
- Tick **Also send me notifications by email** and click **Save** to get emails too. Untick it to get in-app notifications only.

You get a notification when, for example:
- a new registration window is added that fits your earned credits
- your course history is reset

## 4. Administrator pages

### 4.1 Access Control (FR-19)
**Menu → Access Control** (System Administrator only).
- **Grant a permission:** choose a role and a permission (resource / action / scope), then click **Grant**.
- **Current mappings:** every role with its permissions. Click **Remove** to take a permission away.
- Invalid changes are refused with the reason, for example "already has the permission" or "Unknown role".
- The last permission that allows managing access can't be removed, so the administrators are never locked out.
- Every change is recorded in the audit log.

### 4.2 Terms & Registration Windows (FR-20)
**Menu → Terms** (System Administrator and Department Chair).
- **Term dates:** change a term's start date, end date and add/drop deadline, then click **Save**. The start must be before the end, the deadline must be inside the term, and terms must not overlap.
- **Registration windows:** the table lists every window. Click **Remove** to delete one.
- **Add a registration window:** choose the term, the opening and closing time, and the earned-credit range (leave the maximum empty for "no limit"). The window must open before it closes and close by the add/drop deadline. It must not overlap another window of the same term for the same students.
- When a window is added, **every student whose earned credits fit it gets a notification** (FR-18).
- Every change is recorded in the audit log.

## 5. Who can use what

| Page | Student | Advisor | Instructor | Chair | Admin |
|---|---|---|---|---|---|
| Sign in / Sign out | ✓ | ✓ | ✓ | ✓ | ✓ |
| Notifications | ✓ | ✓ | ✓ | ✓ | ✓ |
| My Registration | ✓ | | | | |
| Export Schedule | ✓ | | | | |
| Reset History | ✓ | | | | |
| Terms | | | | ✓ | ✓ |
| Access Control | | | | | ✓ |
