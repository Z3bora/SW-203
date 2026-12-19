from models.schedule_model import DraftSchedule, ScheduleSection


def _section(section_id, course_id, code, credits, status="OPEN"):
    return ScheduleSection(
        section_id=section_id,
        section_number=f"S{section_id}",
        course_id=course_id,
        course_code=code,
        course_name=f"Course {code}",
        term_id=1,
        credit_hours=credits,
        status=status,
        max_capacity=30,
        enrolled_count=10,
        meetings=(),
    )


def test_ac08_1_sums_valid_distinct_courses():
    draft = DraftSchedule(term_id=1)
    draft.add_section(_section(1, 101, "CSAI 201", 3))
    draft.add_section(_section(2, 102, "CSAI 202", 3))
    draft.add_section(_section(3, 103, "CSAI 203", 4))
    summary = draft.evaluate()
    assert summary.total_credits == 10
    assert summary.incomplete_credits is False


def test_ac08_2_remove_section_recalculates_total():
    draft = DraftSchedule(term_id=1)
    draft.add_section(_section(1, 101, "CSAI 201", 3))
    draft.add_section(_section(2, 102, "CSAI 202", 3))
    draft.add_section(_section(3, 103, "CSAI 203", 4))
    res = draft.remove_section(3)
    assert res.ok is True
    assert res.summary.total_credits == 6


def test_ac08_3_missing_or_zero_credits_marks_incomplete():
    draft = DraftSchedule(term_id=1)
    draft.add_section(_section(1, 101, "CSAI 201", 3))
    draft.add_section(_section(2, 102, "MATH 201", None))
    summary = draft.evaluate()
    assert summary.incomplete_credits is True
    assert summary.total_credits is None
    assert summary.status == "Has warnings"
    assert any("MATH 201" in w.message for w in summary.warnings)


def test_empty_draft_has_zero_credits():
    draft = DraftSchedule(term_id=1)
    summary = draft.evaluate()
    assert summary.total_credits == 0
    assert summary.incomplete_credits is False