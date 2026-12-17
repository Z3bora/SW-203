"""Degree progress tracking and degree audit (FR-16, UC-16).

Team rules (SRS FR-16 leaves them to the team; also listed in src/data/README.md):
- A course is Complete when the student's best grade in it is D or better (F is not passed).
- A course in the saved schedule (FR-11) of the ACTIVE term is In progress; one in the saved
  schedule of a PLANNED term is Planned. Complete wins over In progress, which wins over Planned.
- Completed credits count toward a group only up to its required credits, so extra electives
  are not counted twice.
- Percent complete = counted credits / required credits, rounded half-up to 1 decimal place.
- A course is available when it is Remaining (not complete, not in a saved schedule) and the
  FR-02 prerequisite check says "satisfied" (UC-16 includes Validate Prerequisites).
- A requirement group whose courses cannot add up to its required credits is a data failure:
  the student could never reach 100%, so no audit is shown (GR-1).
- The academic record's date is the last change of completed_courses.csv. When it is older
  than 24 hours, the date is shown with a notice and the audit still uses that data, as
  SRS FR-16 and UC-16 flow 2b require. Known limitation: the project has no UIS and no per-row
  update time, so this is the date of the whole file, not of one student's rows.
- Read-only: the audit never writes a file (GR-3).
"""
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Optional, Tuple

from models.course_model import CourseModel, CourseSummary
from models.csv_store import DataSourceError
from models.grade_scale import meets_minimum
from models.history_model import HistoryModel
from models.prerequisite_service import SATISFIED, PrerequisiteService, best_grades
from models.program_model import Program, ProgramModel, RequirementGroup, StudentProgram
from models.schedule_repository import ScheduleRepository
from models.user_model import UserModel

COMPLETE = "Complete"
IN_PROGRESS = "In progress"
PLANNED = "Planned"
REMAINING = "Remaining"

PASSING_GRADE = "D"
STALE_AFTER = timedelta(hours=24)
HISTORY_FILE = "completed_courses.csv"
PERCENT_PLACES = Decimal("0.1")

# Which saved schedules count, by term status (terms.csv).
STATUS_BY_TERM = {"ACTIVE": IN_PROGRESS, "PLANNED": PLANNED}

NO_PROGRAM_MESSAGE = (
    "No degree program is recorded for you, so a degree audit cannot be shown. "
    "Please contact your academic advisor."
)
NO_HISTORY_NOTICE = (
    "No completed courses are recorded, so only courses without prerequisites "
    "are listed as available."
)


@dataclass(frozen=True)
class AuditCourse:
    """One course row of the audit: its status and its best grade (None if never taken)."""
    course_id: int
    code: str
    name: str
    credit_hours: int
    status: str
    grade: Optional[str]  # best recorded grade, or None when the course was never taken


@dataclass(frozen=True)
class GroupProgress:
    """Progress in one requirement group (Core, General Education or Elective).

    Completed credits above the required credits are shown but not counted.
    """
    name: str
    required_credits: int
    completed_credits: int  # all completed credits in the group
    counted_credits: int  # completed credits up to the required credits
    in_progress_credits: int
    planned_credits: int
    courses: Tuple[AuditCourse, ...]

    @property
    def remaining_credits(self) -> int:
        """Credits still needed in this group (never below zero)."""
        return self.required_credits - self.counted_credits


@dataclass(frozen=True)
class AdvisorContact:
    """The student's advisor; shown on the audit and when no program is recorded (UC-16 2a)."""
    name: str
    email: str


@dataclass(frozen=True)
class DegreeAudit:
    """The result of one degree audit (FR-16).

    When no program is recorded, message says so and groups is empty.
    """
    record_updated_at: datetime
    record_is_stale: bool
    advisor: Optional[AdvisorContact] = None
    program_code: Optional[str] = None
    program_name: Optional[str] = None
    groups: Tuple[GroupProgress, ...] = ()
    available: Tuple[AuditCourse, ...] = ()
    outside_program: Tuple[AuditCourse, ...] = ()
    message: Optional[str] = None  # set when no audit can be shown
    notice: Optional[str] = None

    @property
    def has_program(self) -> bool:
        """True when a program was found, so groups hold an audit."""
        return self.program_name is not None

    @property
    def total_credits(self) -> int:
        """Credits the program requires: the sum of the group requirements."""
        return sum(group.required_credits for group in self.groups)

    @property
    def counted_credits(self) -> int:
        """Completed credits that count toward the program, capped per group."""
        return sum(group.counted_credits for group in self.groups)

    @property
    def remaining_credits(self) -> int:
        """Credits still needed for the whole program."""
        return self.total_credits - self.counted_credits

    @property
    def percent_complete(self) -> Decimal:
        """Counted credits as a percent of the total, rounded half-up to 0.1."""
        return percent_of(self.counted_credits, self.total_credits)


def percent_of(part: int, total: int) -> Decimal:
    """part / total as a percentage, rounded half-up to 1 place. 0.0 when total is 0."""
    if total <= 0:
        return Decimal("0.0")
    return (Decimal(part) * 100 / Decimal(total)).quantize(PERCENT_PLACES, rounding=ROUND_HALF_UP)


def is_passed(grade: Optional[str]) -> bool:
    """True when the grade is D or better, the passing grade the team chose for the audit."""
    return grade is not None and meets_minimum(grade, PASSING_GRADE)


