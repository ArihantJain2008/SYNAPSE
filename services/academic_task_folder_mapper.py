from dataclasses import dataclass
from typing import Any, Optional

from services.academic_folder_resolver import (
    AcademicFolderResolver,
    FolderResolution,
)
from services.academic_folder_classifier import classify_work_folder


@dataclass
class AcademicTaskMapping:
    task_id: Optional[str]
    task_title: str
    status: str
    message: str
    resolution: Optional[FolderResolution]
    context: dict[str, Optional[str]]
    requires_confirmation: bool = False


class AcademicTaskFolderMapper:
    """
    Maps an academic TaskService task to an existing assignment folder.

    READ-ONLY:
    - Does not create folders.
    - Does not move/copy files.
    - Does not modify tasks.
    - Does not accept fuzzy suggestions automatically.

    Academic year and semester must be provided explicitly.
    """

    WORK_NAME_KEYWORDS = (
        "assignment",
        "assign",
        "practical",
        "lab",
        "cia",
        "ese",
        "project",
        "class activity",
        "class assignment",
        "quiz",
        "test",
        "notes",
    )

    def __init__(self, assignments_root: str):
        self.resolver = AcademicFolderResolver(assignments_root)

    @staticmethod
    def _fact_value(value: Any) -> Any:
        """Unwrap extractor facts such as {'value': 'JAVA'}."""
        if isinstance(value, dict):
            return value.get("value")
        return value

    @staticmethod
    def _get_task_metadata(task: dict) -> dict:
        metadata = task.get("metadata")
        return metadata if isinstance(metadata, dict) else {}

    @staticmethod
    def _get_extraction(metadata: dict) -> dict:
        extraction = metadata.get("extraction")
        return extraction if isinstance(extraction, dict) else {}

    @classmethod
    def _extract_subject(cls, extraction: dict) -> Optional[str]:
        subject = cls._fact_value(
            extraction.get("course_or_subject")
        )

        if not isinstance(subject, str):
            return None

        subject = subject.strip()
        return subject or None

    @classmethod
    def _extract_task_title(cls, task: dict, extraction: dict) -> str:
        extracted_title = cls._fact_value(
            extraction.get("title")
        )

        if isinstance(extracted_title, str) and extracted_title.strip():
            return extracted_title.strip()

        title = task.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()

        return "Academic task"

    @classmethod
    def _is_specific_work_name(cls, title: str) -> bool:
        normalized = title.lower()
        return any(
            keyword in normalized
            for keyword in cls.WORK_NAME_KEYWORDS
        )

    @classmethod
    def _determine_work_type(
        cls,
        task: dict,
        title: str,
    ) -> str:
        """
        Determine the work type conservatively.

        Folder classification is based on the title when recognizable.
        Otherwise task_type is retained as the fallback.
        """
        classified = classify_work_folder(title)

        if classified != "Unclassified":
            return classified

        task_type = str(task.get("task_type") or "").lower()

        if task_type == "exam":
            return "ESE"
        if task_type == "assignment":
            return "Assignment"
        if task_type == "project":
            return "Project"

        return "Unclassified"

    def preview_mapping(
        self,
        task: dict,
        academic_year: Optional[str],
        semester: Optional[str],
    ) -> AcademicTaskMapping:
        """
        Produce a destination preview.

        Context is supplied explicitly; it is never guessed from email.
        """
        metadata = self._get_task_metadata(task)
        extraction = self._get_extraction(metadata)

        task_id = task.get("task_id")
        task_title = str(task.get("title") or "Academic task")

        subject = self._extract_subject(extraction)
        extracted_title = self._extract_task_title(
            task,
            extraction,
        )

        work_type = self._determine_work_type(
            task,
            extracted_title,
        )

        context = {
            "academic_year": academic_year,
            "semester": semester,
            "subject": subject,
            "work_type": work_type,
            "work_name": extracted_title,
        }

        # Required academic context must not be guessed.
        if not academic_year or not semester:
            return AcademicTaskMapping(
                task_id=task_id,
                task_title=task_title,
                status="context_required",
                message=(
                    "Academic year and semester must be "
                    "explicitly supplied before folder mapping."
                ),
                resolution=None,
                context=context,
            )

        if not subject:
            return AcademicTaskMapping(
                task_id=task_id,
                task_title=task_title,
                status="subject_required",
                message=(
                    "The task extraction does not contain a "
                    "reliable subject. Subject clarification "
                    "is required."
                ),
                resolution=None,
                context=context,
            )

        # Only request a specific work folder when the title
        # actually resembles a folder/work-item name.
        work_name = (
            extracted_title
            if self._is_specific_work_name(extracted_title)
            else None
        )

        resolution = self.resolver.resolve(
            academic_year=academic_year,
            semester=semester,
            subject=subject,
            work_type=work_type,
            work_name=work_name,
        )

        # A fuzzy suggestion is never treated as a destination.
        if resolution.status == "fuzzy_match_suggestion":
            return AcademicTaskMapping(
                task_id=task_id,
                task_title=task_title,
                status="confirmation_required",
                message=(
                    "A possible folder spelling match was found. "
                    "User confirmation is required."
                ),
                resolution=resolution,
                context=context,
                requires_confirmation=True,
            )

        if not resolution.success:
            return AcademicTaskMapping(
                task_id=task_id,
                task_title=task_title,
                status="resolution_failed",
                message=resolution.message,
                resolution=resolution,
                context=context,
            )

        return AcademicTaskMapping(
            task_id=task_id,
            task_title=task_title,
            status="preview_ready",
            message=(
                "Destination resolved. This is only a preview; "
                "no files or folders have been modified."
            ),
            resolution=resolution,
            context=context,
        )