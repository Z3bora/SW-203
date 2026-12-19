"""Routes for submitting and deciding advisor override requests (FR-17, UC-17)."""
import logging

from flask import Blueprint, current_app, render_template, request

from controllers.auth import get_signed_in_user, save_audit_entry, show_access_error
from models.csv_store import DataSourceError
from models.override_model import (
    OverrideModel,
    OverrideValidationError,
    VALID_DECISIONS,
    VALID_OVERRIDE_TYPES,
)

logger = logging.getLogger(__name__)

override_bp = Blueprint("overrides", __name__, url_prefix="/overrides")

REVIEWER_ROLES = {"ADVISOR", "ADMIN", "CHAIR"}


def _render_page(user, message=None, error=None, status_code=200):
    model = OverrideModel(current_app.config["DATA_DIR"])
    is_reviewer = user.role_code in REVIEWER_ROLES
    try:
        items = model.list_for_advisor() if is_reviewer else model.list_for_student(user.user_id)
    except DataSourceError:
        logger.exception("Could not load override requests")
        return render_template(
            "overrides/manage.html",
            requests_list=[],
            override_types=VALID_OVERRIDE_TYPES,
            decisions=VALID_DECISIONS,
            is_reviewer=is_reviewer,
            error_message="Could not load override requests. Please try again.",
        ), 500

    return render_template(
        "overrides/manage.html",
        requests_list=items,
        override_types=VALID_OVERRIDE_TYPES,
        decisions=VALID_DECISIONS,
        is_reviewer=is_reviewer,
        success_message=message,
        error_message=error,
    ), status_code


@override_bp.route("/", methods=["GET"])
def manage():
    user = get_signed_in_user()
    if user is None:
        return show_access_error(401)
    return _render_page(user)


@override_bp.route("/submit", methods=["POST"])
def submit():
    user = get_signed_in_user()
    if user is None:
        return show_access_error(401)
    if user.role_code != "STUDENT":
        return show_access_error(403)

    raw_section = (request.form.get("section_id") or "").strip()
    try:
        section_id = int(raw_section)
    except ValueError:
        return _render_page(user, error="Section ID must be a valid whole number.", status_code=400)

    override_type = request.form.get("override_type", "")
    justification = request.form.get("justification", "")

    model = OverrideModel(current_app.config["DATA_DIR"])
    try:
        req = model.submit_request(
            student_id=user.user_id,
            section_id=section_id,
            override_type=override_type,
            justification=justification,
        )
    except OverrideValidationError as exc:
        return _render_page(user, error=str(exc), status_code=400)
    except DataSourceError:
        logger.exception("Could not save override request")
        return _render_page(user, error="Could not save your request due to a data error.", status_code=500)

    save_audit_entry(
        "OVERRIDE_SUBMITTED",
        "override_request",
        str(req.request_id),
        f"student {user.user_id} requested {req.override_type} for section {req.section_id}",
    )
    return _render_page(
        user,
        message=f"Override request #{req.request_id} submitted (status: {req.status}).",
    )


@override_bp.route("/<int:request_id>/decide", methods=["POST"])
def decide(request_id: int):
    user = get_signed_in_user()
    if user is None:
        return show_access_error(401)
    if user.role_code not in REVIEWER_ROLES:
        return show_access_error(403)

    decision = request.form.get("decision", "")
    comment = request.form.get("decision_comment", "")

    model = OverrideModel(current_app.config["DATA_DIR"])
    try:
        updated = model.decide_request(
            request_id=request_id,
            advisor_id=user.user_id,
            decision=decision,
            comment=comment,
        )
    except OverrideValidationError as exc:
        return _render_page(user, error=str(exc), status_code=400)
    except DataSourceError:
        logger.exception("Could not update override request")
        return _render_page(user, error="Could not save the decision due to a data error.", status_code=500)

    save_audit_entry(
        "OVERRIDE_" + updated.status.replace(" ", "_"),
        "override_request",
        str(updated.request_id),
        f"advisor {user.user_id} set status {updated.status}",
    )
    return _render_page(
        user,
        message=f"Request #{updated.request_id} updated to {updated.status}.",
    )
