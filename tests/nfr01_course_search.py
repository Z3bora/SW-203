"""NFR-01 Course Search Performance: 100 timed course searches (SRS section 3.4).

Requirement: at least 95 of 100 valid course searches show the correct result, or the
"no match" / "not recorded" message, within 2.0 seconds.

How the test follows the SRS test method:
- Dataset: the seed data plus generated courses and sections, so the search runs on a realistic
  catalog size (about 300 courses and 1,000 sections), not only the 12 seed courses. The data
  is generated with a fixed random seed, so every run uses the same dataset.
- 100 queries: exact code, partial code, name words, two-word names, semester only, mixed case
  and spaces, no match, and semesters with no offerings.
- One warm-up request, then the 100 requests one after another, with no other load.
- Timing script: time.perf_counter() from sending the request until the whole page is received.
- A request passes when it takes 2.0 seconds or less AND the page is correct. Correctness is
  checked against an independent reading of the CSV files, not against the app's own code.

Run it (writes the evidence to docs/phase5/evidence/):
    python tests/nfr01_course_search.py

tests/test_nfr01_course_search.py runs the same 100 queries in the automated test suite.
"""
import csv
import logging
import os
import platform
import random
import shutil
import statistics
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from importlib import metadata
from typing import Callable, Dict, List, Optional, Set, Tuple
from urllib.parse import urlencode

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
SEED_DIR = os.path.join(SRC_DIR, "data")
EVIDENCE_DIR = os.path.join(ROOT_DIR, "docs", "phase5", "evidence")

LIMIT_MS = 2000.0
REQUIRED_PASSES = 95
RANDOM_SEED = 203
TARGET_COURSES = 300
OFFERED_TERMS = (3, 4)
EMPTY_TERMS = (1, 2, 5)  # terms with no sections in the seed data

DEPARTMENTS = ("CSAI", "MATH", "PHYS", "ENGL", "CHEM", "BIOL", "ECON", "STAT", "DSAI", "NANO")
PREFIXES = ("Introduction to", "Foundations of", "Advanced", "Applied", "Topics in", "Principles of")
TOPICS = (
    "Data", "Systems", "Networks", "Statistics", "Algebra", "Mechanics", "Writing", "Chemistry",
    "Genetics", "Markets", "Learning", "Vision", "Security", "Databases", "Graphics",
    "Optimization", "Signals", "Robotics", "Ethics", "Design",
)
DAY_PAIRS = (("SUN", "TUE"), ("MON", "WED"), ("TUE", "THU"))
START_TIMES = ("08:30", "10:00", "11:30", "13:00", "14:30", "16:00")
NO_MATCH_WORDS = (
    "zzz", "qqq", "xyz", "nomatch", "QWE9", "Z900", "kkkk", "Basket Weaving", "Astrology",
    "Cooking", "Poetry 999", "jjj-jjj", "Underwater", "ZZ100", "Dance", "Knitting", "vvv",
    "Opera", "Origami", "Yoga",
)

sys.path.insert(0, SRC_DIR)


@dataclass(frozen=True)
class Query:
    category: str
    term_id: int
    keyword: str

    @property
    def url(self) -> str:
        params = {"term_id": str(self.term_id)}
        if self.keyword:
            params["keyword"] = self.keyword
        return "/courses?" + urlencode(params)


@dataclass(frozen=True)
class Result:
    number: int
    query: Query
    millis: float
    correct: bool
    detail: str

    @property
    def passed(self) -> bool:
        return self.correct and self.millis <= LIMIT_MS


# ----- dataset -----


