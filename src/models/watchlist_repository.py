"""Repository Pattern for personal student watchlist (Pattern 1C, FR-22)."""
import os
from abc import ABC, abstractmethod
from typing import Dict, List

from models.csv_store import read_rows, to_int, write_rows

WATCHLIST_FILE = "watchlist.csv"
WATCHLIST_COLUMNS = ["student_id", "section_id"]


class AbstractWatchlistRepository(ABC):
    @abstractmethod
    def list_by_student(self, student_id: int) -> List[int]:
        raise NotImplementedError

    @abstractmethod
    def add(self, student_id: int, section_id: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def remove(self, student_id: int, section_id: int) -> bool:
        raise NotImplementedError


class CsvWatchlistRepository(AbstractWatchlistRepository):
    """CSV-backed repository using the team's atomic csv_store helper."""

    def __init__(self, data_dir: str) -> None:
        self._data_dir = data_dir

    def _read_all(self) -> List[Dict[str, str]]:
        path = os.path.join(self._data_dir, WATCHLIST_FILE)
        if not os.path.exists(path):
            return []
        return read_rows(self._data_dir, WATCHLIST_FILE)

    def list_by_student(self, student_id: int) -> List[int]:
        return [
            to_int(row["section_id"], "section_id")
            for row in self._read_all()
            if to_int(row["student_id"], "student_id") == student_id
        ]

    def add(self, student_id: int, section_id: int) -> None:
        rows = self._read_all()
        exists = any(
            to_int(r["student_id"], "student_id") == student_id
            and to_int(r["section_id"], "section_id") == section_id
            for r in rows
        )
        if exists:
            raise ValueError(f"Section {section_id} is already in your watchlist.")
        rows.append({"student_id": str(student_id), "section_id": str(section_id)})
        write_rows(self._data_dir, WATCHLIST_FILE, WATCHLIST_COLUMNS, rows)

    def remove(self, student_id: int, section_id: int) -> bool:
        rows = self._read_all()
        filtered = [
            r for r in rows
            if not (
                to_int(r["student_id"], "student_id") == student_id
                and to_int(r["section_id"], "section_id") == section_id
            )
        ]
        if len(filtered) == len(rows):
            return False
        write_rows(self._data_dir, WATCHLIST_FILE, WATCHLIST_COLUMNS, filtered)
        return True