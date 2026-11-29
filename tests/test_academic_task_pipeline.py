import pytest

from services.academic_task_pipeline import AcademicTaskPipeline


class FakeProcessingService:
    def __init__(self, messages):
        self.messages = messages

    def process_recent_messages(self, max_results=10):
        return {
            "total_messages": len(self.messages),
            "messages": self.messages,
        }


class FakeExtractor:
    def __init__(self, extraction=None, error=None):
        self.extraction = extraction or {}
        self.error = error

    def extract(self, message):
        if self.error:
            raise self.error

        return self.extraction


class FakeTaskService:
    def __init__(self, tasks=None):
        self.tasks = tasks or []
        self.create_calls = 0
        self.update_calls = 0

    def list_tasks(self):
        return self.tasks

    def create_task(self, *args, **kwargs):
        self.create_calls += 1
        raise AssertionError(
            "Preview pipeline must never create tasks."
        )

    def update_status(self, *args, **kwargs):
        self.update_calls += 1
        raise AssertionError(
            "Preview pipeline must never update tasks."
        )


class FakeContextManager:
    def __init__(self, active=True, context=None):
        self.active = active
        self.context = context or {
            "academic_year": "2ND YEAR",
            "semester": "SEM 4",
        }

    def get_active_context(self):
        return {
            "active": self.active,
            "context": self.context if self.active else None,
            "status": "active" if self.active else "not_yet_active",
            "message": (
                "Academic context is active."
                if self.active
                else "Academic context is not yet active."
            ),
        }


from types import SimpleNamespace


class FakeMapper:
    def __init__(self, status="preview_ready"):
        self.status = status
        self.calls = []

    def preview_mapping(
        self,
        task,
        academic_year,
        semester,
    ):
        self.calls.append({
            "task": task,
            "academic_year": academic_year,
            "semester": semester,
        })

        resolution = SimpleNamespace(
            success=self.status == "preview_ready",
            path=(
                r"C:\Assignments\2ND YEAR\SEM 4\JAVA\Assignment 1"
                if self.status == "preview_ready"
                else None
            ),
        )

        mapping = SimpleNamespace(
            status=self.status,
            message="Test mapping result.",
            resolution=resolution,
            requires_confirmation=(
                self.status == "confirmation_required"
            ),
            context={
                "academic_year": academic_year,
                "semester": semester,
                "subject": "JAVA",
                "work_type": "Assignment",
                "work_name": "Assignment 1",
            },
        )

        return mapping


def make_message(
    message_id="gmail-1",
    category="assignment",
    body_status="retrieved",
    body="Assignment details",
    truncated=False,
    review_required=False,
):
    return {
        "id": message_id,
        "subject": "Assignment 1",
        "category": category,
        "body": body,
        "body_status": body_status,
        "body_truncated": truncated,
        "review_required": review_required,
    }


def make_extraction(
    title="Assignment 1",
    subject="JAVA",
    confidence="high",
    clarification=False,
):
    return {
        "title": {"value": title},
        "course_or_subject": {"value": subject},
        "deadline": {"value": "2026-12-10"},
        "confidence": confidence,
        "needs_clarification": clarification,
        "clarification_questions": [],
    }


def build_pipeline(
    messages=None,
    extraction=None,
    existing_tasks=None,
    context_active=True,
    extractor_error=None,
):
    task_service = FakeTaskService(existing_tasks)

    pipeline = AcademicTaskPipeline(
        processing_service=FakeProcessingService(
            messages or []
        ),
        extractor=FakeExtractor(
            extraction=extraction,
            error=extractor_error,
        ),
        task_service=task_service,
        context_manager=FakeContextManager(
            active=context_active
        ),
        assignments_root=".",
    )

    pipeline.mapper = FakeMapper()

    return pipeline, task_service


def test_preview_is_read_only():
    pipeline, task_service = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(),
    )

    report = pipeline.preview_recent_messages()

    assert report["mode"] == "preview"
    assert report["read_only"] is True
    assert report["task_creation_enabled"] is False
    assert report["gmail_modification_enabled"] is False
    assert report["filesystem_modification_enabled"] is False
    assert report["submission_enabled"] is False

    assert task_service.create_calls == 0
    assert task_service.update_calls == 0


