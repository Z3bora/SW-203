"""Unit tests for the degree audit (FR-16, UC-16): ProgramModel and DegreeAuditModel.

Each test works on a copy of the seed data in a temporary folder, so it can change files freely.
Seed program BSC-CSAI: Core 24, General Education 6, Elective 3 (33 credits in total).
"""
import hashlib
import os
import shutil
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from models.csv_store import DataSourceError
from models.degree_audit_model import (
    COMPLETE,
    IN_PROGRESS,
    NO_HISTORY_NOTICE,
    NO_PROGRAM_MESSAGE,
    PLANNED,
    REMAINING,
    DegreeAuditModel,
    percent_of,
)
from models.program_model import ProgramModel
from models.schedule_repository import ScheduleRepository

SEED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "data")
RECORD_TIME = datetime(2026, 12, 15, 9, 0)
NOW = RECORD_TIME + timedelta(hours=1)


@pytest.fixture
def data_dir(tmp_path) -> str:
    target = tmp_path / "data"
    shutil.copytree(SEED_DIR, target, ignore=shutil.ignore_patterns(
        "audit_logs.csv", "draft_schedules.csv", "draft_schedule_items.csv"))
    set_record_time(str(target), RECORD_TIME)
    return str(target)


def set_record_time(data_dir: str, when: datetime) -> None:
    stamp = when.timestamp()
    os.utime(os.path.join(data_dir, "completed_courses.csv"), (stamp, stamp))


