import json
import pytest

from services.academic_context_manager import AcademicContextManager


@pytest.fixture
def context_config(tmp_path):
    config_path = tmp_path / "academic_context.json"

    config = {
        "version": 1,
        "current_context": {
            "academic_year": "2ND YEAR",
            "semester": "SEM 4",
            "effective_from": "2026-12-01",
        },
        "semester_subjects": {
            "2ND YEAR": {
                "SEM 4": [
                    "Python",
                    "JAVA",
                    "Computer Network",
                ]
            }
        },
        "task_overrides": {},
        "settings": {
            "allow_automatic_context": False,
            "allow_fuzzy_subject_matching": False,
            "require_confirmation_for_uncertain_context": True,
        },
    }

    config_path.write_text(
        json.dumps(config, indent=2),
        encoding="utf-8",
    )

    return config_path


@pytest.fixture
def manager(context_config):
    return AcademicContextManager(str(context_config))


def test_get_current_context(manager):
    context = manager.get_current_context()

    assert context["academic_year"] == "2ND YEAR"
    assert context["semester"] == "SEM 4"
    assert context["effective_from"] == "2026-12-01"


def test_valid_year_semester_combination(manager):
    result = manager.validate_context("2ND YEAR", "SEM 4")

    assert result["valid"] is True
    assert result["errors"] == []


@pytest.mark.parametrize(
    ("year", "semester"),
    [
        ("1ST YEAR", "SEM 3"),
        ("2ND YEAR", "SEM 1"),
        ("3RD YEAR", "SEM 4"),
        ("4TH YEAR", "SEM 6"),
    ],
)
def test_invalid_year_semester_combination(manager, year, semester):
    result = manager.validate_context(year, semester)

    assert result["valid"] is False
    assert result["errors"]


def test_missing_context_is_rejected(manager):
    result = manager.validate_context(None, None)

    assert result["valid"] is False
    assert len(result["errors"]) == 2


def test_get_subjects(manager):
    subjects = manager.get_subjects()

    assert subjects == [
        "Python",
        "JAVA",
        "Computer Network",
    ]


def test_exact_subject_match(manager):
    result = manager.match_subject("Python")

    assert result["matched"] is True
    assert result["subject"] == "Python"
    assert result["status"] == "exact_match"


def test_normalized_exact_subject_match(manager):
    result = manager.match_subject("computer-network")

    assert result["matched"] is True
    assert result["subject"] == "Computer Network"


def test_unknown_subject_does_not_fuzzy_match(manager):
    result = manager.match_subject("Pythn")

    assert result["matched"] is False
    assert result["subject"] is None
    assert result["status"] == "subject_not_found"
    assert result["alternatives"] == [
        "Python",
        "JAVA",
        "Computer Network",
    ]


def test_empty_subject_requires_clarification(manager):
    result = manager.match_subject("")

    assert result["matched"] is False
    assert result["status"] == "subject_required"


def test_unknown_task_override_returns_none(manager):
    assert manager.get_task_override("unknown-task") is None


def test_explicit_task_override(manager):
    manager.config["task_overrides"]["task-123"] = {
        "academic_year": "1ST YEAR",
        "semester": "SEM 2",
        "subject": "AI",
    }

    result = manager.get_task_override("task-123")

    assert result["academic_year"] == "1ST YEAR"
    assert result["semester"] == "SEM 2"
    assert result["subject"] == "AI"


def test_valid_task_override_context(manager):
    manager.config["task_overrides"]["task-123"] = {
        "academic_year": "1ST YEAR",
        "semester": "SEM 2",
        "subject": "AI",
    }

    result = manager.get_context_for_task("task-123")

    assert result["source"] == "task_override"
    assert result["valid"] is True
    assert result["academic_year"] == "1ST YEAR"
    assert result["semester"] == "SEM 2"
    assert result["subject"] == "AI"


def test_invalid_task_override_is_not_accepted(manager):
    manager.config["task_overrides"]["task-123"] = {
        "academic_year": "1ST YEAR",
        "semester": "SEM 4",
        "subject": "AI",
    }

    result = manager.get_context_for_task("task-123")

    assert result["source"] == "task_override"
    assert result["valid"] is False
    assert result["errors"]


def test_setting_retrieval(manager):
    assert manager.get_setting(
        "allow_automatic_context"
    ) is False


def test_missing_config_file(tmp_path):
    missing_path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError):
        AcademicContextManager(str(missing_path))


def test_invalid_json(tmp_path):
    config_path = tmp_path / "invalid.json"
    config_path.write_text("{ invalid json", encoding="utf-8")

    with pytest.raises(ValueError):
        AcademicContextManager(str(config_path))


def test_missing_config_keys(tmp_path):
    config_path = tmp_path / "incomplete.json"
    config_path.write_text(
        json.dumps({"version": 1}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        AcademicContextManager(str(config_path))

from datetime import date


def test_context_is_not_active_before_effective_date(manager):
    result = manager.get_active_context(
        as_of=date(2026, 11, 30)
    )

    assert result["active"] is False
    assert result["status"] == "not_yet_active"
    assert result["context"] is None
    assert result["activation_date"] == "2026-12-01"


def test_context_activates_on_effective_date(manager):
    result = manager.get_active_context(
        as_of=date(2026, 12, 1)
    )

    assert result["active"] is True
    assert result["status"] == "active"
    assert result["context"]["academic_year"] == "2ND YEAR"
    assert result["context"]["semester"] == "SEM 4"


def test_context_remains_active_after_effective_date(manager):
    result = manager.get_active_context(
        as_of=date(2026, 12, 15)
    )

    assert result["active"] is True
    assert result["context"]["semester"] == "SEM 4"


def test_task_context_is_not_assigned_before_activation(manager):
    result = manager.get_context_for_task(
        task_id="task-without-override",
        as_of=date(2026, 11, 30),
    )

    assert result["valid"] is False
    assert result["active"] is False
    assert result["academic_year"] is None
    assert result["semester"] is None
    assert result["status"] == "not_yet_active"


def test_task_context_is_assigned_on_activation_date(manager):
    result = manager.get_context_for_task(
        task_id="task-without-override",
        as_of=date(2026, 12, 1),
    )

    assert result["valid"] is True
    assert result["active"] is True
    assert result["academic_year"] == "2ND YEAR"
    assert result["semester"] == "SEM 4"


def test_explicit_task_override_works_before_global_activation(manager):
    manager.config["task_overrides"]["old-sem-task"] = {
        "academic_year": "1ST YEAR",
        "semester": "SEM 2",
        "subject": "AI",
    }

    result = manager.get_context_for_task(
        task_id="old-sem-task",
        as_of=date(2026, 11, 30),
    )

    assert result["source"] == "task_override"
    assert result["valid"] is True
    assert result["active"] is True
    assert result["academic_year"] == "1ST YEAR"
    assert result["semester"] == "SEM 2"