"""Strategy Pattern for sorting course offerings (Pattern 1D, FR-21)."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List


class CourseSortStrategy(ABC):
    """Abstract strategy interface for sorting courses."""

    @abstractmethod
    def sort(self, courses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        raise NotImplementedError


class SortByCodeStrategy(CourseSortStrategy):
    def sort(self, courses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return sorted(courses, key=lambda c: str(c.get("code", "")).upper())


class SortByCreditsStrategy(CourseSortStrategy):
    def sort(self, courses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return sorted(
            courses,
            key=lambda c: (-float(c.get("credits", 0)), str(c.get("code", "")).upper()),
        )


class SortByTitleStrategy(CourseSortStrategy):
    def sort(self, courses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return sorted(courses, key=lambda c: str(c.get("title", "")).lower())


STRATEGIES: Dict[str, CourseSortStrategy] = {
    "code": SortByCodeStrategy(),
    "credits": SortByCreditsStrategy(),
    "title": SortByTitleStrategy(),
}


def get_sort_strategy(strategy_key: str) -> CourseSortStrategy:
    key = strategy_key.strip().lower()
    if key not in STRATEGIES:
        raise ValueError(f"Unsupported sort strategy '{strategy_key}'. Choose code, credits, or title.")
    return STRATEGIES[key]