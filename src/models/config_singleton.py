"""Singleton configuration provider (Pattern 1D, FR-23)."""
import os
import threading
from typing import Optional


class AppConfigSingleton:
    """Thread-safe Singleton holding shared runtime configuration."""

    _instance: Optional["AppConfigSingleton"] = None
    _lock = threading.Lock()

    def __new__(cls) -> "AppConfigSingleton":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.data_dir = os.environ.get("PLANNER_DATA_DIR", os.path.join(base_dir, "data"))
        try:
            limit = int(os.environ.get("MAX_CREDITS_LIMIT", "18"))
            self.max_credits_limit = limit if limit > 0 else 18
        except ValueError:
            self.max_credits_limit = 18
        self.min_normal_credits = 12
        self._initialized = True

    def evaluate_credit_load(self, total_credits: float) -> dict:
        """Evaluate planned credit total against policy (FR-24)."""
        if total_credits < 0:
            raise ValueError("Credit total cannot be negative.")
        if total_credits < self.min_normal_credits:
            status = "UNDERLOAD"
            notice = "Planned credits are below the normal full-time load of 12 credits."
        elif total_credits <= self.max_credits_limit:
            status = "NORMAL"
            notice = "Planned credit load is within the allowed range."
        else:
            status = "OVERLOAD"
            notice = "Planned credits exceed the maximum limit. Submit an FR-17 credit-overload waiver."
        return {
            "total_credits": total_credits,
            "max_credits_limit": self.max_credits_limit,
            "status": status,
            "notice": notice,
        }