"""Reset Student History (FR-15, UC-15): delete a student's completed courses and grades."""
from typing import List

from models.csv_store import DataSourceError, read_rows, write_rows

HISTORY_FILE = "completed_courses.csv"
HISTORY_COLUMNS = ["student_id", "course_id", "term_id", "grade"]


class HistoryResetModel:
    def __init__(self, data_dir: str) -> None:
        self.data_dir = data_dir

    def count_history(self, student_id: int) -> int:
        """How many completed-course records the student has."""
        return len(self.find_rows(student_id))

    def reset_history(self, student_id: int) -> int:
        """Delete all the student's records and return how many were deleted."""
        all_rows = read_rows(self.data_dir, HISTORY_FILE)
        kept_rows = []
        for row in all_rows:
            if not self.belongs_to(row, student_id):
                kept_rows.append(row)

        deleted = len(all_rows) - len(kept_rows)
        if deleted > 0:
            write_rows(self.data_dir, HISTORY_FILE, HISTORY_COLUMNS, kept_rows)
        return deleted

    def find_rows(self, student_id: int) -> List[dict]:
        """The student's rows in the history file."""
        rows = []
        for row in read_rows(self.data_dir, HISTORY_FILE):
            if self.belongs_to(row, student_id):
                rows.append(row)
        return rows

    def belongs_to(self, row: dict, student_id: int) -> bool:
        """True when the row is the student's. A bad row is a data error."""
        try:
            return int(row["student_id"]) == student_id
        except (KeyError, ValueError, TypeError) as error:
            raise DataSourceError(HISTORY_FILE + " has a missing column or a bad student id") from error
