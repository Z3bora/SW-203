# Screenshots: Member 1 features

Made by `python docs/phase5/screenshots/capture_member1.py` with Microsoft Edge (headless)
on the seed data. Student 1001 is Sara Ahmed; student 1003 (Nour Ali) has no grades and no program.

| Image | Requirement | What it shows | Address | User | Size |
|---|---|---|---|---|---|
| [01_FR-01_choose_semester.png](01_FR-01_choose_semester.png) | FR-01 | Course search before a semester is chosen | `/courses` | not signed in | desktop 1280 px |
| [02_FR-01_semester_results.png](02_FR-01_semester_results.png) | FR-01 | All courses offered in Fall 2026 | `/courses?term_id=3` | not signed in | desktop 1280 px |
| [03_FR-01_keyword_search.png](03_FR-01_keyword_search.png) | FR-01 | Search by keyword "data" (code or name) | `/courses?term_id=3&keyword=data` | not signed in | desktop 1280 px |
| [04_FR-01_no_match.png](04_FR-01_no_match.png) | FR-01 | No course matches the keyword | `/courses?term_id=3&keyword=xyz` | not signed in | desktop 1280 px |
| [05_FR-01_invalid_keyword.png](05_FR-01_invalid_keyword.png) | FR-01 | Invalid keyword: a message, and the list stays unchanged as FR-01 requires (400) | `/courses?term_id=3&keyword=%40%40` | not signed in | desktop 1280 px |
| [06_FR-01_no_offerings.png](06_FR-01_no_offerings.png) | FR-01 | A semester with no offerings recorded | `/courses?term_id=5` | not signed in | desktop 1280 px |
| [07_FR-06_section_details.png](07_FR-06_section_details.png) | FR-06 | Section details: meetings, capacity, status | `/sections/101` | not signed in | desktop 1280 px |
| [08_FR-06_capacity_not_recorded.png](08_FR-06_capacity_not_recorded.png) | FR-06 | Missing capacity shown as "not available" (GR-1) | `/sections/105` | not signed in | desktop 1280 px |
| [09_FR-06_section_not_found.png](09_FR-06_section_not_found.png) | FR-06 | A section that does not exist (404) | `/sections/999` | not signed in | desktop 1280 px |
| [10_FR-02_choose_course.png](10_FR-02_choose_course.png) | FR-02 | Prerequisite check before a course is chosen | `/prerequisites` | student 1001 | desktop 1280 px |
| [11_FR-02_satisfied.png](11_FR-02_satisfied.png) | FR-02 | Prerequisites satisfied (CSAI201) | `/prerequisites?course=CSAI201` | student 1001 | desktop 1280 px |
| [12_FR-02_not_satisfied.png](12_FR-02_not_satisfied.png) | FR-02 | Not satisfied, with the unmet prerequisite (CSAI202) | `/prerequisites?course=CSAI202` | student 1001 | desktop 1280 px |
| [13_FR-02_cannot_be_determined.png](13_FR-02_cannot_be_determined.png) | FR-02 | Cannot be determined, with a data notice (GR-2) | `/prerequisites?course=CSAI102` | student 1003 | desktop 1280 px |
| [14_FR-05_gpa_estimate.png](14_FR-05_gpa_estimate.png) | FR-05 | Estimated GPA from the academic history | `/gpa` | student 1001 | desktop 1280 px |
| [15_FR-05_no_history.png](15_FR-05_no_history.png) | FR-05 | A student with no recorded grades | `/gpa` | student 1003 | desktop 1280 px |
| [16_FR-05_sign_in_required.png](16_FR-05_sign_in_required.png) | FR-05 | Signed out: the page asks to sign in (401) | `/gpa` | not signed in | desktop 1280 px |
| [17_FR-16_degree_progress.png](17_FR-16_degree_progress.png) | FR-16 | Degree progress: groups, statuses, percent, available now | `/degree-progress` | student 1001 | desktop 1280 px |
| [18_FR-16_audit_pdf_page1.png](18_FR-16_audit_pdf_page1.png) | FR-16 | The exported degree audit PDF | `/degree-progress/pdf` | student 1001 | PDF page |
| [19_FR-16_no_program.png](19_FR-16_no_program.png) | FR-16 | No program recorded: the advisor's contact is shown | `/degree-progress` | student 1003 | desktop 1280 px |
| [20_FR-16_sign_in_required.png](20_FR-16_sign_in_required.png) | FR-16 | Signed out: the page asks to sign in (401) | `/degree-progress` | not signed in | desktop 1280 px |
| [21_phone_course_search.png](21_phone_course_search.png) | FR-01 | Course search on a phone (375 px) | `/courses?term_id=3&keyword=data` | not signed in | phone 375 px |
| [22_phone_prerequisites.png](22_phone_prerequisites.png) | FR-02 | Prerequisite check on a phone (375 px) | `/prerequisites?course=CSAI202` | student 1001 | phone 375 px |
| [23_phone_degree_progress.png](23_phone_degree_progress.png) | FR-16 | Degree progress on a phone (375 px) | `/degree-progress` | student 1001 | phone 375 px |
| [24_tests_member1_passing.png](24_tests_member1_passing.png) | Tests | Member 1's 12 test files passing | `python -m pytest ...` | - | terminal |
