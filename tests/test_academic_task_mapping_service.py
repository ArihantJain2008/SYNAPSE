import pytest
from pathlib import Path

from services.task_service import TaskService
from services.academic_task_mapping_service import AcademicTaskMappingService

from datetime import date

from services.academic_context_manager import AcademicContextManager

@pytest.fixture
def mapping_environment(tmp_path):
    assignments_root = tmp_path / "Assignments"

    # Existing SEM 2 test destination.
    sem2_folder = (
        assignments_root
        / "1ST YEAR"
        / "SEM 2"
        / "AI"
        / "Assignment 1"
    )
    sem2_folder.mkdir(parents=True)

    # SEM 4 destination for automatic-context integration tests.
    sem4_folder = (
        assignments_root
        / "2ND YEAR"
        / "SEM 4"
        / "AI"
        / "Assignment 1"
    )
    sem4_folder.mkdir(parents=True)

    database_path = tmp_path / "tasks_test.db"
    task_service = TaskService(db_path=str(database_path))

    mapping_service = AcademicTaskMappingService(
        task_service=task_service,
        assignments_root=str(assignments_root),
    )

    return {
        "task_service": task_service,
        "mapping_service": mapping_service,
        "assignments_root": assignments_root,
        "database_path": database_path,
        "target_folder": sem2_folder,
        "sem4_folder": sem4_folder,
    }


def create_ai_assignment(task_service, title="Assignment 1"):
    created = task_service.create_task(
        title=f"AI {title}",
        task_type="assignment",
        source="manual",
        description="Test academic assignment",
        metadata={
            "extraction": {
                "course_or_subject": {
                    "value": "AI",
                    "evidence": "Artificial Intelligence"
                },
                "title": {
                    "value": title,
                    "evidence": title
                },
                "instructions": [],
                "deadline": {
                    "value": None,
                    "evidence": None
                },
                "submission_method": {
                    "value": None,
                    "evidence": None
                },
                "required_files": [],
                "confidence": "high",
                "needs_clarification": False,
                "clarification_questions": [],
            }
        },
    )

    # Handle either a returned task ID or a returned task dictionary.
    if isinstance(created, dict):
        return created["task_id"]

    return created


def test_preview_task_maps_real_task_to_existing_folder(mapping_environment):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]
    target_folder = mapping_environment["target_folder"]

    task_id = create_ai_assignment(task_service)

    result = mapping_service.preview_task(
        task_id=task_id,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert result.task_id == task_id
    assert result.success is True
    assert result.mapping.status == "preview_ready"
    assert Path(result.mapping.resolution.destination_path) == target_folder


def test_preview_task_returns_failure_for_missing_task(mapping_environment):
    mapping_service = mapping_environment["mapping_service"]

    result = mapping_service.preview_task(
        task_id="nonexistent-task-id",
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert result.success is False
    assert result.mapping is None
    assert result.message == "Task not found."


def test_preview_multiple_tasks(mapping_environment):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]

    task_id_1 = create_ai_assignment(task_service, "Assignment 1")
    task_id_2 = create_ai_assignment(task_service, "Assignment 2")

    results = mapping_service.preview_tasks(
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert len(results) == 2
    assert {result.task_id for result in results} == {
        task_id_1,
        task_id_2,
    }


def test_preview_tasks_filters_by_task_type(mapping_environment):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]

    assignment_id = create_ai_assignment(task_service)

    exam_created = task_service.create_task(
        title="AI End Semester Examination",
        task_type="exam",
        source="manual",
        metadata={
            "extraction": {
                "course_or_subject": {
                    "value": "AI",
                    "evidence": "Artificial Intelligence"
                },
                "title": {
                    "value": "ESE",
                    "evidence": "End Semester Examination"
                },
            }
        },
    )

    exam_id = (
        exam_created["task_id"]
        if isinstance(exam_created, dict)
        else exam_created
    )

    results = mapping_service.preview_tasks(
        academic_year="1ST YEAR",
        semester="SEM 2",
        task_type="assignment",
    )

    assert len(results) == 1
    assert results[0].task_id == assignment_id
    assert results[0].task_id != exam_id


def test_mapping_service_does_not_modify_filesystem(mapping_environment):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]
    assignments_root = mapping_environment["assignments_root"]

    task_id = create_ai_assignment(task_service)

    before = sorted(
        str(path.relative_to(assignments_root))
        for path in assignments_root.rglob("*")
    )

    mapping_service.preview_task(
        task_id=task_id,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    after = sorted(
        str(path.relative_to(assignments_root))
        for path in assignments_root.rglob("*")
    )

    assert before == after


def test_mapping_service_does_not_change_task_record(mapping_environment):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]

    task_id = create_ai_assignment(task_service)

    before = task_service.get_task(task_id)

    mapping_service.preview_task(
        task_id=task_id,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    after = task_service.get_task(task_id)

    assert before == after  

def test_automatic_context_is_rejected_when_not_active(
    mapping_environment,
):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]

    task_id = create_ai_assignment(task_service)

    # Simulate the Context Manager refusing to activate
    # the future semester.
    mapping_service.context_manager.get_context_for_task = (
        lambda task_id: {
            "source": "current_context",
            "academic_year": None,
            "semester": None,
            "valid": False,
            "active": False,
            "status": "not_yet_active",
            "errors": [],
        }
    )

    result = mapping_service.preview_task(task_id=task_id)

    assert result.success is False
    assert result.mapping.status == "context_required"
    assert result.mapping.context["academic_year"] is None
    assert result.mapping.context["semester"] is None


