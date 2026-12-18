# Usability and Accessibility Test: Member 1 pages

Member 1 (Beshoy Nader, 202401658), Phase 5. Run on 2026-12-16.

**Pages:**
- FR-01 Course Offerings (`/courses`)
- FR-06 Section Details (`/sections/<id>`)
- FR-02 Prerequisite Check (`/prerequisites`)
- FR-05 GPA Estimate (`/gpa`)
- FR-16 Degree Progress (`/degree-progress`)

**Requirement:** SRS 2.2 says the UI must follow baseline WCAG accessibility guidelines. SRS 3.5.2 says it must work on desktop and mobile devices with a keyboard and a pointer. SRS GR-2 requires the planning notice on every page.

## Result: PASS, after 5 problems were found and fixed

| Method | Checks | Result |
|---|---|---|
| Automated, `tests/test_usability_member1.py` | 21 page states × 8 checks, colour contrast, tap size, and 4 tests for the fixes below | 185 passed |
| Browser at phone size (375 × 812) | No sideways scrolling, tap targets, text size | Passed after fix 2 |
| Keyboard only | Tab order, visible focus, search with Enter | Passed |

## What the automated test checks on every page state

The 21 page states include results, no match, invalid input, not found, empty semester, no history, no program and signed out.

| Check | WCAG |
|---|---|
| Page language is `en`, has a mobile viewport, and its title names the page | 3.1.1, 2.4.2 |
| Exactly one main heading (`<h1>`) | 1.3.1, 2.4.6 |
| Every form field has a visible label | 1.3.1, 3.3.2 |
| Every table has header cells | 1.3.1 |
| Links say where they go; repeated "Details" links have a full `aria-label` | 2.4.4 |
| Error messages use `role="alert"`; other messages use `role="status"` | 4.1.3 |
| The planning notice is shown | SRS GR-2 |
| Error pages say what to do next | 3.3.3 |
| 10 text and background colour pairs from `style.css` reach a contrast of at least 4.5:1 | 1.4.3 |
| Buttons and fields are at least 44 px high | 2.5.5 |

## Browser check at phone size (375 px wide)

| Page | Page width | Smallest button or field |
|---|---|---|
| `/courses`, results, keyword, invalid keyword | 375 px or less | 44 px |
| `/sections/101`, `/sections/105`, `/sections/999` | 375 px or less | 44 px |
| `/prerequisites`, with and without a result | **404 px before the fix**, 375 px after | 44 px |
| `/gpa` | 360 px | 44 px |
| `/degree-progress` | 360 px | 44 px |

The body text is 16 px on every page. Wide tables scroll inside their own box (`.table-wrap`), so the page itself does not scroll sideways.

## Keyboard check (`/courses?term_id=3`)

Pressing Tab moved the focus in reading order:

1. site name
2. 8 menu links
3. Sign out
4. Semester
5. Keyword
6. Search
7. the first Details link

Every element showed the browser's focus outline; `style.css` never removes it. Typing `data` in Keyword and pressing Enter showed CSAI201 and CSAI204, so the search works without a mouse.

## Problems found and fixed

| # | Problem | Who it affects | Fix | Test that keeps it fixed |
|---|---|---|---|---|
| 1 | "Section not found" and "could not be loaded" on Section Details had no main heading | Screen-reader users | Added `<h1>Section Details</h1>` (`courses/section_details.html`) | `test_page_has_exactly_one_main_heading` |
| 2 | On a phone, the Prerequisite Check page scrolled sideways. The course list was as wide as its longest name: 404 px on a 375 px screen | Phone users | `.field`, `.field select` and `.field input` get `max-width: 100%` (`style.css`) | `test_form_fields_never_get_wider_than_a_phone_screen` |
| 3 | The signed-in name in the top bar was dark text on dark blue: contrast 1.5:1, where at least 4.5:1 is needed. It shows on every page | Everyone, most of all users with low vision | `.nav-form` text is white, contrast 10:1 (`style.css`) | `test_signed_in_name_is_readable_on_the_blue_header` |
| 4 | The progress bar on Degree Progress had no name for screen readers | Screen-reader users | `aria-label="Degree progress: 63.6% complete"` (`degree/progress.html`) | `test_progress_bar_has_a_name_for_screen_readers` |
| 5 | Found in the Phase 5 screenshots: a link styled as a button ("Export audit as PDF", "Retry", "Sign in") added its padding to `min-height`, so it was 64 px high with the text at the top | Everyone | `.button` uses `box-sizing: border-box` and centres its text (`style.css`) | `test_link_buttons_are_44_px_in_total_with_centred_text` |

Fixes 3 and 5 are in shared styles, so they also improve the pages of the other members.

## Limits

- The checks use the sample data and Chrome (the Claude desktop browser pane). They were not repeated in Firefox or Safari.
- No real screen reader (NVDA, VoiceOver) was used. The structure it relies on (headings, labels, roles, `aria-label`) is checked instead.
- This is an expert check against WCAG, not a study with student users.

Run it again with:

```
python -m pytest tests/test_usability_member1.py -v
```
