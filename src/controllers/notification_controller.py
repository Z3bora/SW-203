"""Notifications page (FR-18, UC-18): a user's in-app notifications and email preference."""
import logging
from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from controllers.auth import get_signed_in_user, permission_required
from models.csv_store import DataSourceError
from models.notification_model import NotificationError, NotificationModel

logger = logging.getLogger(__name__)

notification_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


def get_server_time() -> datetime:
    """The server clock. Tests can fix it with the FIXED_NOW setting."""
    return current_app.config.get("FIXED_NOW") or datetime.now()


def get_notification_model() -> NotificationModel:
    """The model with the app's email gateway (tests can replace it with EMAIL_SENDER)."""
    return NotificationModel(current_app.config["DATA_DIR"], current_app.config.get("EMAIL_SENDER"))


def send_event(event_type: str, user_id: int, event_key: str, values: dict) -> None:
    """Notify a user about an event. A failure is logged and never stops the main action."""
    try:
        get_notification_model().notify(event_type, user_id, event_key, values, get_server_time())
    except DataSourceError:
        logger.exception("Could not store the notification")


@notification_bp.route("")
@permission_required("notifications", "view")
def show_notifications():
    user = get_signed_in_user()
    model = get_notification_model()
    try:
        inbox = model.get_inbox(user.user_id)
        email_enabled = model.is_email_enabled(user.user_id)
    except DataSourceError:
        logger.exception("Could not load the notifications")
        return show_load_error()

    unread = 0
    for item in inbox:
        if not item.is_read:
            unread = unread + 1
    return render_template("notifications/list.html", inbox=inbox, unread=unread,
                           email_enabled=email_enabled, load_failed=False)


@notification_bp.route("/<int:notification_id>/read", methods=["POST"])
@permission_required("notifications", "view")
def mark_as_read(notification_id: int):
    user = get_signed_in_user()
    try:
        get_notification_model().mark_as_read(user.user_id, notification_id)
    except NotificationError as error:
        flash(str(error))
    except DataSourceError:
        logger.exception("Could not update the notification")
        return show_load_error()
    return redirect(url_for("notifications.show_notifications"))


@notification_bp.route("/preferences", methods=["POST"])
@permission_required("notifications", "view")
def save_preferences():
    user = get_signed_in_user()
    email_enabled = request.form.get("email_enabled") == "yes"
    try:
        get_notification_model().set_email_enabled(user.user_id, email_enabled)
    except DataSourceError:
        logger.exception("Could not save the email preference")
        return show_load_error()

    flash("Email notifications are now " + ("on." if email_enabled else "off."))
    return redirect(url_for("notifications.show_notifications"))


def show_load_error():
    retry_url = url_for("notifications.show_notifications")
    return render_template("notifications/list.html", load_failed=True, retry_url=retry_url), 500