def build_dataset(parent_dir: str) -> str:
    """Copy the seed data and add generated courses, sections and meeting times."""
    data_dir = os.path.join(parent_dir, "nfr01_data")
    shutil.copytree(SEED_DIR, data_dir, ignore=shutil.ignore_patterns(
        "audit_logs.csv", "draft_schedules.csv", "draft_schedule_items.csv"))
    rng = random.Random(RANDOM_SEED)

    courses = _read(data_dir, "courses.csv")
    codes = {row["code"] for row in courses}
    next_id = max(int(row["course_id"]) for row in courses) + 1
    generated: List[Dict[str, str]] = []
    while len(courses) + len(generated) < TARGET_COURSES:
        code = rng.choice(DEPARTMENTS) + str(rng.randint(100, 499))
        if code in codes:
            continue
        codes.add(code)
        name = rng.choice(PREFIXES) + " " + rng.choice(TOPICS)
        generated.append({"course_id": str(next_id), "code": code, "name": name,
                          "credit_hours": str(rng.choice((2, 3, 3, 3, 4)))})
        next_id += 1

    sections = _read(data_dir, "sections.csv")
    meetings = _read(data_dir, "meeting_times.csv")
    section_id, meeting_id = 1000, 10000
    for term_id in OFFERED_TERMS:
        for course in generated:
            if rng.random() > 0.8:
                continue  # about 20% of courses are not offered in a term
            for number in range(1, rng.randint(1, 3) + 1):
                capacity = rng.randint(30, 120)
                status = rng.choices(("OPEN", "FULL", "CANCELLED"), weights=(80, 15, 5))[0]
                enrolled = capacity if status == "FULL" else rng.randint(0, capacity - 1)
                sections.append({
                    "section_id": str(section_id), "course_id": course["course_id"],
                    "term_id": str(term_id), "section_number": str(number),
                    "max_capacity": str(capacity), "enrolled_count": str(enrolled), "status": status,
                })
                start = rng.choice(START_TIMES)
                end = _add_minutes(start, 90)
                for day in rng.choice(DAY_PAIRS):
                    meetings.append({"meeting_id": str(meeting_id), "section_id": str(section_id),
                                     "day_of_week": day, "start_time": start, "end_time": end})
                    meeting_id += 1
                section_id += 1

    _write(data_dir, "courses.csv", courses + generated)
    _write(data_dir, "sections.csv", sections)
    _write(data_dir, "meeting_times.csv", meetings)
    return data_dir


