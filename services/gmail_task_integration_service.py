import re
from datetime import datetime, date, time, timedelta, timezone
from datetime import timezone


IST = timezone(timedelta(hours=5, minutes=30))


class GmailTaskIntegrationService:
    """
    Converts academic Gmail messages into TaskService tasks.

    Only assignments and assessments are converted into tasks.
    This service does not submit work or modify Gmail.
    """

    TASK_CATEGORIES = {
        "assignment": "assignment",
        "assessment": "exam",
    }

    def __init__(
        self,
        processing_service=None,
        extractor=None,
        task_service=None,
    ):
        if processing_service is None:
            from services.gmail_academic_processing_service import (
                GmailAcademicProcessingService,
            )
            processing_service = GmailAcademicProcessingService()

        if extractor is None:
            from services.academic_email_extractor import AcademicEmailExtractor
            extractor = AcademicEmailExtractor()

        if task_service is None:
            from services.task_service import TaskService
            task_service = TaskService()

        self.processing_service = processing_service
        self.extractor = extractor
        self.task_service = task_service

    @staticmethod
    def _value(fact):
        if isinstance(fact, dict):
            return fact.get("value")
        return fact

    @staticmethod
    def _metadata_value(fact):
        if isinstance(fact, dict):
            return fact.get("value")
        return fact

    @staticmethod
    def _parse_deadline(raw_deadline):
        """
        Parse only dates that can be interpreted safely.
        Unparseable values are retained in metadata instead of guessed.
        """
        if not raw_deadline:
            return None

        if isinstance(raw_deadline, datetime):
            if raw_deadline.tzinfo is None:
                return raw_deadline.replace(tzinfo=IST)
            return raw_deadline.astimezone(IST)

        if isinstance(raw_deadline, date):
            return datetime.combine(
                raw_deadline,
                time(23, 59, 59),
                tzinfo=IST,
            )

        text = str(raw_deadline).strip()

        # ISO date or datetime
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=IST)
            return parsed.astimezone(IST)
        except ValueError:
            pass

        formats = [
            "%d %B %Y",
            "%d %b %Y",
            "%B %d %Y",
            "%b %d %Y",
            "%d-%m-%Y",
            "%d/%m/%Y",
            "%Y/%m/%d",
            "%d-%m-%y",
            "%d/%m/%y",
        ]

        for fmt in formats:
            try:
                parsed_date = datetime.strptime(text, fmt).date()
                return datetime.combine(
                    parsed_date,
                    time(23, 59, 59),
                    tzinfo=IST,
                )
            except ValueError:
                continue

        # Do not guess ambiguous dates such as 11/12/2026.
        return None

    def _existing_gmail_task_ids(self):
        existing = set()

        try:
            tasks = self.task_service.list_tasks()
        except Exception:
            tasks = []

        for task in tasks or []:
            if not isinstance(task, dict):
                continue

            source = task.get("source")
            source_id = task.get("source_id")

            if source == "gmail" and source_id:
                existing.add(str(source_id))

            metadata = task.get("metadata")
            if isinstance(metadata, dict):
                gmail_id = metadata.get("gmail_message_id")
                if gmail_id:
                    existing.add(str(gmail_id))

        return existing

    @staticmethod
    def _build_description(extraction):
        instructions = extraction.get("instructions") or []
        lines = []

        for instruction in instructions:
            value = GmailTaskIntegrationService._value(instruction)
            if value:
                lines.append(f"- {value}")

        submission_method = GmailTaskIntegrationService._value(
            extraction.get("submission_method")
        )

        if submission_method:
            lines.append(f"\nSubmission method: {submission_method}")

        required_files = extraction.get("required_files") or []
        files = []

        for item in required_files:
            value = GmailTaskIntegrationService._value(item)
            if value:
                files.append(value)

        if files:
            lines.append("\nRequired files:")
            lines.extend(f"- {file}" for file in files)

        return "\n".join(lines)

    @staticmethod
    def _has_valid_body(message):
        body = message.get("body")

        if not isinstance(body, str) or not body.strip():
            return False

        status = message.get("body_status")
        if status in {"empty", "failed", "error", "missing"}:
            return False

        return True

    def process_recent_messages(self, max_results=10):
        """
        Process recent Gmail academic messages and create tasks.

        Returns a summary report. Failures on individual messages do not
        stop the rest of the batch.
        """
        report = {
            "total": 0,
            "created": 0,
            "duplicates": 0,
            "skipped": 0,
            "review_required": 0,
            "failed": 0,
            "messages": [],
        }

        processing_result = self.processing_service.process_recent_messages(
            max_results=max_results
        )

        messages = (
            processing_result.get("messages", [])
            if isinstance(processing_result, dict)
            else []
        )

        report["total"] = len(messages)

        existing_ids = self._existing_gmail_task_ids()

        for message in messages:
            message_id = str(message.get("id") or "")
            category = str(message.get("category") or "").lower()

            item_report = {
                "message_id": message_id or None,
                "subject": message.get("subject"),
                "category": category,
                "status": None,
            }

            try:
                # Only assignments and assessments become tasks.
                task_type = self.TASK_CATEGORIES.get(category)

                if not task_type:
                    report["skipped"] += 1
                    item_report["status"] = "skipped_non_task_category"
                    report["messages"].append(item_report)
                    continue

                # Idempotency check by Gmail message ID.
                if message_id and message_id in existing_ids:
                    report["duplicates"] += 1
                    item_report["status"] = "duplicate"
                    report["messages"].append(item_report)
                    continue

                # Truncated messages are not passed to the extractor.
                if message.get("body_truncated"):
                    report["review_required"] += 1
                    item_report["status"] = "review_required_truncated"
                    report["messages"].append(item_report)
                    continue

                if message.get("review_required"):
                    report["review_required"] += 1
                    item_report["status"] = "review_required"
                    report["messages"].append(item_report)
                    continue

                if not self._has_valid_body(message):
                    report["skipped"] += 1
                    item_report["status"] = "skipped_missing_body"
                    report["messages"].append(item_report)
                    continue

                extraction = self.extractor.extract(message)

                if not isinstance(extraction, dict):
                    raise ValueError("Extractor returned an invalid result")

                title = self._value(extraction.get("title"))
                subject = self._value(extraction.get("course_or_subject"))
                raw_deadline = self._value(extraction.get("deadline"))

                if not title:
                    title = message.get("subject") or "Academic task"

                parsed_deadline = self._parse_deadline(raw_deadline)

                needs_clarification = bool(
                    extraction.get("needs_clarification")
                )

                confidence = extraction.get("confidence", "low")

                if confidence == "low":
                    needs_clarification = True

                if raw_deadline and not parsed_deadline:
                    needs_clarification = True

                clarification_questions = (
                    extraction.get("clarification_questions") or []
                )

                metadata = {
                    "gmail_message_id": message_id,
                    "gmail_thread_id": message.get("thread_id"),
                    "sender": message.get("sender"),
                    "email_subject": message.get("subject"),
                    "email_date": message.get("date"),
                    "category": category,
                    "classification_confidence": message.get("confidence"),
                    "extraction": extraction,
                    "extraction_confidence": confidence,
                    "needs_clarification": needs_clarification,
                    "clarification_questions": clarification_questions,
                    "raw_deadline": raw_deadline,
                    "deadline_parse_success": (
                        parsed_deadline is not None
                        if raw_deadline
                        else None
                    ),
                }

                description = self._build_description(extraction)

                task = self.task_service.create_task(
                    title=title,
                    task_type=task_type,
                    source="gmail",
                    description=description,
                    deadline=parsed_deadline,
                    priority=3,
                    source_id=message_id or None,
                    metadata=metadata,
                )

                task_id = (
                    task.get("task_id")
                    if isinstance(task, dict)
                    else task
                )

                if needs_clarification and task_id:
                    self.task_service.update_status(
                        task_id,
                        "needs_clarification",
                    )

                if message_id:
                    existing_ids.add(message_id)

                report["created"] += 1

                item_report["status"] = (
                    "created_needs_clarification"
                    if needs_clarification
                    else "created"
                )
                item_report["task_id"] = task_id
                item_report["title"] = title
                item_report["deadline"] = (
                    parsed_deadline.isoformat()
                    if parsed_deadline
                    else None
                )

            except Exception as exc:
                report["failed"] += 1
                item_report["status"] = "failed"
                item_report["error"] = str(exc)

            report["messages"].append(item_report)

        return report
