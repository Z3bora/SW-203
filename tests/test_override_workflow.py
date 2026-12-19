import shutil
from pathlib import Path
import pytest

from models.override_model import OverrideModel, OverrideValidationError


def _setup_data_dir(tmp_path: Path) -> str:
    real_data = Path(__file__).resolve().parent.parent / "src" / "data"
    for name in ("courses.csv", "sections.csv", "meeting_times.csv", "terms.csv","users.csv", "override_requests.csv","prerequisites.csv",):
        src = real_data / name
        if src.exists():
            shutil.copy(src, tmp_path / name)
    (tmp_path / "override_requests.csv").write_text(
        "request_id,student_id,section_id,advisor_id,override_type,justification,status,submitted_at,decided_at,decision_comment\n",
        encoding="utf-8",
    )
    return str(tmp_path)


def test_submit_and_approve_override(tmp_path: Path):
    data_dir = _setup_data_dir(tmp_path)
    model = OverrideModel(data_dir)
    # Use the first valid section ID from sections.csv
    first_line = (tmp_path / "sections.csv").read_text(encoding="utf-8").splitlines()[1]
    valid_section_id = int(first_line.split(",")[0])

    req = model.submit_request(
        student_id=1001,
        section_id=valid_section_id,
        override_type="PREREQUISITE WAIVER",
        justification="Completed equivalent course elsewhere.",
    )
    assert req.status == "PENDING"

    decided = model.decide_request(req.request_id, advisor_id=2001, decision="APPROVED", comment="Approved.")
    assert decided.status == "APPROVED"
    assert decided.decision_comment == "Approved."


def test_rejects_blank_justification(tmp_path: Path):
    data_dir = _setup_data_dir(tmp_path)
    model = OverrideModel(data_dir)
    first_line = (tmp_path / "sections.csv").read_text(encoding="utf-8").splitlines()[1]
    valid_section_id = int(first_line.split(",")[0])

    with pytest.raises(OverrideValidationError, match="Justification is required"):
        model.submit_request(1001, valid_section_id, "PREREQUISITE WAIVER", "   ")


def test_blocks_duplicate_active_request(tmp_path: Path):
    data_dir = _setup_data_dir(tmp_path)
    model = OverrideModel(data_dir)
    first_line = (tmp_path / "sections.csv").read_text(encoding="utf-8").splitlines()[1]
    valid_section_id = int(first_line.split(",")[0])

    model.submit_request(1001, valid_section_id, "PREREQUISITE WAIVER", "First request.")
    with pytest.raises(OverrideValidationError, match="already exists"):
        model.submit_request(1001, valid_section_id, "LATE REGISTRATION", "Second request.")


def test_rejects_nonexistent_section(tmp_path: Path):
    data_dir = _setup_data_dir(tmp_path)
    model = OverrideModel(data_dir)

    with pytest.raises(OverrideValidationError, match="unavailable"):
        model.submit_request(1001, 999999, "LATE REGISTRATION", "Valid reason.")