def test_non_task_category_is_skipped():
    pipeline, _ = build_pipeline(
        messages=[
            make_message(category="announcement")
        ],
        extraction=make_extraction(),
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "not_task_category"


def test_duplicate_gmail_message_is_skipped():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(),
        existing_tasks=[
            {
                "source": "gmail",
                "source_id": "gmail-1",
                "metadata": {},
            }
        ],
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "duplicate"
    assert report["results"][0]["duplicate"] is True


def test_missing_body_is_flagged():
    pipeline, _ = build_pipeline(
        messages=[
            make_message(body_status="retrieval_failed")
        ],
        extraction=make_extraction(),
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "body_unavailable"
    assert report["results"][0]["review_required"] is True


def test_truncated_body_is_flagged():
    pipeline, _ = build_pipeline(
        messages=[make_message(truncated=True)],
        extraction=make_extraction(),
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "truncated"
    assert report["results"][0]["review_required"] is True


def test_extraction_failure_is_handled():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extractor_error=RuntimeError("test failure"),
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "extraction_failed"
    assert report["results"][0]["review_required"] is True


def test_missing_title_requires_clarification():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(title=None),
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "title_required"


def test_missing_subject_requires_clarification():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(subject=None),
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "subject_required"


def test_inactive_context_blocks_mapping():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(),
        context_active=False,
    )

    report = pipeline.preview_recent_messages()

    assert report["results"][0]["status"] == "context_inactive"


def test_ready_task_gets_mapping_preview():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(),
    )

    report = pipeline.preview_recent_messages()

    result = report["results"][0]

    assert result["status"] == "preview_ready"
    assert result["mapping_status"] == "preview_ready"
    assert result["destination"] is not None


def test_review_required_task_stays_flagged():
    pipeline, _ = build_pipeline(
        messages=[
            make_message(review_required=True)
        ],
        extraction=make_extraction(
            clarification=True
        ),
    )

    report = pipeline.preview_recent_messages()

    result = report["results"][0]

    assert result["status"] == "preview_ready_review_required"
    assert result["review_required"] is True
    assert result["clarification_required"] is True


def test_preview_never_creates_or_updates_tasks():
    pipeline, task_service = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(),
    )

    pipeline.preview_recent_messages()

    assert task_service.create_calls == 0
    assert task_service.update_calls == 0

def test_medium_confidence_requires_review():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(
            confidence="medium"
        ),
    )

    report = pipeline.preview_recent_messages()
    result = report["results"][0]

    assert result["confidence"] == "medium"
    assert result["review_required"] is True
    assert result["status"] == "preview_ready_review_required"


def test_low_confidence_requires_review():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(
            confidence="low"
        ),
    )

    report = pipeline.preview_recent_messages()
    result = report["results"][0]

    assert result["confidence"] == "low"
    assert result["review_required"] is True
    assert result["status"] == "preview_ready_review_required"
    assert any(
        "confidence is low" in warning.lower()
        for warning in result["warnings"]
    )


def test_invalid_confidence_is_rejected():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(
            confidence="very_high"
        ),
    )

    report = pipeline.preview_recent_messages()
    result = report["results"][0]

    assert result["status"] == "invalid_extraction"
    assert result["review_required"] is True
    assert result["mapping_status"] is None


def test_unhashable_confidence_is_rejected_safely():
    pipeline, _ = build_pipeline(
        messages=[make_message()],
        extraction=make_extraction(
            confidence=[]
        ),
    )

    report = pipeline.preview_recent_messages()
    result = report["results"][0]

    assert result["status"] == "invalid_extraction"
    assert result["review_required"] is True
    assert result["mapping_status"] is None
    

def test_processing_service_failure_returns_controlled_error():
    class FailingProcessingService:
        def process_recent_messages(self, max_results=10):
            raise RuntimeError("Gmail processing failed")

    pipeline, _ = build_pipeline(messages=[])

    pipeline.processing_service = FailingProcessingService()

    report = pipeline.preview_recent_messages()

    assert report["mode"] == "preview"
    assert report["read_only"] is True
    assert report["task_creation_enabled"] is False
    assert report["gmail_modification_enabled"] is False
    assert report["filesystem_modification_enabled"] is False
    assert report["submission_enabled"] is False

    assert report["error"] is not None
    assert report["total_messages"] == 0
    assert report["results"] == []
