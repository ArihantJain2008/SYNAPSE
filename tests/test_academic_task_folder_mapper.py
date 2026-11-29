from pathlib import Path

import pytest

from services.academic_task_folder_mapper import (
    AcademicTaskFolderMapper,
)


@pytest.fixture
def assignments_root(tmp_path: Path) -> Path:
    """
    Build a temporary academic directory structure.
    Nothing here touches the user's real Assignments directory.
    """
    root = tmp_path / "Assignments"

    # Year / semester / subjects
    ai = root / "1ST YEAR" / "SEM 2" / "AI"
    java = root / "2ND YEAR" / "SEM 3" / "JAVA"
    python_subject = root / "2ND YEAR" / "SEM 3" / "Python"

    # Work folders
    (ai / "Assignment 1").mkdir(parents=True)
    (ai / "Assignmet 7").mkdir(parents=True)

    (java / "Assignment 1").mkdir(parents=True)
    (java / "CIA 3").mkdir(parents=True)

    (python_subject / "Assignment 10").mkdir(parents=True)

    return root


def make_task(
    title="Assignment 1",
    subject="AI",
    task_id=1,
):
    return {
        "task_id": task_id,
        "title": title,
        "task_type": "assignment",
        "metadata": {
            "extraction": {
                "course_or_subject": {
                    "value": subject,
                    "evidence": subject,
                },
                "title": {
                    "value": title,
                    "evidence": title,
                },
            }
        },
    }


def test_exact_assignment_folder_resolves(assignments_root):
    mapper = AcademicTaskFolderMapper(
        str(assignments_root)
    )

    task = make_task(
        title="Assignment 1",
        subject="AI",
    )

    result = mapper.preview_mapping(
        task,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert result.status == "preview_ready"
    assert result.resolution is not None
    assert result.resolution.status == "existing_work_folder"
    assert result.resolution.destination_path.endswith(
        "Assignment 1"
    )
    assert result.requires_confirmation is False


def test_typo_match_requires_confirmation(assignments_root):
    mapper = AcademicTaskFolderMapper(
        str(assignments_root)
    )

    task = make_task(
        title="Assignment 7",
        subject="AI",
    )

    result = mapper.preview_mapping(
        task,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert result.status == "confirmation_required"
    assert result.resolution.status == "fuzzy_match_suggestion"
    assert result.resolution.destination_path is None
    assert result.resolution.suggested_path is not None
    assert result.requires_confirmation is True


def test_missing_academic_context_is_rejected(assignments_root):
    mapper = AcademicTaskFolderMapper(
        str(assignments_root)
    )

    task = make_task()

    result = mapper.preview_mapping(
        task,
        academic_year=None,
        semester=None,
    )

    assert result.status == "context_required"
    assert result.resolution is None
    assert result.requires_confirmation is False


def test_missing_subject_requires_clarification(assignments_root):
    mapper = AcademicTaskFolderMapper(
        str(assignments_root)
    )

    task = make_task(subject=None)

    result = mapper.preview_mapping(
        task,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert result.status == "subject_required"
    assert result.resolution is None


def test_unrecognized_work_title_falls_back_to_subject(
    assignments_root,
):
    mapper = AcademicTaskFolderMapper(
        str(assignments_root)
    )

    task = make_task(
        title="Complete the task",
        subject="AI",
    )

    result = mapper.preview_mapping(
        task,
        academic_year="1ST YEAR",
        semester="SEM 2",
    )

    assert result.status == "preview_ready"
    assert result.resolution.status == "subject_resolved"
    destination = Path(result.resolution.destination_path)

    assert destination.parts[-3:] == (
        "1ST YEAR",
        "SEM 2",
        "AI",
    )


def test_python_assignment_10_does_not_match_other_number(
    assignments_root,
):
    mapper = AcademicTaskFolderMapper(
        str(assignments_root)
    )

    task = make_task(
        title="Assignment 10",
        subject="Python",
        task_id=10,
    )

    result = mapper.preview_mapping(
        task,
        academic_year="2ND YEAR",
        semester="SEM 3",
    )

    assert result.status == "preview_ready"
    assert result.resolution.status == "existing_work_folder"
    assert result.resolution.destination_path.endswith(
        "Assignment 10"
    )


def test_missing_semester_does_not_guess(assignments_root):
    mapper = AcademicTaskFolderMapper(
        str(assignments_root)
    )

    task = make_task(
        title="Assignment 1",
        subject="JAVA",
    )

    result = mapper.preview_mapping(
        task,
        academic_year="2ND YEAR",
        semester="SEM 4",
    )

    assert result.status == "resolution_failed"
    assert result.resolution.status == "semester_not_resolved"
    assert result.resolution.destination_path is None