def _add_minutes(clock: str, minutes: int) -> str:
    hours, mins = (int(part) for part in clock.split(":"))
    total = hours * 60 + mins + minutes
    return "{:02d}:{:02d}".format(total // 60, total % 60)


def _read(data_dir: str, file_name: str) -> List[Dict[str, str]]:
    with open(os.path.join(data_dir, file_name), newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _write(data_dir: str, file_name: str, rows: List[Dict[str, str]]) -> None:
    with open(os.path.join(data_dir, file_name), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


# ----- the expected answer, read straight from the CSV files -----


class ExpectedResults:
    """An independent oracle: which courses a search should show, from the raw CSV rows."""

    def __init__(self, data_dir: str) -> None:
        courses = {row["course_id"]: row for row in _read(data_dir, "courses.csv")}
        self._offered: Dict[int, List[Dict[str, str]]] = {}
        seen: Set[Tuple[int, str]] = set()
        for row in _read(data_dir, "sections.csv"):
            key = (int(row["term_id"]), row["course_id"])
            if row["status"] == "CANCELLED" or key in seen:
                continue
            seen.add(key)
            self._offered.setdefault(key[0], []).append(courses[row["course_id"]])

    def codes(self, term_id: int, keyword: str) -> Optional[List[str]]:
        """Expected course codes, or None when the term has no offerings at all."""
        offered = self._offered.get(term_id)
        if not offered:
            return None
        needle = " ".join(keyword.split()).lower()
        return sorted(row["code"] for row in offered
                      if needle in row["code"].lower() or needle in row["name"].lower())

    def offered_codes(self, term_id: int) -> List[str]:
        return sorted(row["code"] for row in self._offered.get(term_id, []))


def check_page(status: int, page: str, expected: Optional[List[str]]) -> Tuple[bool, str]:
    if status != 200:
        return False, "HTTP " + str(status)
    if expected is None:
        ok = "No course offerings are recorded for" in page
        return ok, "not-recorded message" if ok else "missing not-recorded message"
    if not expected:
        ok = "No matching courses for" in page
        return ok, "no-match message" if ok else "missing no-match message"
    shown = page.count('<section class="course">')
    missing = [code for code in expected if "<h2>" + code + " - " not in page]
    if shown != len(expected) or missing:
        return False, "shown {} of {} expected courses".format(shown, len(expected))
    return True, "{} courses".format(shown)


# ----- the 100 queries -----


def build_queries(data_dir: str) -> List[Query]:
    rng = random.Random(RANDOM_SEED)
    oracle = ExpectedResults(data_dir)
    queries: List[Query] = []
    for term_id in OFFERED_TERMS:
        offered = oracle.offered_codes(term_id)
        queries += [Query("exact code", term_id, code) for code in rng.sample(offered, 10)]
        partial = sorted({code[:5] for code in offered})
        queries += [Query("partial code", term_id, rng.choice((p, p.lower())))
                    for p in rng.sample(partial, 7)]
        queries += [Query("name word", term_id, rng.choice((t, t.lower(), t.upper())))
                    for t in rng.sample(TOPICS, 10)]
        queries += [Query("two-word name", term_id, rng.choice(PREFIXES[2:]) + " " + rng.choice(TOPICS))
                    for _ in range(5)]
        queries += [Query("semester only", term_id, "") for _ in range(2)]
        queries += [Query("mixed case and spaces", term_id, word)
                    for word in ("  dAtA  ", "csai 201", " Systems", "MATH   1")]
        words = NO_MATCH_WORDS[:10] if term_id == OFFERED_TERMS[0] else NO_MATCH_WORDS[10:]
        queries += [Query("no match", term_id, word) for word in words]
    queries.append(Query("partial code", OFFERED_TERMS[0], "CSAI2"))
    queries += [Query("semester with no offerings", term_id, "") for term_id in EMPTY_TERMS]
    return queries


# ----- running and reporting -----


def run_queries(fetch: Callable[[str], Tuple[int, str]], data_dir: str) -> List[Result]:
    """Warm up once, then send the 100 queries one after another and time each one."""
    oracle = ExpectedResults(data_dir)
    fetch("/courses?term_id=3")  # the single warm-up request (not counted)
    results = []
    for number, query in enumerate(build_queries(data_dir), start=1):
        started = time.perf_counter()
        status, page = fetch(query.url)
        millis = (time.perf_counter() - started) * 1000
        correct, detail = check_page(status, page, oracle.codes(query.term_id, query.keyword))
        results.append(Result(number, query, millis, correct, detail))
    return results


def dataset_size(data_dir: str) -> Dict[str, int]:
    return {name: len(_read(data_dir, name + ".csv"))
            for name in ("courses", "sections", "meeting_times")}


def summary(results: List[Result]) -> Dict[str, float]:
    times = sorted(result.millis for result in results)
    return {
        "requests": len(results),
        "passed": sum(result.passed for result in results),
        "correct": sum(result.correct for result in results),
        "min": times[0],
        "median": statistics.median(times),
        "p95": times[int(0.95 * len(times)) - 1],
        "max": times[-1],
    }


def write_evidence(results: List[Result], sizes: Dict[str, int], run_at: datetime) -> str:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with open(os.path.join(EVIDENCE_DIR, "NFR-01_course_search_results.csv"), "w",
              newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["number", "category", "url", "millis", "correct", "passed", "detail"])
        for result in results:
            writer.writerow([result.number, result.query.category, result.query.url,
                             "{:.2f}".format(result.millis), result.correct, result.passed,
                             result.detail])

    flask_version = metadata.version("flask")  # the version that actually ran

    stats = summary(results)
    verdict = "PASS" if stats["passed"] >= REQUIRED_PASSES else "FAIL"
    categories: Dict[str, List[Result]] = {}
    for result in results:
        categories.setdefault(result.query.category, []).append(result)

    lines = [
        "# NFR-01 Course Search Performance: test evidence",
        "",
        "Generated by `python tests/nfr01_course_search.py` on " + run_at.strftime("%Y-%m-%d %H:%M") + ".",
        "",
        "## Result: **{}** ({:.0f} of {:.0f} requests passed; at least {} needed)".format(
            verdict, stats["passed"], stats["requests"], REQUIRED_PASSES),
        "",
        "| Measure | Value |",
        "|---|---|",
        "| Requests (after 1 warm-up) | {:.0f} |".format(stats["requests"]),
        "| Correct results | {:.0f} |".format(stats["correct"]),
        "| Passed (correct and <= 2.0 s) | {:.0f} |".format(stats["passed"]),
        "| Fastest | {:.2f} ms |".format(stats["min"]),
        "| Median | {:.2f} ms |".format(stats["median"]),
        "| 95th percentile | {:.2f} ms |".format(stats["p95"]),
        "| Slowest | {:.2f} ms |".format(stats["max"]),
        "",
        "## Environment",
        "",
        "| Item | Value |",
        "|---|---|",
        "| OS | " + platform.platform() + " |",
        "| Processor | " + (platform.processor() or "not reported") + " |",
        "| Python / Flask | " + platform.python_version() + " / " + flask_version + " |",
        "| Server | Werkzeug HTTP server started by the script, one request at a time |",
        "| Client | Python `urllib` on the same machine (127.0.0.1, no network delay) |",
        "| Data store | CSV files (no database) |",
        "| Timing tool | `time.perf_counter()`, reported in milliseconds to 0.01 ms |",
        "",
        "## Dataset",
        "",
        "Seed data plus generated courses (random seed {}), the same on every run.".format(RANDOM_SEED),
        "",
        "| File | Rows |",
        "|---|---|",
    ]
    lines += ["| {}.csv | {} |".format(name, count) for name, count in sizes.items()]
    lines += [
        "",
        "## By query type",
        "",
        "| Query type | Requests | Correct | Slowest |",
        "|---|---|---|---|",
    ]
    for name, items in categories.items():
        lines.append("| {} | {} | {} | {:.2f} ms |".format(
            name, len(items), sum(item.correct for item in items), max(item.millis for item in items)))
    lines += [
        "",
        "## Method and limits",
        "",
        "- Each request is timed from sending it until the whole HTML page is received.",
        "  Browser drawing time is not included; it is small next to the 2.0 s limit.",
        "- A request passes only if the page is also correct: every expected course is shown and",
        "  no other, or the no-match / not-recorded message appears. The expected courses are",
        "  read straight from the CSV files, not from the app's code.",
        "- Every request is listed in `NFR-01_course_search_results.csv`.",
        "",
    ]
    with open(os.path.join(EVIDENCE_DIR, "NFR-01_course_search_results.md"), "w",
              encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    return verdict


def main() -> int:
    from werkzeug.serving import make_server

    from app import create_app

    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # no log line per request
    with tempfile.TemporaryDirectory() as parent_dir:
        data_dir = build_dataset(parent_dir)
        app = create_app({"DATA_DIR": data_dir, "DEMO_STUDENT_ID": None})
        server = make_server("127.0.0.1", 0, app)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base_url = "http://127.0.0.1:" + str(server.server_port)

        def fetch(path: str) -> Tuple[int, str]:
            try:
                with urllib.request.urlopen(base_url + path) as response:  # local server only
                    return response.status, response.read().decode("utf-8")
            except urllib.error.HTTPError as error:  # a 4xx/5xx page is a failed request, not a crash
                return error.code, error.read().decode("utf-8")

        try:
            results = run_queries(fetch, data_dir)
            sizes = dataset_size(data_dir)
        finally:
            server.shutdown()

    verdict = write_evidence(results, sizes, datetime.now())
    stats = summary(results)
    sys.stdout.write("NFR-01 {}: {:.0f}/{:.0f} passed, median {:.2f} ms, slowest {:.2f} ms\n".format(
        verdict, stats["passed"], stats["requests"], stats["median"], stats["max"]))
    sys.stdout.write("Evidence written to " + EVIDENCE_DIR + "\n")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
