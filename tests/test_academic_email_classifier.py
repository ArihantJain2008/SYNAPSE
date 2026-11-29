import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.academic_email_classifier import classify_message


TEST_CASES = [
    (
        {"sender": "professor@christuniversity.in",
         "subject": "Assignment submission deadline"},
        "assignment"
    ),
    (
        {"sender": "examcell@christuniversity.in",
         "subject": "Mid Semester Examination Schedule"},
        "assessment"
    ),
    (
        {"sender": "college@christuniversity.in",
         "subject": "Important announcement for students"},
        "announcement"
    ),
    (
        {"sender": "faculty@christuniversity.in",
         "subject": "Lecture notes and study material"},
        "course_material"
    ),
    (
        {"sender": "faculty@christuniversity.in",
         "subject": "Class cancelled tomorrow"},
        "schedule_change"
    ),
    (
        {"sender": "office@christuniversity.in",
         "subject": "Fee payment information"},
        "general_college"
    ),
    (
        {"sender": "someone@example.com",
         "subject": "Weekend photography"},
        "other"
    ),

    # Completed result notifications must not become upcoming assessments.
    (
        {"sender": "nptel@example.com",
         "subject": "Your NPTEL exam results are out"},
        "other"
    ),
    (
        {"sender": "examcell@example.com",
         "subject": "Exam results have been declared"},
        "other"
    ),
    (
        {"sender": "college@example.com",
         "subject": "Your marks have been published"},
        "other"
    ),

    # Genuine upcoming exams must still be detected.
    (
        {"sender": "examcell@example.com",
         "subject": "Your Java midterm exam is scheduled for 25 November"},
        "assessment"
    ),
    (
        {"sender": "examcell@example.com",
         "subject": "Upcoming examination schedule"},
        "assessment"
    ),

        # Academic opportunities and events that were previously missed.
    (
        {
            "sender": "events@christuniversity.in",
            "subject": "KALEIDO 2026 | Warped Realities - Register Now!"
        },
        "academic_opportunity"
    ),
    (
        {
            "sender": "nptel@example.com",
            "subject": "What Would You Like to Learn Next? Share Your Interest in New NPTEL Courses"
        },
        "course_update"
    ),
    (
        {
            "sender": "careers@college.edu",
            "subject": "Internship opportunities for undergraduate students"
        },
        "academic_opportunity"
    ),
    (
        {
            "sender": "hackathon@college.edu",
            "subject": "Register for the National Student Hackathon"
        },
        "academic_opportunity"
    ),
    (
        {
            "sender": "events@college.edu",
            "subject": "Workshop registration open for students"
        },
        "academic_opportunity"
    ),
    (
        {
            "sender": "faculty@college.edu",
            "subject": "Guest lecture registration now open"
        },
        "academic_opportunity"
    ),
]


def main():
    print("Testing academic email classifier...\n")

failures = []

for message, expected in TEST_CASES:
    result = classify_message(message)
    actual = result["category"]

    if actual == expected:
        print(f"PASS: {expected}")
    else:
        print(
            f"FAIL: Expected {expected}, got {actual} "
            f"— Subject: {message.get('subject', '')}"
        )
        failures.append({
            "subject": message.get("subject", ""),
            "expected": expected,
            "actual": actual
        })

if failures:
    print(f"\n{len(failures)} test(s) failed.")
else:
    print("\nAll classification cases passed.")

    # Verify that message bodies are not used.
    first = classify_message({
        "sender": "professor@christuniversity.in",
        "subject": "Assignment submission",
        "body": "This is unrelated private content."
    })

    second = classify_message({
        "sender": "professor@christuniversity.in",
        "subject": "Assignment submission",
        "body": "Completely different content."
    })

    assert first == second

    # Validate input handling.
    try:
        classify_message("invalid")
        raise AssertionError("Invalid input was accepted.")
    except TypeError:
        pass

    print("\nBody independence: PASSED")
    print("Input validation: PASSED")
    print("All classifier tests passed.")


if __name__ == "__main__":
    main()
