"""The degree audit as a PDF file (FR-16, UC-16 step 5: Export Audit to PDF).

Reuses the small PDF writer of the schedule export (FR-14, Member 4), so the project has one
PDF writer and needs no extra library.
"""
from datetime import datetime
from typing import List, Tuple

from models.degree_audit_model import AuditCourse, DegreeAudit
from models.schedule_export_model import MAX_NAME_LENGTH, PdfLine, write_pdf

TIME_FORMAT = "%Y-%m-%d %H:%M"
COURSE_COLUMNS = ((50, "Course"), (115, "Name"), (330, "Credits"), (390, "Status"), (470, "Grade"))


def make_audit_pdf(student_name: str, audit: DegreeAudit, created_at: datetime) -> bytes:
    """Build the PDF of a degree audit. A student with no program has no audit to export."""
    if not audit.has_program:
        raise ValueError("A degree audit needs a program.")

    lines = _header(student_name, audit, created_at)
    for group in audit.groups:
        lines.append(_blank())
        lines.append(PdfLine(12, True, [(50, group.name + ": " + str(group.counted_credits) + " of "
                                         + str(group.required_credits) + " credits, "
                                         + str(group.remaining_credits) + " remaining")]))
        lines.extend(_course_table(group.courses))

    lines.append(_blank())
    lines.append(PdfLine(12, True, [(50, "Available now (prerequisites satisfied)")]))
    if audit.available:
        lines.extend(_course_table(audit.available))
    else:
        lines.append(PdfLine(10, False, [(50, "No course is available yet.")]))

    if audit.outside_program:
        lines.append(_blank())
        lines.append(PdfLine(12, True, [(50, "Completed outside the program (not counted)")]))
        lines.extend(_course_table(audit.outside_program))
    return write_pdf(lines)


def _header(student_name: str, audit: DegreeAudit, created_at: datetime) -> List[PdfLine]:
    lines = [
        PdfLine(18, True, [(50, "Degree Audit")]),
        PdfLine(11, False, [(50, "Student: " + student_name)]),
        PdfLine(11, False, [(50, "Program: " + audit.program_name + " (" + audit.program_code + ")")]),
        PdfLine(11, False, [(50, "Created: " + created_at.strftime(TIME_FORMAT))]),
        PdfLine(11, False, [(50, "Academic record updated: "
                             + audit.record_updated_at.strftime(TIME_FORMAT))]),
    ]
    if audit.record_is_stale:
        lines.append(PdfLine(10, True, [(50, "The academic record is more than 24 hours old; "
                                         "the audit uses the data available.")]))
    lines.append(PdfLine(10, False, [(50, "This audit is a planning estimate, not an official degree audit.")]))
    lines.append(_blank())
    lines.append(PdfLine(12, True, [(50, "Progress: " + str(audit.counted_credits) + " of "
                                     + str(audit.total_credits) + " credits ("
                                     + str(audit.percent_complete) + "%), "
                                     + str(audit.remaining_credits) + " credits remaining")]))
    return lines


def _course_table(courses: Tuple[AuditCourse, ...]) -> List[PdfLine]:
    lines = [PdfLine(10, True, list(COURSE_COLUMNS))]
    for course in courses:
        name = course.name
        if len(name) > MAX_NAME_LENGTH:
            name = name[:MAX_NAME_LENGTH - 3] + "..."
        lines.append(PdfLine(10, False, [
            (50, course.code),
            (115, name),
            (330, str(course.credit_hours)),
            (390, course.status),
            (470, course.grade or "-"),
        ]))
    return lines


def _blank() -> PdfLine:
    return PdfLine(10, False, [])
