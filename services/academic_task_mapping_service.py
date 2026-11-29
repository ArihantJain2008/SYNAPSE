from dataclasses import dataclass
from typing import Optional

from services.academic_task_folder_mapper import (
    AcademicTaskFolderMapper,
    AcademicTaskMapping,
)
from services.academic_context_manager import AcademicContextManager


@dataclass
class TaskMappingResult:
    task_id: str
    success: bool
    message: str
    mapping: Optional[AcademicTaskMapping]


class AcademicTaskMappingService:
    """
    Connects TaskService to AcademicTaskFolderMapper and
    AcademicContextManager.

    READ-ONLY:
    - Retrieves existing tasks.
    - Resolves academic context.
    - Produces folder mapping previews.
    - Does not update task records.
    - Does not create or modify filesystem content.
    """

    def __init__(
        self,
        task_service,
        assignments_root: str,
        context_manager: Optional[AcademicContextManager] = None,
    ):
        self.task_service = task_service

        self.mapper = AcademicTaskFolderMapper(
            assignments_root
        )

        self.context_manager = (
            context_manager or AcademicContextManager()
        )

    def _resolve_context(
        self,
        task_id: str,
        academic_year: Optional[str],
        semester: Optional[str],
    ) -> tuple[Optional[str], Optional[str]]:
        """
        Explicit context takes precedence.

        If neither academic year nor semester is supplied,
        resolve context using AcademicContextManager.

        Future contexts are not activated early.
        """

        # Explicit context supplied by caller.
        if academic_year is not None or semester is not None:
            return academic_year, semester

        context = self.context_manager.get_context_for_task(
            task_id
        )

        if not context.get("valid") or not context.get("active"):
            return None, None

        return (
            context.get("academic_year"),
            context.get("semester"),
        )

    def preview_task(
        self,
        task_id: str,
        academic_year: Optional[str] = None,
        semester: Optional[str] = None,
    ) -> TaskMappingResult:
        """Retrieve a task and generate a folder mapping preview."""

        task = self.task_service.get_task(task_id)

        if task is None:
            return TaskMappingResult(
                task_id=task_id,
                success=False,
                message="Task not found.",
                mapping=None,
            )

        resolved_year, resolved_semester = (
            self._resolve_context(
                task_id=task_id,
                academic_year=academic_year,
                semester=semester,
            )
        )

        mapping = self.mapper.preview_mapping(
            task=task,
            academic_year=resolved_year,
            semester=resolved_semester,
        )

        return TaskMappingResult(
            task_id=task_id,
            success=mapping.status == "preview_ready",
            message=mapping.message,
            mapping=mapping,
        )

    def preview_tasks(
        self,
        academic_year: Optional[str] = None,
        semester: Optional[str] = None,
        status: Optional[str] = None,
        task_type: Optional[str] = None,
    ) -> list[TaskMappingResult]:
        """
        Generate previews for multiple existing tasks.

        Uses TaskService.list_tasks() and does not modify
        task statuses or metadata.

        Context is resolved individually for each task when
        explicit context is not provided.
        """

        tasks = self.task_service.list_tasks(
            status=status,
            task_type=task_type,
        )

        results = []

        for task in tasks:
            task_id = str(task.get("task_id", ""))

            resolved_year, resolved_semester = (
                self._resolve_context(
                    task_id=task_id,
                    academic_year=academic_year,
                    semester=semester,
                )
            )

            mapping = self.mapper.preview_mapping(
                task=task,
                academic_year=resolved_year,
                semester=resolved_semester,
            )

            results.append(
                TaskMappingResult(
                    task_id=task_id,
                    success=mapping.status == "preview_ready",
                    message=mapping.message,
                    mapping=mapping,
                )
            )

        return results