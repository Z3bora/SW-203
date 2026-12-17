"""Capture the Phase 5 screenshots of Member 1's features (FR-01, FR-02, FR-05, FR-06, FR-16).

What it does:
1. Starts the app on 127.0.0.1 with a temporary copy of the seed data (src/data is not changed).
2. Starts Microsoft Edge without a window and drives it over the DevTools protocol, so no web
   driver has to be downloaded. Pages are captured full length at 1280 px, and some at 375 px
   (phone size).
3. Signs in with the sample accounts of src/data/README.md when a page needs a student.
4. Renders the FR-16 PDF export and a run of Member 1's tests as images too.
5. Writes the images and an index (README.md) to docs/phase5/screenshots/member1/.

Run it from the project folder (Windows, Edge installed):
    python docs/phase5/screenshots/capture_member1.py
Set EDGE_PATH if Edge is installed somewhere else.
"""
import base64
import html
import json
import logging
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import fitz  # PyMuPDF, renders the exported PDF as an image
import websocket  # websocket-client, comes with selenium

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SEED_DIR = os.path.join(ROOT_DIR, "src", "data")
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "member1")
EDGE_PATH = os.environ.get(
    "EDGE_PATH", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
DESKTOP = (1280, 800, 1, False)  # width, height, pixel ratio, mobile
PHONE = (375, 812, 2, True)
LOAD_TIMEOUT = 15
MEMBER1_TESTS = (
    "tests/test_app.py", "tests/test_seed_data.py", "tests/test_course_model.py",
    "tests/test_course_controller.py", "tests/test_section_details.py",
    "tests/test_prerequisite_service.py", "tests/test_prerequisite_controller.py",
    "tests/test_gpa.py", "tests/test_degree_audit.py", "tests/test_degree_audit_controller.py",
    "tests/test_nfr01_course_search.py", "tests/test_usability_member1.py",
)

sys.path.insert(0, os.path.join(ROOT_DIR, "src"))


@dataclass(frozen=True)
class Shot:
    file: str
    requirement: str
    shows: str
    student: Optional[int]  # None = not signed in
    url: str
    size: tuple = DESKTOP


SHOTS = [
    Shot("01_FR-01_choose_semester.png", "FR-01", "Course search before a semester is chosen", None, "/courses"),
    Shot("02_FR-01_semester_results.png", "FR-01", "All courses offered in Fall 2026", None, "/courses?term_id=3"),
    Shot("03_FR-01_keyword_search.png", "FR-01", "Search by keyword \"data\" (code or name)", None,
         "/courses?term_id=3&keyword=data"),
    Shot("04_FR-01_no_match.png", "FR-01", "No course matches the keyword", None, "/courses?term_id=3&keyword=xyz"),
    Shot("05_FR-01_invalid_keyword.png", "FR-01", "Invalid keyword: a message, and the list stays unchanged as FR-01 requires (400)",
         None, "/courses?term_id=3&keyword=%40%40"),
    Shot("06_FR-01_no_offerings.png", "FR-01", "A semester with no offerings recorded", None, "/courses?term_id=5"),
    Shot("07_FR-06_section_details.png", "FR-06", "Section details: meetings, capacity, status", None,
         "/sections/101"),
    Shot("08_FR-06_capacity_not_recorded.png", "FR-06", "Missing capacity shown as \"not available\" (GR-1)",
         None, "/sections/105"),
    Shot("09_FR-06_section_not_found.png", "FR-06", "A section that does not exist (404)", None, "/sections/999"),
    Shot("10_FR-02_choose_course.png", "FR-02", "Prerequisite check before a course is chosen", 1001,
         "/prerequisites"),
    Shot("11_FR-02_satisfied.png", "FR-02", "Prerequisites satisfied (CSAI201)", 1001, "/prerequisites?course=CSAI201"),
    Shot("12_FR-02_not_satisfied.png", "FR-02", "Not satisfied, with the unmet prerequisite (CSAI202)", 1001,
         "/prerequisites?course=CSAI202"),
    Shot("13_FR-02_cannot_be_determined.png", "FR-02", "Cannot be determined, with a data notice (GR-2)", 1003,
         "/prerequisites?course=CSAI102"),
    Shot("14_FR-05_gpa_estimate.png", "FR-05", "Estimated GPA from the academic history", 1001, "/gpa"),
    Shot("15_FR-05_no_history.png", "FR-05", "A student with no recorded grades", 1003, "/gpa"),
    Shot("16_FR-05_sign_in_required.png", "FR-05", "Signed out: the page asks to sign in (401)", None, "/gpa"),
    Shot("17_FR-16_degree_progress.png", "FR-16", "Degree progress: groups, statuses, percent, available now",
         1001, "/degree-progress"),
    Shot("19_FR-16_no_program.png", "FR-16", "No program recorded: the advisor's contact is shown", 1003,
         "/degree-progress"),
    Shot("20_FR-16_sign_in_required.png", "FR-16", "Signed out: the page asks to sign in (401)", None,
         "/degree-progress"),
    Shot("21_phone_course_search.png", "FR-01", "Course search on a phone (375 px)", None,
         "/courses?term_id=3&keyword=data", PHONE),
    Shot("22_phone_prerequisites.png", "FR-02", "Prerequisite check on a phone (375 px)", 1001,
         "/prerequisites?course=CSAI202", PHONE),
    Shot("23_phone_degree_progress.png", "FR-16", "Degree progress on a phone (375 px)", 1001,
         "/degree-progress", PHONE),
]
PDF_FILE = "18_FR-16_audit_pdf_page{}.png"
TESTS_FILE = "24_tests_member1_passing.png"


class Edge:
    """A headless Edge page driven over the Chrome DevTools Protocol."""

    def __init__(self, profile_dir: str) -> None:
        self.process = subprocess.Popen([
            EDGE_PATH, "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + profile_dir,
            "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--hide-scrollbars",
            "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port = self._wait_for_port(profile_dir)
        with urllib.request.urlopen("http://127.0.0.1:{}/json/list".format(port)) as response:
            targets = json.loads(response.read().decode("utf-8"))
        page = next(target for target in targets if target["type"] == "page")
        self.socket = websocket.create_connection(page["webSocketDebuggerUrl"], suppress_origin=True)
        self.next_id = 0
        self.events: List[Dict[str, Any]] = []
        self.call("Page.enable")
        self.call("Network.enable")

    @staticmethod
    def _wait_for_port(profile_dir: str) -> int:
        port_file = os.path.join(profile_dir, "DevToolsActivePort")
        deadline = time.time() + LOAD_TIMEOUT
        while time.time() < deadline:
            if os.path.exists(port_file):
                with open(port_file, encoding="utf-8") as handle:
                    first_line = handle.readline().strip()
                if first_line:
                    return int(first_line)
            time.sleep(0.1)
        raise RuntimeError("Edge did not start; set EDGE_PATH to msedge.exe")

    def call(self, method: str, **params: Any) -> Dict[str, Any]:
        self.next_id += 1
        request_id = self.next_id
        self.socket.send(json.dumps({"id": request_id, "method": method, "params": params}))
        while True:
            message = json.loads(self.socket.recv())
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError(method + ": " + str(message["error"]))
                return message.get("result", {})
            self.events.append(message)

    def _wait_for_load(self) -> None:
        deadline = time.time() + LOAD_TIMEOUT
        while not any(event.get("method") == "Page.loadEventFired" for event in self.events):
            if time.time() > deadline:
                raise RuntimeError("page did not load")
            self.socket.settimeout(max(deadline - time.time(), 0.1))
            self.events.append(json.loads(self.socket.recv()))
        self.socket.settimeout(None)
        self.events.clear()
        time.sleep(0.2)  # let fonts and layout settle

    def open(self, url: str) -> None:
        self.events.clear()
        self.call("Page.navigate", url=url)
        self._wait_for_load()

    def run_and_wait(self, script: str) -> None:
        """Run a script that loads a new page (a form submit) and wait for that page."""
        self.events.clear()
        self.call("Runtime.evaluate", expression=script)
        self._wait_for_load()

    def set_size(self, size: tuple) -> None:
        width, height, ratio, mobile = size
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height,
                  deviceScaleFactor=ratio, mobile=mobile)

    def save_full_page(self, path: str, width: int) -> None:
        height = self.call("Page.getLayoutMetrics")["cssContentSize"]["height"]
        clip = {"x": 0, "y": 0, "width": width, "height": math.ceil(height), "scale": 1}
        image = self.call("Page.captureScreenshot", format="png", captureBeyondViewport=True, clip=clip)
        with open(path, "wb") as handle:
            handle.write(base64.b64decode(image["data"]))

    def cookie_header(self, base_url: str) -> str:
        cookies = self.call("Network.getCookies", urls=[base_url])["cookies"]
        return "; ".join(cookie["name"] + "=" + cookie["value"] for cookie in cookies)

    def close(self) -> None:
        self.socket.close()
        self.process.terminate()
        self.process.wait(timeout=LOAD_TIMEOUT)


def sign_in_as(edge: Edge, base_url: str, student: Optional[int]) -> None:
    edge.call("Network.clearBrowserCookies")
    if student is None:
        return
    edge.open(base_url + "/login")
    email = "student{}@planner.test".format(student)
    password = "Student-{}".format(student)  # sample account, src/data/README.md
    edge.run_and_wait(
        "const f = document.getElementById('email');"
        "f.value = {}; document.getElementById('password').value = {}; f.form.submit();".format(
            json.dumps(email), json.dumps(password)))


def capture_pages(edge: Edge, base_url: str) -> None:
    student: Any = "nobody yet"
    for shot in SHOTS:
        if shot.student != student:
            student = shot.student
            sign_in_as(edge, base_url, student)
        edge.set_size(shot.size)
        edge.open(base_url + shot.url)
        edge.save_full_page(os.path.join(OUT_DIR, shot.file), shot.size[0])
        sys.stdout.write("saved " + shot.file + "\n")


def capture_pdf(edge: Edge, base_url: str, scratch_dir: str) -> List[str]:
    """Download the FR-16 PDF as student 1001 and save each page as an image."""
    sign_in_as(edge, base_url, 1001)
    request = urllib.request.Request(base_url + "/degree-progress/pdf",
                                     headers={"Cookie": edge.cookie_header(base_url)})
    with urllib.request.urlopen(request) as response:  # the local test server only
        pdf_path = os.path.join(scratch_dir, "degree-audit.pdf")
        with open(pdf_path, "wb") as handle:
            handle.write(response.read())
    saved = []
    with fitz.open(pdf_path) as document:
        for number, page in enumerate(document, start=1):
            name = PDF_FILE.format(number)
            page.get_pixmap(matrix=fitz.Matrix(2, 2)).save(os.path.join(OUT_DIR, name))
            saved.append(name)
            sys.stdout.write("saved " + name + "\n")
    return saved


def capture_test_run(edge: Edge, scratch_dir: str) -> None:
    """Run Member 1's tests and save the terminal output as an image."""
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--color=no", *MEMBER1_TESTS]
    wide_terminal = dict(os.environ, COLUMNS="110")  # pytest wraps its lines at 80 by default
    run = subprocess.run(command, cwd=ROOT_DIR, capture_output=True, text=True, env=wide_terminal)
    shown = "> python -m pytest " + " ".join(MEMBER1_TESTS) + "\n\n" + run.stdout
    page = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
        "body{margin:0;background:#0c0c0c;color:#e6e6e6;font:14px/1.45 Consolas,monospace}"
        "pre{margin:0;padding:20px;white-space:pre-wrap}</style></head><body><pre>"
        + html.escape(shown) + "</pre></body></html>")
    page_path = os.path.join(scratch_dir, "tests.html")
    with open(page_path, "w", encoding="utf-8") as handle:
        handle.write(page)
    edge.set_size((1200, 600, 1, False))
    edge.open("file:///" + page_path.replace("\\", "/"))
    edge.save_full_page(os.path.join(OUT_DIR, TESTS_FILE), 1200)
    sys.stdout.write("saved " + TESTS_FILE + " (pytest exit code " + str(run.returncode) + ")\n")


def write_index(pdf_files: List[str]) -> None:
    rows = []
    for shot in SHOTS:
        who = "not signed in" if shot.student is None else "student " + str(shot.student)
        size = "phone 375 px" if shot.size == PHONE else "desktop 1280 px"
        rows.append((shot.file, shot.requirement, shot.shows, "`" + shot.url + "`", who, size))
    for name in pdf_files:
        rows.append((name, "FR-16", "The exported degree audit PDF", "`/degree-progress/pdf`",
                     "student 1001", "PDF page"))
    rows.append((TESTS_FILE, "Tests", "Member 1's 12 test files passing", "`python -m pytest ...`",
                 "-", "terminal"))
    rows.sort(key=lambda row: row[0])

    lines = [
        "# Screenshots: Member 1 features",
        "",
        "Made by `python docs/phase5/screenshots/capture_member1.py` with Microsoft Edge (headless)",
        "on the seed data. Student 1001 is Sara Ahmed; student 1003 (Nour Ali) has no grades and no program.",
        "",
        "| Image | Requirement | What it shows | Address | User | Size |",
        "|---|---|---|---|---|---|",
    ]
    for image, requirement, shows, url, who, size in rows:
        lines.append("| [{0}]({0}) | {1} | {2} | {3} | {4} | {5} |".format(
            image, requirement, shows, url, who, size))
    with open(os.path.join(OUT_DIR, "README.md"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main() -> int:
    from werkzeug.serving import make_server

    from app import create_app

    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # no log line per request
    os.makedirs(OUT_DIR, exist_ok=True)
    scratch_dir = tempfile.mkdtemp(prefix="member1_shots_")
    data_dir = os.path.join(scratch_dir, "data")
    shutil.copytree(SEED_DIR, data_dir, ignore=shutil.ignore_patterns(
        "audit_logs.csv", "draft_schedules.csv", "draft_schedule_items.csv"))
    server = make_server("127.0.0.1", 0, create_app({"DATA_DIR": data_dir, "DEMO_STUDENT_ID": None}))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = "http://127.0.0.1:" + str(server.server_port)
    edge = Edge(os.path.join(scratch_dir, "edge-profile"))
    try:
        capture_pages(edge, base_url)
        pdf_files = capture_pdf(edge, base_url, scratch_dir)
        capture_test_run(edge, scratch_dir)
    finally:
        edge.close()
        server.shutdown()
        shutil.rmtree(scratch_dir, ignore_errors=True)
    write_index(pdf_files)
    sys.stdout.write("Screenshots written to " + OUT_DIR + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
