import unittest

from services.gmail_task_integration_service import (
    GmailTaskIntegrationService,
)


class FakeProcessingService:
    def __init__(self, messages):
        self.messages = messages
        self.calls = []

    def process_recent_messages(self, max_results=10):
        self.calls.append(max_results)
        return {
            "total_messages": len(self.messages),
            "body_counts": {},
            "messages": self.messages,
        }


class FakeExtractor:
    def __init__(self, result=None, error=None):
        self.result = result or {}
        self.error = error
        self.calls = []

    def extract(self, message):
        self.calls.append(message)

        if self.error:
            raise self.error

        return self.result


class FakeTaskService:
    def __init__(self):
        self.tasks = []
        self.created = []
        self.status_updates = []

    def list_tasks(self, status=None, task_type=None):
        return list(self.tasks)

    def create_task(self, **kwargs):
        task = {
            "task_id": f"fake-{len(self.created) + 1}",
            "status": "detected",
            **kwargs,
        }
        self.created.append(task)
        self.tasks.append(task)
        return task

    def update_status(self, task_id, new_status):
        self.status_updates.append((task_id, new_status))

        for task in self.tasks:
            if task["task_id"] == task_id:
                task["status"] = new_status
                return task

        raise ValueError("Task not found")


def make_message(
    message_id="gmail-001",
    category="assignment",
    subject="Java JDBC Assignment",
    body="Create a Java program.",
    body_status="retrieved",
    body_truncated=False,
    review_required=False,
):
    return {
        "id": message_id,
        "thread_id": f"thread-{message_id}",
        "sender": "teacher@example.edu",
        "subject": subject,
        "date": "2026-11-20",
        "category": category,
        "confidence": 0.95,
        "requires_body": False,
        "body": body,
        "body_format": "plain",
        "body_truncated": body_truncated,
        "body_status": body_status,
        "review_required": review_required,
    }


def make_extraction(
    title="Java JDBC Assignment",
    subject="Java",
    deadline="20 November 2026",
    instructions=None,
    needs_clarification=False,
    questions=None,
    confidence="high",
):
    instructions = instructions or [
        {
            "value": "Create a Java program.",
            "evidence": "Create a Java program.",
        }
    ]

    return {
        "course_or_subject": {
            "value": subject,
            "evidence": "Java JDBC Assignment",
        },
        "title": {
            "value": title,
            "evidence": "Java JDBC Assignment",
        },
        "instructions": instructions,
        "deadline": {
            "value": deadline,
            "evidence": "Submit by 20 November 2026.",
        } if deadline else {"value": None, "evidence": None},
        "submission_method": {
            "value": "Google Classroom",
            "evidence": "Upload to Google Classroom.",
        },
        "required_files": [],
        "important_dates": [],
        "confidence": confidence,
        "needs_clarification": needs_clarification,
        "clarification_questions": questions or [],
    }


class GmailTaskIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.processing = FakeProcessingService([make_message()])
        self.extractor = FakeExtractor(make_extraction())
        self.tasks = FakeTaskService()

        self.service = GmailTaskIntegrationService(
            processing_service=self.processing,
            extractor=self.extractor,
            task_service=self.tasks,
        )

    def test_assignment_creates_detected_task(self):
        report = self.service.process_recent_messages()

        self.assertEqual(report["created"], 1)
        self.assertEqual(len(self.tasks.created), 1)

        task = self.tasks.created[0]
        self.assertEqual(task["task_type"], "assignment")
        self.assertEqual(task["source"], "gmail")
        self.assertEqual(task["source_id"], "gmail-001")
        self.assertEqual(task["status"], "detected")

    def test_assessment_creates_exam_task(self):
        self.processing.messages = [
            make_message(category="assessment", subject="Java Midterm")
        ]

        report = self.service.process_recent_messages()

        self.assertEqual(report["created"], 1)
        self.assertEqual(self.tasks.created[0]["task_type"], "exam")

    def test_duplicate_gmail_message_does_not_create_duplicate(self):
        self.service.process_recent_messages()
        report = self.service.process_recent_messages()

        self.assertEqual(report["created"], 0)
        self.assertEqual(report["duplicates"], 1)
        self.assertEqual(len(self.tasks.created), 1)

    def test_truncated_message_is_skipped_and_review_counted(self):
        self.processing.messages = [
            make_message(body_truncated=True, review_required=True)
        ]

        report = self.service.process_recent_messages()

        self.assertEqual(report["created"], 0)
        self.assertEqual(report["review_required"], 1)
        self.assertEqual(len(self.extractor.calls), 0)

    def test_non_task_category_is_skipped(self):
        self.processing.messages = [
            make_message(category="announcement")
        ]

        report = self.service.process_recent_messages()

        self.assertEqual(report["created"], 0)
        self.assertEqual(report["skipped"], 1)
        self.assertEqual(len(self.extractor.calls), 0)

    def test_extraction_failure_does_not_crash_batch(self):
        self.processing.messages = [
            make_message(message_id="bad-001"),
            make_message(message_id="good-002"),
        ]

        class SelectiveExtractor:
            def extract(self, message):
                if message["id"] == "bad-001":
                    raise RuntimeError("Simulated extraction failure")
                return make_extraction()

        self.service.extractor = SelectiveExtractor()

        report = self.service.process_recent_messages()

        self.assertEqual(report["failed"], 1)
        self.assertEqual(report["created"], 1)
        self.assertEqual(len(self.tasks.created), 1)

    def test_ambiguous_extraction_creates_clarification_task(self):
        self.extractor.result = make_extraction(
            deadline=None,
            needs_clarification=True,
            questions=["Which submission format is required?"],
            confidence="low",
        )

        report = self.service.process_recent_messages()

        self.assertEqual(report["created"], 1)
        self.assertEqual(
            self.tasks.status_updates,
            [("fake-1", "needs_clarification")],
        )

    def test_missing_body_is_skipped(self):
        self.processing.messages = [
            make_message(body="", body_status="empty")
        ]

        report = self.service.process_recent_messages()

        self.assertEqual(report["created"], 0)
        self.assertEqual(report["skipped"], 1)
        self.assertEqual(len(self.extractor.calls), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
