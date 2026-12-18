"""Notifications (FR-18, UC-18): in-app and email messages sent when a business event happens."""
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional

from models.audit_log_model import NOTIFICATION_FAILED, AuditLogModel
from models.csv_store import DataSourceError, append_row, read_rows, write_rows
from models.user_model import UserModel

NOTIFICATIONS_FILE = "notifications.csv"
NOTIFICATION_COLUMNS = [
    "notification_id", "user_id", "event_type", "event_key", "channel", "subject",
    "message", "created_at", "sent_at", "delivery_status", "retry_count", "is_read",
]
PREFERENCES_FILE = "notification_preferences.csv"
PREFERENCE_COLUMNS = ["user_id", "email_enabled"]
OUTBOX_FILE = "email_outbox.csv"
OUTBOX_COLUMNS = ["sent_at", "to", "subject", "message"]

MAX_EMAIL_RETRIES = 2  # one try plus up to two retries
TIME_FORMAT = "%Y-%m-%d %H:%M"

# Message templates for each event type.
TEMPLATES = {
    "REGISTRATION_WINDOW_ADDED": (
        "Registration window for {term}",
        "Registration for {term} opens on {opens} and closes on {closes} "
        "for students with {credits} earned credits.",
    ),
    "HISTORY_RESET": (
        "Your course history was reset",
        "{count} completed-course records were deleted from your history.",
    ),
}


@dataclass
class Notification:
    notification_id: int
    user_id: int
    event_type: str
    event_key: str
    channel: str          # IN_APP or EMAIL
    subject: str
    message: str
    created_at: str
    sent_at: str
    delivery_status: str  # DELIVERED, SENT or FAILED
    retry_count: int
    is_read: bool


class NotificationError(Exception):
    """A notification action was refused. The message tells the user why."""


