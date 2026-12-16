"""Controller for degree progress and the degree audit (FR-16, UC-16).

- /degree-progress      shows the signed-in student's audit
- /degree-progress/pdf  sends the same audit as a PDF file

Both pages show only the signed-in student's own audit: the student id comes from the
session, never from the address (permission degree_audit/view, scope OWN).
"""
import logging
from datetime import datetime
from typing import Any, Tuple, Union

from flask import Blueprint, Response, current_app, render_template, request

from controllers.auth import get_signed_in_user, permission_required
from models.csv_store import DataSourceError
from models.degree_audit_model import DegreeAudit, DegreeAuditModel
from models.degree_audit_pdf import make_audit_pdf

logger = logging.getLogger(__name__)

degree_bp = Blueprint("degree", __name__)


def get_server_time() -> datetime:
    """The current time. Tests replace it so the 24-hour rule can be checked."""
    return datetime.now()


@degree_bp.route("/degree-progress")
@permission_required("degree_audit", "view")
def show_progress() -> Tuple[str, int]:
    """FR-16: show the signed-in student's degree audit.

    401 and 403 come from permission_required; 500 with Retry on a data failure.
    """
    try:
        audit = _audit_of_signed_in_student()
    except DataSourceError:
        logger.exception("The degree audit could not be built")
        return _render(load_failed=True, status=500)
    return _render(audit=audit)


@degree_bp.route("/degree-progress/pdf")
@permission_required("degree_audit", "view")
def download_pdf() -> Union[Response, Tuple[str, int]]:
    """FR-16: download the signed-in student's audit as a PDF.

    400 when no program is recorded; 500 with Retry on a data failure.
    """
    try:
        audit = _audit_of_signed_in_student()
    except DataSourceError:
        logger.exception("The degree audit could not be built for the PDF")
        return _render(load_failed=True, status=500)

    if not audit.has_program:
        return _render(audit=audit, status=400)

    student = get_signed_in_user()
    pdf_bytes = make_audit_pdf(student.full_name, audit, get_server_time())
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=degree-audit.pdf",
            # Personal academic data: the browser must not keep a copy in its cache.
            "Cache-Control": "no-store",
        },
    )


def _audit_of_signed_in_student() -> DegreeAudit:
    student = get_signed_in_user()  # never None here: permission_required checked it
    return DegreeAuditModel(current_app.config["DATA_DIR"]).audit(student.user_id, get_server_time())


def _render(status: int = 200, **context: Any) -> Tuple[str, int]:
    page = render_template(
        "degree/progress.html",
        audit=context.get("audit"),
        load_failed=context.get("load_failed", False),
        retry_url=request.full_path,
    )
    return page, status
