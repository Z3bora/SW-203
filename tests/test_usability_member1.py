"""Usability and accessibility checks for Member 1's pages (Phase 5, SRS 2.2 "baseline WCAG").

Every page state of FR-01, FR-02, FR-05, FR-06 and FR-16 is opened and checked for:
- a language, a mobile viewport and a page-specific title       (WCAG 3.1.1, 2.4.2; responsive)
- exactly one main heading                                       (WCAG 1.3.1, 2.4.6)
- a visible label for every form field                           (WCAG 1.3.1, 3.3.2)
- header cells in every table                                    (WCAG 1.3.1)
- link text that says where the link goes                        (WCAG 2.4.4)
- messages that screen readers announce: errors use role=alert   (WCAG 4.1.3)
- the planning notice on every page                              (SRS GR-2)
The text colours of style.css are checked for a contrast of at least 4.5:1 (WCAG 1.4.3).
Layout on a phone, keyboard use and tasks are checked by hand; see
docs/phase5/evidence/Usability_Member1.md.
"""
import os
import shutil
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED_DIR = os.path.join(ROOT_DIR, "src", "data")
CSS_FILE = os.path.join(ROOT_DIR, "src", "views", "static", "css", "style.css")
FIELD_TAGS = ("input", "select", "textarea")
NOT_LABELLED_INPUTS = ("hidden", "submit", "button")
VAGUE_LINK_TEXT = ("click here", "here", "link", "more", "details")

# (state, student who is signed in or None, address, expected HTTP status)
PAGES = [
    ("offerings: choose a semester", None, "/courses", 200),
    ("offerings: results", None, "/courses?term_id=3", 200),
    ("offerings: keyword results", None, "/courses?term_id=3&keyword=data", 200),
    ("offerings: no match", None, "/courses?term_id=3&keyword=xyz", 200),
    ("offerings: invalid keyword", None, "/courses?term_id=3&keyword=%40%40", 400),
    ("offerings: invalid semester", None, "/courses?term_id=99", 400),
    ("offerings: empty semester", None, "/courses?term_id=5", 200),
    ("section: details", None, "/sections/101", 200),
    ("section: capacity not recorded", None, "/sections/105", 200),
    ("section: not found", None, "/sections/999", 404),
    ("prerequisites: choose a course", 1001, "/prerequisites", 200),
    ("prerequisites: satisfied", 1001, "/prerequisites?course=CSAI201", 200),
    ("prerequisites: not satisfied", 1001, "/prerequisites?course=CSAI202", 200),
    ("prerequisites: cannot be determined", 1003, "/prerequisites?course=CSAI102", 200),
    ("prerequisites: invalid code", 1001, "/prerequisites?course=abc", 400),
    ("prerequisites: unknown course", 1001, "/prerequisites?course=CSAI999", 404),
    ("gpa: estimate", 1001, "/gpa", 200),
    ("gpa: no history", 1003, "/gpa", 200),
    ("gpa: signed out", None, "/gpa", 401),
    ("degree: audit", 1001, "/degree-progress", 200),
    ("degree: no program", 1003, "/degree-progress", 200),
]

# (foreground, background, where it is used in style.css)
COLOUR_PAIRS = [
    ("#1b2233", "#f6f7fb", "body text"),
    ("#1b2233", "#ffffff", "table text"),
    ("#ffffff", "#1f3a8a", "header links and buttons"),
    ("#5b6478", "#f6f7fb", ".hint and .course-credits"),
    ("#5b6478", "#ffffff", ".hint inside a white area"),
    ("#8a1111", "#fde2e2", ".message-error and .status-not-satisfied"),
    ("#1b2233", "#e7ecff", ".message-info"),
    ("#1b2233", "#fff4d6", ".message-notice and .planning-notice"),
    ("#0b5e3a", "#e2f4ea", ".status-satisfied"),
    ("#6b4a00", "#fff4d6", ".status-cannot-be-determined"),
]


class PageStructure(HTMLParser):
    """Collects the parts of a page that the checks need."""

    def __init__(self) -> None:
        super().__init__()
        self.html_lang: Optional[str] = None
        self.viewport: Optional[str] = None
        self.title = ""
        self.h1_count = 0
        self.label_targets: List[str] = []
        self.fields: List[Dict[str, str]] = []
        self.tables = 0
        self.header_cells = 0
        self.links: List[Tuple[str, str]] = []  # (text, aria-label)
        self.messages: List[Dict[str, str]] = []
        self._in_title = False
        self._link: Optional[Dict[str, str]] = None
        self._link_text: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        found = {name: value or "" for name, value in attrs}
        if tag == "html":
            self.html_lang = found.get("lang")
        elif tag == "meta" and found.get("name") == "viewport":
            self.viewport = found.get("content")
        elif tag == "title":
            self._in_title = True
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "label" and found.get("for"):
            self.label_targets.append(found["for"])
        elif tag in FIELD_TAGS and found.get("type", "") not in NOT_LABELLED_INPUTS:
            self.fields.append(found)
        elif tag == "table":
            self.tables += 1
        elif tag == "th":
            self.header_cells += 1
        elif tag == "a":
            self._link, self._link_text = found, []
        if "message" in found.get("class", "").split():
            self.messages.append(found)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "a" and self._link is not None:
            text = " ".join("".join(self._link_text).split())
            self.links.append((text, self._link.get("aria-label", "")))
            self._link = None

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._link is not None:
            self._link_text.append(data)