class NotificationModel:
    def __init__(self, data_dir: str, email_sender: Optional[Callable] = None) -> None:
        self.data_dir = data_dir
        self.email_sender = email_sender or self.write_to_outbox

    # ================= sending =================

    def notify(self, event_type: str, user_id: int, event_key: str, values: dict,
               now: datetime) -> List[Notification]:
        """Send one event to one user. Returns the stored notifications (empty for a duplicate)."""
        subject_template, message_template = TEMPLATES[event_type]
        subject = subject_template.format(**values)
        message = message_template.format(**values)
        time_text = now.strftime(TIME_FORMAT)

        if self.already_sent(user_id, event_key):
            return []

        user = UserModel(self.data_dir).find_user_by_id(user_id)
        if user is None or not user.is_active:
            failed = self.save(user_id, event_type, event_key, "IN_APP", subject,
                               "Invalid recipient: " + message, time_text, "", "FAILED", 0)
            self.log_failure(failed, "invalid recipient")
            return [failed]

        sent = [self.save(user_id, event_type, event_key, "IN_APP", subject, message,
                          time_text, time_text, "DELIVERED", 0)]

        if self.is_email_enabled(user_id):
            sent.append(self.send_email(user.email, user_id, event_type, event_key,
                                        subject, message, time_text))
        return sent

    def send_email(self, email: str, user_id: int, event_type: str, event_key: str,
                   subject: str, message: str, time_text: str) -> Notification:
        """Try the email gateway, retry on failure, and store the result."""
        retries = 0
        while True:
            try:
                self.email_sender(email, subject, message, time_text)
                return self.save(user_id, event_type, event_key, "EMAIL", subject, message,
                                 time_text, time_text, "SENT", retries)
            except Exception:
                if retries == MAX_EMAIL_RETRIES:
                    failed = self.save(user_id, event_type, event_key, "EMAIL", subject, message,
                                       time_text, "", "FAILED", retries)
                    self.log_failure(failed, "email failed after " + str(retries) + " retries")
                    return failed
                retries = retries + 1

    def write_to_outbox(self, email: str, subject: str, message: str, time_text: str) -> None:
        """Stand-in email gateway: the email is written to email_outbox.csv."""
        append_row(self.data_dir, OUTBOX_FILE, OUTBOX_COLUMNS,
                   {"sent_at": time_text, "to": email, "subject": subject, "message": message})

    def log_failure(self, notification: Notification, reason: str) -> None:
        AuditLogModel(self.data_dir).add_entry(
            NOTIFICATION_FAILED, notification.user_id, "notification",
            str(notification.notification_id), reason,
        )

    # ================= reading =================

    def get_all(self) -> List[Notification]:
        """Every stored notification. A missing file means none were sent yet."""
        if not os.path.exists(os.path.join(self.data_dir, NOTIFICATIONS_FILE)):
            return []
        notifications = []
        try:
            for row in read_rows(self.data_dir, NOTIFICATIONS_FILE):
                notifications.append(Notification(
                    notification_id=int(row["notification_id"]),
                    user_id=int(row["user_id"]),
                    event_type=row["event_type"],
                    event_key=row["event_key"],
                    channel=row["channel"],
                    subject=row["subject"],
                    message=row["message"],
                    created_at=row["created_at"],
                    sent_at=row["sent_at"],
                    delivery_status=row["delivery_status"],
                    retry_count=int(row["retry_count"]),
                    is_read=row["is_read"] == "yes",
                ))
        except (KeyError, ValueError, TypeError) as error:
            raise DataSourceError(NOTIFICATIONS_FILE + " has a missing column or a bad value") from error
        return notifications

    def get_inbox(self, user_id: int) -> List[Notification]:
        """The user's delivered in-app notifications, newest first."""
        inbox = []
        for item in self.get_all():
            if item.user_id == user_id and item.channel == "IN_APP" and item.delivery_status == "DELIVERED":
                inbox.append(item)
        inbox.sort(key=lambda item: item.notification_id, reverse=True)
        return inbox

    def count_unread(self, user_id: int) -> int:
        count = 0
        for item in self.get_inbox(user_id):
            if not item.is_read:
                count = count + 1
        return count

    def already_sent(self, user_id: int, event_key: str) -> bool:
        for item in self.get_all():
            if item.user_id == user_id and item.event_key == event_key:
                return True
        return False

    # ================= changing =================

    def mark_as_read(self, user_id: int, notification_id: int) -> None:
        """Mark one of the user's own notifications as read."""
        notifications = self.get_all()
        found = False
        for item in notifications:
            if item.notification_id == notification_id and item.user_id == user_id:
                item.is_read = True
                found = True
        if not found:
            raise NotificationError("Unknown notification.")
        self.save_all(notifications)

    def read_preferences(self) -> Dict[int, bool]:
        """Email on or off for each user in notification_preferences.csv."""
        preferences = {}
        try:
            for row in read_rows(self.data_dir, PREFERENCES_FILE):
                preferences[int(row["user_id"])] = row["email_enabled"].strip().lower() == "yes"
        except (KeyError, ValueError, AttributeError) as error:
            raise DataSourceError(PREFERENCES_FILE + " has a missing column or a bad value") from error
        return preferences

    def is_email_enabled(self, user_id: int) -> bool:
        """The user's email preference. A user with no row gets in-app only."""
        return self.read_preferences().get(user_id, False)

    def set_email_enabled(self, user_id: int, enabled: bool) -> None:
        preferences = self.read_preferences()
        preferences[user_id] = enabled
        rows = []
        for one_user in sorted(preferences):
            rows.append({"user_id": str(one_user), "email_enabled": "yes" if preferences[one_user] else "no"})
        write_rows(self.data_dir, PREFERENCES_FILE, PREFERENCE_COLUMNS, rows)

    # ================= saving =================

    def save(self, user_id: int, event_type: str, event_key: str, channel: str, subject: str,
             message: str, created_at: str, sent_at: str, status: str, retries: int) -> Notification:
        """Add one notification row and return it."""
        notification = Notification(
            notification_id=self.next_id(), user_id=user_id, event_type=event_type,
            event_key=event_key, channel=channel, subject=subject, message=message,
            created_at=created_at, sent_at=sent_at, delivery_status=status,
            retry_count=retries, is_read=False,
        )
        append_row(self.data_dir, NOTIFICATIONS_FILE, NOTIFICATION_COLUMNS, to_row(notification))
        return notification

    def save_all(self, notifications: List[Notification]) -> None:
        rows = []
        for item in notifications:
            rows.append(to_row(item))
        write_rows(self.data_dir, NOTIFICATIONS_FILE, NOTIFICATION_COLUMNS, rows)

    def next_id(self) -> int:
        biggest = 0
        for item in self.get_all():
            if item.notification_id > biggest:
                biggest = item.notification_id
        return biggest + 1


def to_row(item: Notification) -> dict:
    """A notification as a CSV row."""
    return {
        "notification_id": str(item.notification_id),
        "user_id": str(item.user_id),
        "event_type": item.event_type,
        "event_key": item.event_key,
        "channel": item.channel,
        "subject": item.subject,
        "message": item.message,
        "created_at": item.created_at,
        "sent_at": item.sent_at,
        "delivery_status": item.delivery_status,
        "retry_count": str(item.retry_count),
        "is_read": "yes" if item.is_read else "no",
    }
