"""Reset Student History page (FR-15, UC-15). The student confirms before anything is deleted."""
import logging

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from controllers.auth import get_signed_in_user, permission_required, save_audit_entry
from controllers.notification_controller import get_server_time, send_event
from models.audit_log_model import HISTORY_RESET
from models.csv_store import DataSourceError
from models.history_reset_model import HistoryResetModel

logger = logging.getLogger(__name__)

history_bp = Blueprint("history", __name__, url_prefix="/history")


@history_bp.route("/reset")
@permission_required("history", "reset")
def show_reset_page():
    """Step 1: show how many records the student has and the Reset History button."""
    cancelled = request.args.get("cancelled") == "1"
    return render_reset_page("start", cancelled=cancelled)


@history_bp.route("/reset", methods=["POST"])
@permission_required("history", "reset")
def reset_history():
    """Step 2 asks for confirmation. Step 3 (confirm=yes) deletes the history."""
    student = get_signed_in_user()
    model = HistoryResetModel(current_app.config["DATA_DIR"])

    try:
        count = model.count_history(student.user_id)
    except DataSourceError:
        logger.exception("Could not read the course history")
        return render_reset_page("start", status=500, load_failed=True)

    if count == 0:
        return render_reset_page("start", status=400, error="You have no course history to reset.")

    if request.form.get("confirm") != "yes":
        return render_reset_page("confirm")

    try:
        deleted = model.reset_history(student.user_id)
    except DataSourceError:
        logger.exception("Could not reset the course history")
        return render_reset_page("start", status=500, error="The history could not be reset. Nothing was deleted.")

    save_audit_entry(HISTORY_RESET, "student", str(student.user_id), str(deleted) + " records deleted")
    event_key = "history-reset-" + str(student.user_id) + "-" + get_server_time().strftime("%Y-%m-%d %H:%M:%S")
    send_event("HISTORY_RESET", student.user_id, event_key, {"count": deleted})

    flash("Your course history was reset. " + str(deleted) + " records were deleted.")
    return redirect(url_for("history.show_reset_page"))


def render_reset_page(step: str, status: int = 200, error: str = "", cancelled: bool = False,
                      load_failed: bool = False):
    """The reset page. step is "start" (the button) or "confirm" (the question)."""
    student = get_signed_in_user()
    count = 0
    if not load_failed:
        try:
            count = HistoryResetModel(current_app.config["DATA_DIR"]).count_history(student.user_id)
        except DataSourceError:
            logger.exception("Could not read the course history")
            load_failed = True
            status = 500

    page = render_template("history/reset.html", step=step, count=count, error=error,
                           cancelled=cancelled, load_failed=load_failed, retry_url=request.path)
    return page, status