class DegreeAuditModel:
    """Builds the degree audit of one student from the program, history and saved schedules."""

    def __init__(self, data_dir: str) -> None:
        """Use the files in data_dir through the program, course and history models."""
        self._data_dir = data_dir
        self._programs = ProgramModel(data_dir)
        self._courses = CourseModel(data_dir)
        self._history = HistoryModel(data_dir)
        self._schedules = ScheduleRepository(data_dir)
        self._prerequisites = PrerequisiteService(data_dir)
        self._users = UserModel(data_dir)

    def audit(self, student_id: int, now: datetime) -> DegreeAudit:
        """Build the degree audit of one student.

        now is the server time: the record is stale when it is more than 24 hours
        older (UC-16 2b). Raises DataSourceError when a needed file is missing or
        damaged, so a partial audit is never shown (GR-1).
        """
        updated_at = self._record_updated_at()
        is_stale = now - updated_at > STALE_AFTER
        enrollment = self._programs.find_student_program(student_id)
        advisor = self._advisor(enrollment)
        program = self._program(enrollment)
        if program is None:  # UC-16 2a: show the advisor's contact instead of an audit
            return DegreeAudit(updated_at, is_stale, advisor, message=NO_PROGRAM_MESSAGE)

        catalog = {course.course_id: course for course in self._courses.list_courses()}
        grades = best_grades(self._history.completed_courses(student_id))
        planned = self._planned_courses(student_id)
        groups = tuple(
            _group_progress(group, catalog, grades, planned) for group in program.groups
        )
        return DegreeAudit(
            updated_at,
            is_stale,
            advisor,
            program_code=program.code,
            program_name=program.name,
            groups=groups,
            available=self._available(student_id, groups),
            outside_program=_outside_program(program, catalog, grades),
            notice=None if grades else NO_HISTORY_NOTICE,
        )

    def _record_updated_at(self) -> datetime:
        try:
            return datetime.fromtimestamp(os.path.getmtime(os.path.join(self._data_dir, HISTORY_FILE)))
        except OSError as error:
            raise DataSourceError("Could not read " + HISTORY_FILE) from error

    def _program(self, enrollment: Optional[StudentProgram]) -> Optional[Program]:
        if enrollment is None or enrollment.program_id is None:
            return None
        program = self._programs.get_program(enrollment.program_id)
        if program is None:
            raise DataSourceError("student_programs.csv points to an unknown program")
        return program

    def _advisor(self, enrollment: Optional[StudentProgram]) -> Optional[AdvisorContact]:
        if enrollment is None or enrollment.advisor_id is None:
            return None
        user = self._users.find_user_by_id(enrollment.advisor_id)
        return AdvisorContact(user.full_name, user.email) if user else None

    def _planned_courses(self, student_id: int) -> Dict[int, str]:
        """Course id -> In progress or Planned, from the student's saved schedules."""
        statuses: Dict[int, str] = {}
        for term in self._courses.list_terms():
            status = STATUS_BY_TERM.get(term.status)
            saved = self._schedules.find(student_id, term.term_id) if status else None
            if saved is None:
                continue
            for section_id in saved.section_ids:
                details = self._courses.get_section_details(section_id)
                if details is None:
                    continue  # the section was removed after the schedule was saved
                if status == IN_PROGRESS or details.course_id not in statuses:
                    statuses[details.course_id] = status
        return statuses

    def _available(
        self, student_id: int, groups: Tuple[GroupProgress, ...]
    ) -> Tuple[AuditCourse, ...]:
        candidates = [
            course for group in groups for course in group.courses
            if course.status == REMAINING
        ]
        available = []
        for course in candidates:
            result = self._prerequisites.check(student_id, course.code)
            if result is not None and result.status == SATISFIED:
                available.append(course)
        return tuple(sorted(available, key=lambda course: course.code))


def _group_progress(
    group: RequirementGroup,
    catalog: Dict[int, CourseSummary],
    grades: Dict[int, str],
    planned: Dict[int, str],
) -> GroupProgress:
    courses = tuple(sorted(
        (_audit_course(catalog, course_id, grades, planned) for course_id in group.course_ids),
        key=lambda course: course.code,
    ))
    if sum(course.credit_hours for course in courses) < group.required_credits:
        raise DataSourceError(group.name + " courses cannot reach its required credits")
    completed = _credits(courses, COMPLETE)
    return GroupProgress(
        name=group.name,
        required_credits=group.required_credits,
        completed_credits=completed,
        counted_credits=min(completed, group.required_credits),
        in_progress_credits=_credits(courses, IN_PROGRESS),
        planned_credits=_credits(courses, PLANNED),
        courses=courses,
    )


def _audit_course(
    catalog: Dict[int, CourseSummary],
    course_id: int,
    grades: Dict[int, str],
    planned: Dict[int, str],
) -> AuditCourse:
    course = catalog.get(course_id)
    if course is None:
        raise DataSourceError("program_courses.csv refers to unknown course " + str(course_id))
    grade = grades.get(course_id)
    if is_passed(grade):
        status = COMPLETE
    else:
        status = planned.get(course_id, REMAINING)
    return AuditCourse(course_id, course.code, course.name, course.credit_hours, status, grade)


def _credits(courses: Tuple[AuditCourse, ...], status: str) -> int:
    return sum(course.credit_hours for course in courses if course.status == status)


def _outside_program(
    program: Program, catalog: Dict[int, CourseSummary], grades: Dict[int, str]
) -> Tuple[AuditCourse, ...]:
    """Passed courses that belong to no requirement group. They are listed, not counted."""
    in_program = {course_id for group in program.groups for course_id in group.course_ids}
    outside = []
    for course_id, grade in grades.items():
        course = catalog.get(course_id)
        if course_id in in_program or course is None or not is_passed(grade):
            continue
        outside.append(
            AuditCourse(course_id, course.code, course.name, course.credit_hours, COMPLETE, grade)
        )
    return tuple(sorted(outside, key=lambda course: course.code))