@pytest.fixture(scope="module")
def app(tmp_path_factory) -> Flask:
    data_dir = tmp_path_factory.mktemp("usability") / "data"
    shutil.copytree(SEED_DIR, str(data_dir), ignore=shutil.ignore_patterns(
        "audit_logs.csv", "draft_schedules.csv", "draft_schedule_items.csv"))
    return create_app({"TESTING": True, "DATA_DIR": str(data_dir), "DEMO_STUDENT_ID": None})


def client_for(app: Flask, student_id: Optional[int]) -> FlaskClient:
    client = app.test_client()
    if student_id is not None:
        password = "Student-" + str(student_id)  # sample accounts, src/data/README.md
        client.post("/login", data={"email": "student" + str(student_id) + "@planner.test",
                                    "password": password})
    return client


@pytest.fixture(scope="module")
def pages(app: Flask) -> Dict[str, Tuple[int, str, PageStructure]]:
    clients = {student: client_for(app, student) for student in (None, 1001, 1003)}
    opened = {}
    for state, student, url, _ in PAGES:
        response = clients[student].get(url)
        html = response.get_data(as_text=True)
        structure = PageStructure()
        structure.feed(html)
        opened[state] = (response.status_code, html, structure)
    return opened


STATES = [state for state, _, _, _ in PAGES]
EXPECTED_STATUS = {state: status for state, _, _, status in PAGES}


@pytest.mark.parametrize("state", STATES)
def test_page_opens_with_the_expected_status(pages, state: str) -> None:
    assert pages[state][0] == EXPECTED_STATUS[state]


@pytest.mark.parametrize("state", STATES)
def test_page_has_language_viewport_and_specific_title(pages, state: str) -> None:
    page = pages[state][2]

    assert page.html_lang == "en"
    assert "width=device-width" in (page.viewport or "")
    assert page.title.strip().endswith("- Academic Planner")  # "<page> - Academic Planner"


@pytest.mark.parametrize("state", STATES)
def test_page_has_exactly_one_main_heading(pages, state: str) -> None:
    assert pages[state][2].h1_count == 1


@pytest.mark.parametrize("state", STATES)
def test_every_form_field_has_a_label(pages, state: str) -> None:
    page = pages[state][2]
    unlabelled = [field for field in page.fields
                  if field.get("id") not in page.label_targets and not field.get("aria-label")]

    assert unlabelled == []


@pytest.mark.parametrize("state", STATES)
def test_every_table_has_header_cells(pages, state: str) -> None:
    page = pages[state][2]

    assert page.tables == 0 or page.header_cells >= page.tables


@pytest.mark.parametrize("state", STATES)
def test_links_say_where_they_go(pages, state: str) -> None:
    vague = [(text, label) for text, label in pages[state][2].links
             if not (text or label) or (text.lower() in VAGUE_LINK_TEXT and not label)]

    assert vague == []


@pytest.mark.parametrize("state", STATES)
def test_messages_are_announced_to_screen_readers(pages, state: str) -> None:
    for message in pages[state][2].messages:
        classes = message.get("class", "").split()
        if "message-error" in classes:
            assert message.get("role") == "alert", message
        else:
            assert message.get("role") in ("status", "note", "alert"), message


@pytest.mark.parametrize("state", STATES)
def test_every_page_shows_the_planning_notice(pages, state: str) -> None:
    assert "planning artifacts, not official registrations" in pages[state][1]


def test_error_pages_explain_what_to_do(pages) -> None:
    assert "letters, numbers, spaces and hyphens" in pages["offerings: invalid keyword"][1]
    assert "Return to the course offerings" in pages["section: not found"][1]
    assert "Sign in" in pages["gpa: signed out"][1]


def contrast(foreground: str, background: str) -> float:
    def luminance(colour: str) -> float:
        channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize("foreground, background, where", COLOUR_PAIRS)
def test_text_colours_have_enough_contrast(foreground: str, background: str, where: str) -> None:
    css = open(CSS_FILE, encoding="utf-8").read().lower()

    assert foreground in css and background in css, where  # the pair is still used
    assert contrast(foreground, background) >= 4.5, where


def test_contrast_formula_matches_known_values() -> None:
    assert round(contrast("#000000", "#ffffff"), 1) == 21.0
    assert round(contrast("#777777", "#ffffff"), 2) == 4.48


def test_buttons_and_fields_are_large_enough_to_tap() -> None:
    css = open(CSS_FILE, encoding="utf-8").read()

    assert css.count("min-height: 44px") >= 2  # .button and .field select/input (WCAG 2.5.5)


def css_rule(selector: str) -> str:
    css = open(CSS_FILE, encoding="utf-8").read()
    start = css.index(selector + " {")
    return css[start:css.index("}", start)]


def test_signed_in_name_is_readable_on_the_blue_header() -> None:
    # Found in this usability check: the name was #1b2233 on #1f3a8a (contrast 1.5:1).
    assert "color: #ffffff" in css_rule(".nav-form")


def test_form_fields_never_get_wider_than_a_phone_screen() -> None:
    # Found in this usability check: a long course name made /prerequisites 404px wide at 375px.
    assert "max-width: 100%" in css_rule(".field")
    assert "max-width: 100%" in css_rule(".field select,\n.field input")


def test_progress_bar_has_a_name_for_screen_readers(pages) -> None:
    # Found in this usability check: the <progress> bar on /degree-progress had no name.
    assert 'aria-label="Degree progress: 63.6% complete"' in pages["degree: audit"][1]


def test_link_buttons_are_44_px_in_total_with_centred_text() -> None:
    # Found in the Phase 5 screenshots: an <a class="button"> added its padding to min-height
    # (64 px high, text at the top), e.g. "Export audit as PDF" and "Retry".
    rule = css_rule(".button")
    assert "box-sizing: border-box" in rule
    assert "align-items: center" in rule
