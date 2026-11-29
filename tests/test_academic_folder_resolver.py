from pathlib import Path

import pytest

from services.academic_folder_resolver import AcademicFolderResolver


@pytest.fixture
def assignments_root(tmp_path: Path) -> Path:
    """
    Build an isolated academic folder structure.

    These folders exist only inside pytest's temporary directory.
    """
    root = tmp_path / "Assignments"

    # Academic structure
    java = root / "2ND YEAR" / "SEM 3" / "JAVA"
    python_subject = root / "2ND YEAR" / "SEM 3" / "Python"

    # JAVA work folders
    (java / "Assignment 1").mkdir(parents=True)
    (java / "Assignment 2").mkdir()
    (java / "Assignment 3").mkdir()
    (java / "Assignment 6").mkdir()
    (java / "Assignmet 7").mkdir()  # Existing spelling mistake
    (java / "Assignment 4 & 5").mkdir()
    (java / "CIA 3").mkdir()
    (java / "CIA 4").mkdir()

    # Python work folders
    (python_subject / "Assignment 10").mkdir(parents=True)

    # Empty upcoming semester
    (root / "2ND YEAR" / "SEM 4").mkdir()

    return root


@pytest.fixture
def resolver(assignments_root: Path) -> AcademicFolderResolver:
    return AcademicFolderResolver(assignments_root)


def test_resolves_subject_without_work_name(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="JAVA",
        work_type="Assignment",
    )

    assert result.success is True
    assert result.status == "subject_resolved"
    assert result.subject == "JAVA"
    assert result.destination_path is not None


def test_resolves_exact_work_folder(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="JAVA",
        work_type="Assignment",
        work_name="Assignment 1",
    )

    assert result.success is True
    assert result.status == "existing_work_folder"
    assert result.destination_path is not None
    assert result.destination_path.endswith("Assignment 1")


def test_resolves_python_assignment_10(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="Python",
        work_type="Assignment",
        work_name="Assignment 10",
    )

    assert result.success is True
    assert result.status == "existing_work_folder"
    assert result.destination_path is not None
    assert result.destination_path.endswith("Assignment 10")


def test_typo_produces_suggestion_not_automatic_resolution(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="JAVA",
        work_type="Assignment",
        work_name="Assignment 7",
    )

    assert result.success is False
    assert result.status == "fuzzy_match_suggestion"

    # The resolver must not automatically select the folder.
    assert result.destination_path is None

    # But it should suggest the correctly numbered typo folder.
    assert result.suggested_path is not None
    assert result.suggested_path.endswith("Assignmet 7")

    assert len(result.alternatives) == 1
    assert "Assignmet 7" in result.alternatives[0]


def test_assignment_number_prevents_wrong_match(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="JAVA",
        work_type="Assignment",
        work_name="Assignment 7",
    )

    suggestions = result.alternatives

    # Assignment 7 must not be confused with other assignment numbers.
    assert all("Assignment 1 (" not in item for item in suggestions)
    assert all("Assignment 2 (" not in item for item in suggestions)
    assert all("Assignment 3 (" not in item for item in suggestions)
    assert all("Assignment 6 (" not in item for item in suggestions)


def test_assignment_1_does_not_match_assignment_10(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="JAVA",
        work_type="Assignment",
        work_name="Assignment 10",
    )

    # JAVA doesn't contain Assignment 10, so the resolver must not
    # redirect to Assignment 1 or any other numbered folder.
    assert result.status == "subject_resolved"
    assert result.destination_path is not None
    assert result.destination_path.endswith("JAVA")


def test_ambiguous_cia_request_requires_selection(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="JAVA",
        work_type="CIA",
        work_name="CIA",
    )

    assert result.success is False
    assert result.status == "ambiguous_work_folder"
    assert result.destination_path is None
    assert "CIA 3" in result.alternatives
    assert "CIA 4" in result.alternatives


def test_missing_semester_is_rejected(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 4",
        subject="JAVA",
        work_type="Assignment",
        work_name="Assignment 1",
    )

    assert result.success is False
    assert result.status == "subject_not_resolved"
    assert result.destination_path is None


def test_missing_subject_is_rejected(resolver):
    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="NonexistentSubject",
        work_type="Assignment",
        work_name="Assignment 1",
    )

    assert result.success is False
    assert result.status == "subject_not_resolved"
    assert result.destination_path is None


def test_resolver_does_not_create_requested_folder(resolver, assignments_root):
    requested_folder = (
        assignments_root
        / "2ND YEAR"
        / "SEM 3"
        / "JAVA"
        / "Assignment 999"
    )

    assert not requested_folder.exists()

    result = resolver.resolve(
        academic_year="2ND YEAR",
        semester="SEM 3",
        subject="JAVA",
        work_type="Assignment",
        work_name="Assignment 999",
    )

    # Resolution is read-only. It must not create anything.
    assert not requested_folder.exists()
    assert result.destination_path is not None