def test_automatic_context_maps_active_semester(
    mapping_environment,
):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]
    sem4_folder = mapping_environment["sem4_folder"]

    task_id = create_ai_assignment(task_service)

    # Simulate SEM 4 being active.
    mapping_service.context_manager.get_context_for_task = (
        lambda task_id: {
            "source": "current_context",
            "academic_year": "2ND YEAR",
            "semester": "SEM 4",
            "valid": True,
            "active": True,
            "errors": [],
        }
    )

    result = mapping_service.preview_task(task_id=task_id)

    assert result.success is True
    assert result.mapping.status == "preview_ready"
    assert (
        Path(result.mapping.resolution.destination_path)
        == sem4_folder
    )
    assert result.mapping.context["academic_year"] == "2ND YEAR"
    assert result.mapping.context["semester"] == "SEM 4"


def test_explicit_context_takes_precedence_over_automatic_context(
    mapping_environment,
):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]
    sem2_folder = mapping_environment["target_folder"]

    task_id = create_ai_assignment(task_service)

    # Automatic context says SEM 4.
    mapping_service.context_manager.get_context_for_task = (
        lambda task_id: {
            "source": "current_context",
            "academic_year": "2ND YEAR",
            "semester": "SEM 4",
            "valid": True,
            "active": True,
            "errors": [],
        }
    )

    # Explicit context says SEM 2.
    result = mapping_service.preview_task(
        task_id=task_id,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert result.success is True
    assert (
        Path(result.mapping.resolution.destination_path)
        == sem2_folder
    )
    assert result.mapping.context["academic_year"] == "1ST YEAR"
    assert result.mapping.context["semester"] == "SEM 2"


def test_task_override_is_used_for_automatic_context(
    mapping_environment,
):
    task_service = mapping_environment["task_service"]
    mapping_service = mapping_environment["mapping_service"]
    sem2_folder = mapping_environment["target_folder"]

    task_id = create_ai_assignment(task_service)

    # Simulate an explicit task-level override.
    mapping_service.context_manager.get_context_for_task = (
        lambda requested_task_id: {
            "source": "task_override",
            "academic_year": "1ST YEAR",
            "semester": "SEM 2",
            "valid": True,
            "active": True,
            "errors": [],
        }
    )

    result = mapping_service.preview_task(task_id=task_id)

    assert result.success is True
    assert (
        Path(result.mapping.resolution.destination_path)
        == sem2_folder
    )
    assert result.mapping.context["academic_year"] == "1ST YEAR"
    assert result.mapping.context["semester"] == "SEM 2"