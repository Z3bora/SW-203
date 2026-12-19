"""Degree programs, their requirement groups and each student's program (FR-16).

Four CSV files (Member 1, Phase 5):
  programs.csv            program_id, code, name
  requirement_groups.csv  program_id, category, required_credits
  program_courses.csv     program_id, course_id, category
  student_programs.csv    student_id, program_id, advisor_id

A category is CORE, GENERAL_EDUCATION or ELECTIVE (SRS FR-16). Damaged data raises
DataSourceError, so no audit is built from data that cannot be trusted (GR-1).
Read-only: this model never writes a file (GR-3).
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, List, Mapping, Optional, Set, Tuple

from models.csv_store import (
    DataSourceError,
    read_rows,
    to_int,
    to_optional_int,
    to_required_text,
)

CORE = "CORE"
GENERAL_EDUCATION = "GENERAL_EDUCATION"
ELECTIVE = "ELECTIVE"

# Display names, in the order the groups are shown. Read-only like GRADE_POINTS.
CATEGORY_NAMES: Mapping[str, str] = MappingProxyType(
    {CORE: "Core", GENERAL_EDUCATION: "General Education", ELECTIVE: "Elective"}
)


@dataclass(frozen=True)
class RequirementGroup:
    """One requirement group of a program: category, required credits and courses."""
    category: str
    required_credits: int
    course_ids: Tuple[int, ...]  # the courses that count toward this group

    @property
    def name(self) -> str:
        """Display name of the category, for example General Education."""
        return CATEGORY_NAMES[self.category]


@dataclass(frozen=True)
class Program:
    """A degree program with its requirement groups."""
    program_id: int
    code: str
    name: str
    groups: Tuple[RequirementGroup, ...]

    @property
    def total_credits(self) -> int:
        """Credits the program requires in total."""
        return sum(group.required_credits for group in self.groups)


@dataclass(frozen=True)
class StudentProgram:
    """The program and advisor recorded for a student in student_programs.csv."""
    student_id: int
    program_id: Optional[int]  # None when no program is recorded
    advisor_id: Optional[int]  # None when no advisor is recorded


class ProgramModel:
    """Reads programs and their requirement groups. Read-only (GR-3).

    Raises DataSourceError for damaged or inconsistent rows.
    """
    def __init__(self, data_dir: str) -> None:
        """Use the program files in data_dir."""
        self._data_dir = data_dir

    def find_student_program(self, student_id: int) -> Optional[StudentProgram]:
        """The student's program row, or None when the student has no row."""
        try:
            for row in read_rows(self._data_dir, "student_programs.csv"):
                if to_int(row["student_id"], "student_id") == student_id:
                    return StudentProgram(
                        student_id=student_id,
                        program_id=to_optional_int(row["program_id"], "program_id"),
                        advisor_id=to_optional_int(row["advisor_id"], "advisor_id"),
                    )
        except KeyError as error:
            raise DataSourceError("student_programs.csv is missing a column") from error
        return None

    def get_program(self, program_id: int) -> Optional[Program]:
        """The program with its requirement groups, or None when the program does not exist."""
        try:
            row = next(
                (row for row in read_rows(self._data_dir, "programs.csv")
                 if to_int(row["program_id"], "program_id") == program_id),
                None,
            )
            if row is None:
                return None
            return Program(
                program_id=program_id,
                code=to_required_text(row["code"], "program code"),
                name=to_required_text(row["name"], "program name"),
                groups=self._load_groups(program_id),
            )
        except KeyError as error:
            raise DataSourceError("A program data file is missing a column") from error

    def _load_groups(self, program_id: int) -> Tuple[RequirementGroup, ...]:
        required = self._load_required_credits(program_id)
        courses = self._load_group_courses(program_id, required)
        return tuple(
            RequirementGroup(category, required[category], tuple(courses[category]))
            for category in CATEGORY_NAMES
            if category in required
        )

    def _load_required_credits(self, program_id: int) -> Dict[str, int]:
        required: Dict[str, int] = {}
        for row in read_rows(self._data_dir, "requirement_groups.csv"):
            if to_int(row["program_id"], "program_id") != program_id:
                continue
            category = _category(row["category"])
            if category in required:
                raise DataSourceError("requirement_groups.csv lists " + category + " twice")
            credits = to_int(row["required_credits"], "required_credits")
            if credits <= 0:
                raise DataSourceError("required_credits must be above 0 for " + category)
            required[category] = credits
        if not required:
            raise DataSourceError("Program " + str(program_id) + " has no requirement groups")
        return required

    def _load_group_courses(
        self, program_id: int, required: Dict[str, int]
    ) -> Dict[str, List[int]]:
        courses: Dict[str, List[int]] = {category: [] for category in required}
        seen: Set[int] = set()
        for row in read_rows(self._data_dir, "program_courses.csv"):
            if to_int(row["program_id"], "program_id") != program_id:
                continue
            category = _category(row["category"])
            course_id = to_int(row["course_id"], "course_id")
            if category not in required:
                raise DataSourceError("program_courses.csv uses " + category + " with no group")
            if course_id in seen:
                # One course in two groups would count its credits twice.
                raise DataSourceError("Course " + str(course_id) + " is in two groups")
            seen.add(course_id)
            courses[category].append(course_id)
        return courses


def _category(value: Optional[str]) -> str:
    category = (value or "").strip().upper()
    if category not in CATEGORY_NAMES:
        raise DataSourceError("Unknown requirement category: " + repr(value))
    return category