def add_line(data_dir: str, file_name: str, line: str) -> None:
    with open(os.path.join(data_dir, file_name), "a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def write_file(data_dir: str, file_name: str, text: str) -> None:
    with open(os.path.join(data_dir, file_name), "w", encoding="utf-8") as handle:
        handle.write(text)


def run_audit(data_dir: str, student_id: int = 1001, now: datetime = NOW):
    set_record_time(data_dir, RECORD_TIME)  # adding history rows changes the file time
    return DegreeAuditModel(data_dir).audit(student_id, now)


def group(audit, name: str):
    return next(item for item in audit.groups if item.name == name)


def course(audit, code: str):
    return next(item for g in audit.groups for item in g.courses if item.code == code)


def codes(courses) -> list:
    return [item.code for item in courses]


# ----- percent rounding -----


@pytest.mark.parametrize(
    "part, total, expected",
    [(21, 33, "63.6"), (8, 33, "24.2"), (1, 8, "12.5"), (2, 3, "66.7"), (33, 33, "100.0"), (0, 33, "0.0")],
)
def test_percent_is_rounded_half_up_to_one_place(part: int, total: int, expected: str) -> None:
    assert percent_of(part, total) == Decimal(expected)


def test_percent_of_zero_total_is_zero() -> None:
    assert percent_of(0, 0) == Decimal("0.0")


# ----- program data (ProgramModel) -----


def test_program_groups_follow_the_seed_data(data_dir: str) -> None:
    program = ProgramModel(data_dir).get_program(1)

    assert program.name == "BSc Computer Science and Artificial Intelligence"
    assert [(g.name, g.required_credits) for g in program.groups] == [
        ("Core", 24), ("General Education", 6), ("Elective", 3)]
    assert program.total_credits == 33


def test_unknown_program_is_none(data_dir: str) -> None:
    assert ProgramModel(data_dir).get_program(99) is None


def test_student_without_program_row_is_none(data_dir: str) -> None:
    assert ProgramModel(data_dir).find_student_program(9999) is None


def test_empty_program_cell_means_no_program(data_dir: str) -> None:
    enrollment = ProgramModel(data_dir).find_student_program(1003)

    assert enrollment.program_id is None
    assert enrollment.advisor_id == 2001


# ----- normal flow (UC-16 steps 2 to 4) -----


def test_student_1001_progress_and_credits(data_dir: str) -> None:
    audit = run_audit(data_dir)

    assert audit.program_code == "BSC-CSAI"
    assert group(audit, "Core").counted_credits == 15
    assert group(audit, "General Education").counted_credits == 6
    assert group(audit, "Elective").counted_credits == 0
    assert (audit.total_credits, audit.counted_credits, audit.remaining_credits) == (33, 21, 12)
    assert audit.percent_complete == Decimal("63.6")


def test_course_status_and_grade_are_shown(data_dir: str) -> None:
    audit = run_audit(data_dir)

    assert (course(audit, "MATH101").status, course(audit, "MATH101").grade) == (COMPLETE, "A")
    assert (course(audit, "CSAI201").status, course(audit, "CSAI201").grade) == (REMAINING, None)


def test_available_courses_use_the_fr02_check(data_dir: str) -> None:
    # CSAI201 and CSAI203 need CSAI102 (A- recorded). CSAI202 still needs CSAI201.
    assert codes(run_audit(data_dir).available) == ["CSAI201", "CSAI203"]


def test_grade_d_counts_as_complete(data_dir: str) -> None:
    audit = run_audit(data_dir, 1002)

    assert course(audit, "CSAI101").status == COMPLETE
    assert audit.counted_credits == 8
    assert audit.percent_complete == Decimal("24.2")


def test_low_grades_keep_follow_up_courses_unavailable(data_dir: str) -> None:
    # 1002 has MATH101 C- and CSAI101 D, both below the C that the next courses need.
    assert codes(run_audit(data_dir, 1002).available) == ["PHYS101"]


def test_failed_course_is_not_complete(data_dir: str) -> None:
    add_line(data_dir, "completed_courses.csv", "1001,5,2,F")

    audit = run_audit(data_dir)

    assert (course(audit, "CSAI201").status, course(audit, "CSAI201").grade) == (REMAINING, "F")
    assert audit.counted_credits == 21


def test_repeated_course_uses_the_best_grade(data_dir: str) -> None:
    add_line(data_dir, "completed_courses.csv", "1001,5,1,F")
    add_line(data_dir, "completed_courses.csv", "1001,5,2,B")

    audit = run_audit(data_dir)

    assert (course(audit, "CSAI201").status, course(audit, "CSAI201").grade) == (COMPLETE, "B")
    assert audit.counted_credits == 24


def test_extra_elective_credits_are_not_counted_twice(data_dir: str) -> None:
    add_line(data_dir, "completed_courses.csv", "1001,10,2,A")
    add_line(data_dir, "completed_courses.csv", "1001,12,2,A")

    elective = group(run_audit(data_dir), "Elective")

    assert (elective.completed_credits, elective.counted_credits, elective.remaining_credits) == (6, 3, 0)


def test_completed_course_outside_the_program_is_listed_not_counted(data_dir: str) -> None:
    add_line(data_dir, "courses.csv", "13,ARTS101,Art History,2")
    add_line(data_dir, "completed_courses.csv", "1001,13,2,A")

    audit = run_audit(data_dir)

    assert codes(audit.outside_program) == ["ARTS101"]
    assert audit.counted_credits == 21


# ----- in progress and planned (saved schedules, FR-11) -----


def test_saved_schedule_of_the_active_term_is_in_progress(data_dir: str) -> None:
    ScheduleRepository(data_dir).save(1001, 3, [101], NOW)  # CSAI201 in Fall 2026 (ACTIVE)

    audit = run_audit(data_dir)

    assert course(audit, "CSAI201").status == IN_PROGRESS
    assert group(audit, "Core").in_progress_credits == 3
    assert "CSAI201" not in codes(audit.available)


def test_saved_schedule_of_a_planned_term_is_planned(data_dir: str) -> None:
    ScheduleRepository(data_dir).save(1001, 4, [202], NOW)  # CSAI301 in Spring 2027 (PLANNED)

    audit = run_audit(data_dir)

    assert course(audit, "CSAI301").status == PLANNED
    assert group(audit, "Elective").planned_credits == 3


def test_completed_course_stays_complete_when_also_planned(data_dir: str) -> None:
    ScheduleRepository(data_dir).save(1001, 3, [104], NOW)  # MATH102, already passed

    assert course(run_audit(data_dir), "MATH102").status == COMPLETE


def test_in_progress_wins_over_planned(data_dir: str) -> None:
    ScheduleRepository(data_dir).save(1001, 3, [103], NOW)  # CSAI203 in Fall 2026 (ACTIVE)
    ScheduleRepository(data_dir).save(1001, 4, [203], NOW)  # CSAI203 again in Spring 2027

    assert course(run_audit(data_dir), "CSAI203").status == IN_PROGRESS


def test_planned_course_is_not_listed_as_available(data_dir: str) -> None:
    ScheduleRepository(data_dir).save(1001, 4, [203], NOW)  # CSAI203 planned for Spring 2027

    audit = run_audit(data_dir)

    assert course(audit, "CSAI203").status == PLANNED
    assert codes(audit.available) == ["CSAI201"]


def test_removed_section_in_a_saved_schedule_is_ignored(data_dir: str) -> None:
    ScheduleRepository(data_dir).save(1001, 3, [101, 999], NOW)  # 999 is not in sections.csv

    audit = run_audit(data_dir)

    assert course(audit, "CSAI201").status == IN_PROGRESS
    assert group(audit, "Core").in_progress_credits == 3


# ----- alternative flows (UC-16 2a and 2b) -----


def test_no_program_shows_the_advisor_contact(data_dir: str) -> None:
    audit = run_audit(data_dir, 1003)

    assert audit.has_program is False
    assert audit.message == NO_PROGRAM_MESSAGE
    assert (audit.advisor.name, audit.advisor.email) == ("Mona Youssef", "advisor2001@planner.test")
    assert audit.groups == ()


def test_unknown_advisor_id_shows_no_advisor(data_dir: str) -> None:
    write_file(data_dir, "student_programs.csv", "student_id,program_id,advisor_id\n1003,,8888\n")

    audit = run_audit(data_dir, 1003)

    assert audit.message == NO_PROGRAM_MESSAGE
    assert audit.advisor is None


def test_student_with_no_row_has_no_program_and_no_advisor(data_dir: str) -> None:
    audit = run_audit(data_dir, 9999)

    assert audit.has_program is False
    assert audit.advisor is None


def test_student_in_a_program_with_no_history(data_dir: str) -> None:
    write_file(data_dir, "student_programs.csv", "student_id,program_id,advisor_id\n1003,1,2001\n")

    audit = run_audit(data_dir, 1003)

    assert audit.percent_complete == Decimal("0.0")
    assert codes(audit.available) == ["CSAI101", "ENGL101", "MATH101", "PHYS101"]
    assert audit.notice == NO_HISTORY_NOTICE


def test_recent_record_is_not_stale(data_dir: str) -> None:
    audit = run_audit(data_dir, now=RECORD_TIME + timedelta(hours=23))

    assert audit.record_updated_at == RECORD_TIME
    assert audit.record_is_stale is False


def test_record_older_than_24_hours_is_stale_but_still_used(data_dir: str) -> None:
    audit = run_audit(data_dir, now=RECORD_TIME + timedelta(hours=25))

    assert audit.record_is_stale is True
    assert audit.percent_complete == Decimal("63.6")


# ----- data failures (GR-1): no audit is better than a wrong one -----


@pytest.mark.parametrize(
    "file_name, text",
    [
        ("requirement_groups.csv", "program_id,category,required_credits\n1,MINOR,6\n"),
        ("requirement_groups.csv", "program_id,category,required_credits\n1,CORE,0\n"),
        ("requirement_groups.csv", "program_id,category,required_credits\n1,CORE,24\n1,CORE,6\n"),
        ("requirement_groups.csv", "program_id,category,required_credits\n"),
        ("program_courses.csv", "program_id,course_id,category\n1,99,CORE\n"),
        ("program_courses.csv", "program_id,course_id,category\n1,1,CORE\n1,1,ELECTIVE\n"),
        ("program_courses.csv", "program_id,course_id\n1,1\n"),
        ("student_programs.csv", "student_id,program_id,advisor_id\n1001,7,2001\n"),
        ("student_programs.csv", "student_id,program_id,advisor_id\n1001,abc,2001\n"),
    ],
)
def test_damaged_program_data_is_a_data_failure(data_dir: str, file_name: str, text: str) -> None:
    write_file(data_dir, file_name, text)

    with pytest.raises(DataSourceError):
        run_audit(data_dir)


def test_group_that_cannot_reach_its_credits_is_a_data_failure(data_dir: str) -> None:
    # The Elective group needs 3 credits; with 9 required, its two 3-credit courses fall short.
    write_file(data_dir, "requirement_groups.csv",
               "program_id,category,required_credits\n1,CORE,24\n1,GENERAL_EDUCATION,6\n1,ELECTIVE,9\n")

    with pytest.raises(DataSourceError):
        run_audit(data_dir)


def test_missing_program_file_is_a_data_failure(data_dir: str) -> None:
    os.remove(os.path.join(data_dir, "programs.csv"))

    with pytest.raises(DataSourceError):
        run_audit(data_dir)


def test_grade_off_the_scale_is_a_data_failure(data_dir: str) -> None:
    add_line(data_dir, "completed_courses.csv", "1001,5,2,Z")

    with pytest.raises(DataSourceError):
        run_audit(data_dir)


# ----- read-only (GR-3) -----


def test_audit_never_changes_a_data_file(data_dir: str) -> None:
    def fingerprint() -> dict:
        return {
            name: hashlib.sha256(open(os.path.join(data_dir, name), "rb").read()).hexdigest()
            for name in sorted(os.listdir(data_dir))
        }

    before = fingerprint()
    run_audit(data_dir)
    run_audit(data_dir, 1003)

    assert fingerprint() == before
