import pytest

from services.academic_folder_classifier import classify_work_folder


@pytest.mark.parametrize(
    "folder_name, expected",
    [
        # Assignments
        ("Assignment 1", "Assignment"),
        ("Assignmet 7", "Assignment"),
        ("written assignment", "Assignment"),
        ("Assignment_10", "Assignment"),

        # CIA
        ("CIA 3", "CIA"),
        ("CIA", "CIA"),
        ("CIA1", "CIA"),

        # ESE
        ("ESE2", "ESE"),
        ("ESE 1", "ESE"),
        ("ESE_2", "ESE"),

        # Practicals
        ("practical assignment", "Practical"),
        ("Python Practical 7", "Practical"),
        ("Lab 3", "Practical"),

        # Class activities
        ("class activity", "Class Activity"),
        ("class activity1", "Class Activity"),
        ("class assignment1", "Class Activity"),

        # Projects
        ("group_project", "Project"),
        ("Final Project", "Project"),

        # Practice
        ("practice 1", "Practice"),
        ("PRACTICE", "Practice"),

        # Quiz/test
        ("Quiz 1", "Quiz/Test"),
        ("Mid Test", "Quiz/Test"),

        # Notes
        ("Notes", "Notes"),
        ("Class Notes", "Notes"),

        # Ambiguous names must remain unclassified
        ("EmployeeIncomeManager", "Unclassified"),
        ("battleship", "Unclassified"),
        ("DevForge", "Unclassified"),
        ("Swing", "Unclassified"),
        ("Dictionary", "Unclassified"),
    ],
)
def test_classify_work_folder(folder_name, expected):
    assert classify_work_folder(folder_name) == expected
        