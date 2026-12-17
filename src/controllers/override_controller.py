"""Routes for submitting and deciding advisor override requests (FR-17, UC-17)."""
import logging

from flask import Blueprint, current_app, render_template, request

from controllers.auth import get_signed_in_user, save_audit_entry, show_access_error
from models.csv_store import DataSourceError
from models.override_model import (
    OVERRIDE_SUBMITTED,
)