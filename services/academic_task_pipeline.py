from dataclasses import asdict, dataclass
from typing import Any, Optional

from services.academic_context_manager import AcademicContextManager
from services.academic_email_extractor import AcademicEmailExtractor
from services.academic_task_folder_mapper import AcademicTaskFolderMapper
from services.gmail_academic_processing_service import (
    GmailAcademicProcessingService,
)
from services.task_service import TaskService


@dataclass
class AcademicTaskPipelineResult:
    message_id: str
    subject: str
    category: str
    status: str
    title: Optional[str] = None
    subject_name: Optional[str] = None
    deadline: Optional[str] = None
    confidence: Optional[str] = None
    duplicate: bool = False
    review_required: bool = False
    clarification_required: bool = False
    context: Optional[dict] = None
    mapping_status: Optional[str] = None
    mapping_message: Optional[str] = None
    destination: Optional[str] = None
    warnings: Optional[list] = None
    extraction: Optional[dict] = None


class AcademicTaskPipeline:
    """
    Read-only preview pipeline for academic Gmail tasks.

    SAFETY GUARANTEES:
    - Does not create tasks.
    - Does not update tasks.
    - Does not modify Gmail.
    - Does not create or modify filesystem content.
    - Does not submit assignments.

    This service is PREVIEW ONLY.
    """

    TASK_CATEGORIES = {
        "assignment",
        "assessment",
    }

    def __init__(
        self,
        processing_service=None,
        extractor=None,
        task_service=None,
        context_manager=None,
        assignments_root=None,
    ):
        self.processing_service = (
            processing_service
            or GmailAcademicProcessingService()
        )

        self.extractor = (
            extractor
            or AcademicEmailExtractor()
        )

        self.task_service = (
            task_service
            or TaskService()
        )

        self.context_manager = (
            context_manager
            or AcademicContextManager()
        )

        if not assignments_root:
            raise ValueError(
                "assignments_root must be provided."
            )

        self.mapper = AcademicTaskFolderMapper(
            assignments_root
        )

    @staticmethod
    def _fact_value(value):
        if isinstance(value, dict):
            return value.get("value")

        return value

    @staticmethod
    def _safe_text(value):
        if not isinstance(value, str):
            return None

        value = value.strip()

        return value or None

    @staticmethod
    def _existing_gmail_ids(tasks):
        existing = set()

        for task in tasks or []:
            if not isinstance(task, dict):
                continue

            if (
                task.get("source") == "gmail"
                and task.get("source_id")
            ):
                existing.add(str(task["source_id"]))

            metadata = task.get("metadata")

            if isinstance(metadata, dict):
                gmail_id = metadata.get(
                    "gmail_message_id"
                )

                if gmail_id:
                    existing.add(str(gmail_id))

        return existing

    def _get_active_context(self):
        result = self.context_manager.get_active_context()

        if not isinstance(result, dict):
            return {
                "active": False,
                "context": None,
                "status": "invalid_context_result",
            }

        return result

    def _preview_mapping(
        self,
        extracted_task,
        academic_context,
    ):
        if not academic_context:
            return {
                "status": "context_required",
                "message": (
                    "No active academic context is available."
                ),
                "destination": None,
            }

        academic_year = academic_context.get(
            "academic_year"
        )

        semester = academic_context.get(
            "semester"
        )

        preview_task = {
            "task_id": None,
            "title": (
                self._fact_value(
                    extracted_task.get("title")
                )
                or "Academic task"
            ),
            "task_type": "assignment",
            "source": "gmail_preview",
            "metadata": {
                "extraction": extracted_task
            },
        }

        mapping = self.mapper.preview_mapping(
            task=preview_task,
            academic_year=academic_year,
            semester=semester,
        )

        destination = None

        if mapping.resolution and mapping.resolution.success:
            destination = mapping.resolution.path

        return {
            "status": mapping.status,
            "message": mapping.message,
            "destination": destination,
            "requires_confirmation": (
                mapping.requires_confirmation
            ),
            "context": mapping.context,
        }

    def preview_recent_messages(
        self,
        max_results=10,
    ):
        """
        Process recent Gmail messages and generate previews.

        This method intentionally does not create database tasks.
        """
        try:
            processed_report = (
                self.processing_service.process_recent_messages(
                    max_results=max_results
                )
            )
        except Exception as exc:
            return {
                "mode": "preview",
                "read_only": True,
                "task_creation_enabled": False,
                "gmail_modification_enabled": False,
                "filesystem_modification_enabled": False,
                "submission_enabled": False,
                "total_messages": 0,
                "results": [],
                "error": (
                    "Gmail processing failed: "
                    f"{type(exc).__name__}"
                ),
            }

        existing_tasks = self.task_service.list_tasks()

        existing_ids = self._existing_gmail_ids(
            existing_tasks
        )

        active_context_result = (
            self._get_active_context()
        )

        active_context = (
            active_context_result.get("context")
            if active_context_result.get("active")
            else None
        )

        results = []

        for message in processed_report.get(
            "messages",
            [],
        ):
            message_id = str(
                message.get("id") or ""
            )

            subject = (
                message.get("subject")
                or "(No subject)"
            )

            category = message.get(
                "category",
                "unknown",
            )

            result = AcademicTaskPipelineResult(
                message_id=message_id,
                subject=subject,
                category=category,
                status="skipped",
                duplicate=message_id in existing_ids,
                review_required=bool(
                    message.get("review_required")
                ),
                warnings=[],
            )

            if category not in self.TASK_CATEGORIES:
                result.status = "not_task_category"
                results.append(result)
                continue

            if result.duplicate:
                result.status = "duplicate"
                result.warnings.append(
                    "A task already exists for this Gmail message."
                )
                results.append(result)
                continue

            if message.get("body_status") != "retrieved":
                result.status = "body_unavailable"
                result.review_required = True

                result.warnings.append(
                    "Email body could not be reliably retrieved."
                )

                results.append(result)
                continue

            if message.get("body_truncated"):
                result.status = "truncated"
                result.review_required = True

                result.warnings.append(
                    "Email content was truncated."
                )

                results.append(result)
                continue

            body = message.get("body")

            if not isinstance(body, str) or not body.strip():
                result.status = "empty_body"
                result.review_required = True

                result.warnings.append(
                    "Email body is empty."
                )

                results.append(result)
                continue

            extraction_input = {
                **message,
                "body": body,
            }

            try:
                extraction = self.extractor.extract(
                    extraction_input
                )

            except Exception as exc:
                result.status = "extraction_failed"
                result.review_required = True

                result.warnings.append(
                    f"Extraction failed: {type(exc).__name__}"
                )

                results.append(result)
                continue

            if not isinstance(extraction, dict):
                result.status = "invalid_extraction"
                result.review_required = True

                result.warnings.append(
                    "Extractor returned an invalid result."
                )

                results.append(result)
                continue

            confidence = extraction.get("confidence")

            if not isinstance(confidence, str) or confidence not in {
                "high",
                "medium",
                "low",
            }:
                result.status = "invalid_extraction"
                result.review_required = True

                result.warnings.append(
                    "Extractor returned missing or invalid confidence."
                )

                results.append(result)
                continue

            title = self._safe_text(
                self._fact_value(
                    extraction.get("title")
                )
            )

            subject_name = self._safe_text(
                self._fact_value(
                    extraction.get(
                        "course_or_subject"
                    )
                )
            )

            deadline = self._fact_value(
                extraction.get("deadline")
            )

            confidence = extraction.get("confidence")

            if confidence in {"medium", "low"}:
                result.review_required = True

            if confidence == "low":
                result.warnings.append(
                    "Extraction confidence is low. "
                    "Human verification is required before acting on this task."
                )
            elif confidence == "medium":
                result.warnings.append(
                    "Extraction confidence is medium. "
                    "Verify the extracted task details before acting."
                )

            clarification_required = bool(
                extraction.get(
                    "needs_clarification",
                    False,
                )
            )

            result.title = title
            result.subject_name = subject_name
            result.deadline = deadline
            result.confidence = confidence
            result.clarification_required = (
                clarification_required
            )
            result.extraction = extraction

            if clarification_required:
                result.review_required = True

                questions = extraction.get(
                    "clarification_questions",
                    [],
                )

                result.warnings.extend(
                    questions if isinstance(
                        questions,
                        list,
                    ) else []
                )

            if result.review_required:
                result.warnings.append(
                    "This email requires human review."
                )

            if not title:
                result.status = "title_required"

                result.warnings.append(
                    "A reliable task title was not extracted."
                )

                results.append(result)
                continue

            if not subject_name:
                result.status = "subject_required"

                result.warnings.append(
                    "The academic subject could not be determined."
                )

                results.append(result)
                continue

            if not active_context:
                result.status = "context_inactive"

                result.warnings.append(
                    active_context_result.get(
                        "message",
                        "Academic context is inactive.",
                    )
                )

                results.append(result)
                continue

            mapping_result = self._preview_mapping(
                extraction,
                active_context,
            )

            result.mapping_status = (
                mapping_result["status"]
            )

            result.mapping_message = (
                mapping_result["message"]
            )

            result.destination = (
                mapping_result["destination"]
            )

            result.context = (
                mapping_result.get("context")
            )

            if mapping_result["status"] == "preview_ready":
                if result.review_required:
                    result.status = (
                        "preview_ready_review_required"
                    )
                else:
                    result.status = "preview_ready"

            else:
                result.status = (
                    mapping_result["status"]
                )

                result.warnings.append(
                    mapping_result["message"]
                )

            results.append(result)

        return {
            "mode": "preview",
            "read_only": True,
            "task_creation_enabled": False,
            "gmail_modification_enabled": False,
            "filesystem_modification_enabled": False,
            "submission_enabled": False,
            "total_messages": len(results),
            "results": [
                asdict(result)
                for result in results
            ],
        }
