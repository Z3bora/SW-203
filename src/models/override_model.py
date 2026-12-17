"""Advisor override and prerequisite waiver workflow (FR-17, UC-17)."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

from models.course_model import CANCELLED_STATUS, CourseModel
from models.csv_store import (
    DataSourceError,
    read_rows,
    to_int,
    to_optional_int,
    to_optional_text,
    to_required_text,
    write_rows,
)

OVERRIDE_FILE = "override_requests.csv"
OVERRIDE_FIELDS = [
    "request_id",
    "student_id",
    "section_id",
    "advisor_id",
    "override_type",
    "justification",
    "status",
    "submitted_at",
    "decided_at",
    "decision_comment",
]

VALID_OVERRIDE_TYPES = (
    "PREREQUISITE WAIVER",
    "CREDIT OVERLOAD WAIVER",
    "LATE REGISTRATION",
)

VALID_DECISIONS = (
    "APPROVED",
    "DECLINED",
    "INFO REQUESTED",
)

PENDING_STATUS = "PENDING"
ACTIVE_STATUSES = {PENDING_STATUS, "INFO REQUESTED"}


class OverrideValidationError(ValueError):
    """Raised when a student or advisor violates an FR-17 rule."""


@dataclass(frozen=True)
class OverrideRequest:
    request_id: int
    student_id: int
    section_id: int
    advisor_id: Optional[int]
    override_type: str
    justification: str
    status: str
    submitted_at: str
    decided_at: Optional[str]
    decision_comment: Optional[str]


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _row_to_request(row: Dict[str, str]) -> OverrideRequest:
    return OverrideRequest(
        request_id=to_int(row.get("request_id", ""), "request_id"),
        student_id=to_int(row.get("student_id", ""), "student_id"),
        section_id=to_int(row.get("section_id", ""), "section_id"),
        advisor_id=to_optional_int(row.get("advisor_id"), "advisor_id"),
        override_type=to_required_text(row.get("override_type"), "override_type"),
        justification=to_required_text(row.get("justification"), "justification"),
        status=to_required_text(row.get("status"), "status"),
        submitted_at=to_required_text(row.get("submitted_at"), "submitted_at"),
        decided_at=to_optional_text(row.get("decided_at")),
        decision_comment=to_optional_text(row.get("decision_comment")),
    )


def _request_to_row(req: OverrideRequest) -> Dict[str, str]:
    return {
        "request_id": str(req.request_id),
        "student_id": str(req.student_id),
        "section_id": str(req.section_id),
        "advisor_id": "" if req.advisor_id is None else str(req.advisor_id),
        "override_type": req.override_type,
        "justification": req.justification,
        "status": req.status,
        "submitted_at": req.submitted_at,
        "decided_at": req.decided_at or "",
        "decision_comment": req.decision_comment or "",
    }


class OverrideModel:
    """Reads and writes override_requests.csv using the repo's atomic CSV helpers."""

    def __init__(self, data_dir: str) -> None:
        self._data_dir = data_dir
        self._courses = CourseModel(data_dir)

    def _load_all(self) -> List[OverrideRequest]:
        try:
            raw_rows = read_rows(self._data_dir, OVERRIDE_FILE)
        except DataSourceError:
            return []
        return [_row_to_request(row) for row in raw_rows if (row.get("request_id") or "").strip()]

    def _save_all(self, requests: List[OverrideRequest]) -> None:
        write_rows(
            self._data_dir,
            OVERRIDE_FILE,
            OVERRIDE_FIELDS,
            [_request_to_row(r) for r in requests],
        )

    def list_for_student(self, student_id: int) -> List[OverrideRequest]:
        return [r for r in self._load_all() if r.student_id == student_id]

    def list_for_advisor(self, advisor_id: Optional[int] = None) -> List[OverrideRequest]:
        rows = self._load_all()
        if advisor_id is None:
            return rows
        return [r for r in rows if r.advisor_id in (None, advisor_id)]

    def submit_request(
        self,
        student_id: int,
        section_id: int,
        override_type: str,
        justification: str,
        advisor_id: Optional[int] = None,
    ) -> OverrideRequest:
        clean_type = (override_type or "").strip().upper()
        clean_justification = (justification or "").strip()

        if clean_type not in VALID_OVERRIDE_TYPES:
            raise OverrideValidationError(
                "Invalid override type. Choose: " + ", ".join(VALID_OVERRIDE_TYPES) + "."
            )
        if not clean_justification:
            raise OverrideValidationError("Justification is required and cannot be empty.")

        details = self._courses.get_section_details(section_id)
        if details is None or details.section.status == CANCELLED_STATUS:
            raise OverrideValidationError(
                f"Section {section_id} is unavailable or does not exist."
            )

        rows = self._load_all()
        for existing in rows:
            if (
                existing.student_id == student_id
                and existing.section_id == section_id
                and existing.status in ACTIVE_STATUSES
            ):
                raise OverrideValidationError(
                    f"An active override request (#{existing.request_id}) already exists for section {section_id}."
                )

        next_id = max((r.request_id for r in rows), default=0) + 1
        new_req = OverrideRequest(
            request_id=next_id,
            student_id=student_id,
            section_id=section_id,
            advisor_id=advisor_id,
            override_type=clean_type,
            justification=clean_justification,
            status=PENDING_STATUS,
            submitted_at=_now_utc(),
            decided_at=None,
            decision_comment=None,
        )
        rows.append(new_req)
        self._save_all(rows)
        return new_req

    def decide_request(
        self,
        request_id: int,
        advisor_id: int,
        decision: str,
        comment: str = "",
    ) -> OverrideRequest:
        clean_decision = (decision or "").strip().upper()
        if clean_decision not in VALID_DECISIONS:
            raise OverrideValidationError(
                "Invalid decision. Choose: " + ", ".join(VALID_DECISIONS) + "."
            )

        rows = self._load_all()
        for index, req in enumerate(rows):
            if req.request_id == request_id:
                updated = OverrideRequest(
                    request_id=req.request_id,
                    student_id=req.student_id,
                    section_id=req.section_id,
                    advisor_id=advisor_id,
                    override_type=req.override_type,
                    justification=req.justification,
                    status=clean_decision,
                    submitted_at=req.submitted_at,
                    decided_at=_now_utc(),
                    decision_comment=(comment or "").strip() or None,
                )
                rows[index] = updated
                self._save_all(rows)
                return updated

        raise OverrideValidationError(f"Override request #{request_id} was not found.")