"""Flask Blueprint for Bonus FR-21 through FR-25 (Pattern 1A)."""
import os
from flask import Blueprint, current_app, jsonify, request

from controllers.current_student import current_student_id
from models.config_singleton import AppConfigSingleton
from models.csv_store import read_rows
from models.sorting_strategy import get_sort_strategy
from models.watchlist_repository import CsvWatchlistRepository

bonus_bp = Blueprint("bonus", __name__)


@bonus_bp.route("/api/health", methods=["GET"])
def health_check():
    """FR-25: Application readiness and health check."""
    data_dir = current_app.config["DATA_DIR"]
    return jsonify({
        "status": "ok",
        "data_dir_exists": os.path.isdir(data_dir),
        "blueprints": len(current_app.blueprints),
    }), 200


@bonus_bp.route("/api/courses/sorted", methods=["GET"])
def sorted_courses():
    """FR-21: Sort course offerings using Strategy Pattern."""
    strategy_key = request.args.get("sort", "code")
    try:
        strategy = get_sort_strategy(strategy_key)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    courses = read_rows(current_app.config["DATA_DIR"], "courses.csv")
    return jsonify({
        "strategy": strategy_key,
        "courses": strategy.sort(courses),
    }), 200


@bonus_bp.route("/api/credit-load", methods=["GET"])
def check_credit_load():
    """FR-24: Evaluate planned credit load using Singleton configuration."""
    raw = request.args.get("credits", "")
    try:
        credits = float(raw)
        result = AppConfigSingleton().evaluate_credit_load(credits)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result), 200


@bonus_bp.route("/api/watchlist", methods=["GET"])
def get_watchlist():
    """FR-22: List saved watchlist sections for current student."""
    student_id = current_student_id()
    if student_id is None:
        return jsonify({"error": "Sign in required."}), 401
    repo = CsvWatchlistRepository(current_app.config["DATA_DIR"])
    return jsonify({"student_id": student_id, "section_ids": repo.list_by_student(student_id)}), 200


@bonus_bp.route("/api/watchlist", methods=["POST"])
def add_watchlist_item():
    """FR-22: Add a section to the student's watchlist."""
    student_id = current_student_id()
    if student_id is None:
        return jsonify({"error": "Sign in required."}), 401
    data = request.get_json(silent=True) or {}
    try:
        section_id = int(data.get("section_id", 0))
        if section_id <= 0:
            raise ValueError("A valid positive section_id is required.")
        repo = CsvWatchlistRepository(current_app.config["DATA_DIR"])
        repo.add(student_id, section_id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"status": "added", "section_id": section_id}), 201


@bonus_bp.route("/api/watchlist/<int:section_id>", methods=["DELETE"])
def remove_watchlist_item(section_id: int):
    """FR-22: Remove a section from the student's watchlist."""
    student_id = current_student_id()
    if student_id is None:
        return jsonify({"error": "Sign in required."}), 401
    repo = CsvWatchlistRepository(current_app.config["DATA_DIR"])
    removed = repo.remove(student_id, section_id)
    if not removed:
        return jsonify({"error": f"Section {section_id} not found in watchlist."}), 404
    return jsonify({"status": "removed", "section_id": section_id}), 200