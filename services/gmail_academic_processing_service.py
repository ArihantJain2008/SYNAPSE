from collections import Counter

from services.gmail_classification_service import GmailClassificationService
from services.gmail_content_reader import GmailContentReader
from services.gmail_image_discovery_service import GmailImageDiscoveryService
from services.gmail_image_attachment_service import GmailImageAttachmentService
from services.gmail_auth import get_gmail_service
from services.gmail_image_selection_service import (
    GmailImageSelectionService,
)


BODY_RETRIEVAL_CATEGORIES = {
    "assignment",
    "assessment",
    "announcement",
    "course_material",
    "schedule_change",
    "general_college",
    "academic_opportunity",
    "course_update",
}


class GmailAcademicProcessingService:
    """
    Classifies Gmail messages and selectively retrieves academic bodies.

    Image vision is opt-in. Email bodies and image-derived content are
    returned to the caller but are not persisted or logged here.

    Normal behavior:
        - Vision is disabled by default.
        - Vision is skipped when extracted email text is sufficient.
        - Vision is used as a fallback for insufficient email text.

    Testing behavior:
        - force_vision_for_testing=True bypasses the sufficient-text check.
        - This is intended ONLY for controlled integration tests.
        - It does not modify Gmail or create/update tasks.
    """

    def __init__(
        self,
        classification_service=None,
        content_reader=None,
        image_discovery_service=None,
        image_attachment_service=None,
        image_selection_service=None,
        gmail_service=None,
        enable_vision=False,
        force_vision_for_testing=False,
    ):
        self.classification_service = (
            classification_service or GmailClassificationService()
        )

        self.content_reader = content_reader or GmailContentReader()

        self.image_discovery_service = (
            image_discovery_service or GmailImageDiscoveryService()
        )

        self.image_selection_service = (
            image_selection_service or GmailImageSelectionService()
        )

        self.enable_vision = bool(enable_vision)

        self.force_vision_for_testing = bool(
            force_vision_for_testing
        )

        self.gmail_service = gmail_service

        self.image_attachment_service = image_attachment_service

        if self.enable_vision and self.image_attachment_service is None:
            if self.gmail_service is None:
                self.gmail_service = get_gmail_service()

            self.image_attachment_service = GmailImageAttachmentService(
                gmail_service=self.gmail_service
            )

    def _get_message_payload(self, message_id):
        if self.gmail_service is None:
            self.gmail_service = get_gmail_service()

        message = (
            self.gmail_service.users()
            .messages()
            .get(
                userId="me",
                id=message_id,
                format="full",
            )
            .execute()
        )

        return message.get("payload", {})

    @staticmethod
    def _text_is_insufficient(body):
        """
        Conservative rule for deciding whether vision may be useful.

        This does not attempt to decide whether an email is important.
        """
        if not isinstance(body, str):
            return True

        normalized = body.strip()

        if not normalized:
            return True

        # Very short extracted text often indicates image-based notices.
        return len(normalized) < 250

    def _process_images(self, message_id, body):
        result = {
            "images_detected": False,
            "image_count": 0,
            "images_selected": 0,
            "images_skipped": 0,
            "image_selection": [],
            "vision_status": "disabled",
            "vision_results": [],
        }

        # Vision must explicitly be enabled.
        if not self.enable_vision:
            return result

        # Normal behavior skips vision if the text appears sufficient.
        # The testing override bypasses this check for targeted tests.
        if (
            not self.force_vision_for_testing
            and not self._text_is_insufficient(body)
        ):
            result["vision_status"] = "skipped_text_sufficient"
            return result

        try:
            payload = self._get_message_payload(message_id)

            discovered = self.image_discovery_service.discover_images(
                payload
            )

            result["images_detected"] = bool(discovered)
            result["image_count"] = len(discovered)

            if not discovered:
                result["vision_status"] = "no_images"
                return result

            selection = self.image_selection_service.select_images(
                discovered
            )

            selected_images = selection["selected"]
            skipped_images = selection["skipped"]

            result["images_selected"] = len(selected_images)
            result["images_skipped"] = len(skipped_images)

            result["image_selection"] = [
                {
                    "filename": image.get("filename"),
                    "attachment_id": image.get("attachment_id"),
                    "selected": (
                        image.get("selection_reason") == "selected"
                    ),
                    "selection_reason": image.get("selection_reason"),
                    "selection_score": image.get("selection_score"),
                }
                for image in selected_images + skipped_images
            ]

            if not selected_images:
                result["vision_status"] = "no_eligible_images"
                return result

            analyzed = []

            for image in selected_images:
                attachment_id = image.get("attachment_id")

                vision_result = (
                    self.image_attachment_service.analyze_attachment(
                        message_id=message_id,
                        attachment_id=attachment_id,
                        context=(
                            "Academic email notice. Extract notices, dates, "
                            "deadlines, rules, and required actions. "
                            "Do not infer missing information."
                        ),
                    )
                )

                analyzed.append(
                    {
                        "filename": image.get("filename"),
                        "mime_type": image.get("mime_type"),
                        "attachment_id": attachment_id,
                        "selection_score": image.get("selection_score"),
                        "success": vision_result.get("success", False),
                        "extracted_text": vision_result.get(
                            "extracted_text"
                        ),
                        "error_type": vision_result.get("error_type"),
                    }
                )

            result["vision_results"] = analyzed

            if any(item["success"] for item in analyzed):
                result["vision_status"] = "analyzed"
            else:
                result["vision_status"] = "analysis_failed"

        except Exception as exc:
            result["vision_status"] = "vision_pipeline_failed"
            result["vision_error"] = type(exc).__name__

        return result

    def process_recent_messages(
        self,
        max_results=10,
        max_body_chars=50000,
    ):
        if (
            not isinstance(max_body_chars, int)
            or isinstance(max_body_chars, bool)
        ):
            raise TypeError("max_body_chars must be an integer")

        if max_body_chars < 1:
            raise ValueError("max_body_chars must be at least 1")

        report = self.classification_service.classify_recent_messages(
            max_results=max_results
        )

        processed = []
        body_counts = Counter()
        vision_counts = Counter()

        for message in report["messages"]:
            category = message["category"]

            result = {
                **message,
                "body": None,
                "body_format": None,
                "body_truncated": False,
                "body_status": None,
                "review_required": bool(
                    message.get("requires_body", False)
                ),
                "images_detected": False,
                "image_count": 0,
                "vision_status": (
                    "disabled"
                    if not self.enable_vision
                    else "not_attempted"
                ),
                "vision_results": [],
            }

            if category == "promotional":
                result["body_status"] = "skipped_promotional"

                body_counts["skipped_promotional"] += 1

            elif category not in BODY_RETRIEVAL_CATEGORIES:
                result["body_status"] = "skipped_uncategorized"

                result["review_required"] = True

                body_counts["skipped_uncategorized"] += 1

            else:
                try:
                    content = self.content_reader.read_message(
                        message_id=message["id"],
                        max_chars=max_body_chars,
                    )

                    result["body"] = content["body"]
                    result["body_format"] = content["format"]
                    result["body_truncated"] = content["truncated"]

                    result["body_status"] = (
                        "empty"
                        if not content["body"]
                        else "retrieved"
                    )

                    if (
                        not content["body"]
                        or content["truncated"]
                    ):
                        result["review_required"] = True

                    if not content["body"]:
                        body_counts["empty"] += 1
                    else:
                        body_counts["retrieved"] += 1

                    # Vision is a fallback by default.
                    # Testing override can force the vision pipeline.
                    image_result = self._process_images(
                        message_id=message["id"],
                        body=content["body"],
                    )

                    result.update(image_result)

                    vision_counts[result["vision_status"]] += 1

                    # Vision-derived content or an attempted-but-failed
                    # vision pipeline must always require human review.
                    if (
                        result["vision_results"]
                        or result["vision_status"]
                        in {
                            "analyzed",
                            "analysis_failed",
                            "vision_pipeline_failed",
                            "images_without_attachment_id",
                        }
                    ):
                        result["review_required"] = True

                except Exception as exc:
                    result["body_status"] = "retrieval_failed"

                    result["retrieval_error"] = type(exc).__name__

                    result["review_required"] = True

                    body_counts["retrieval_failed"] += 1

            processed.append(result)

        return {
            "total_messages": len(processed),
            "body_counts": dict(body_counts),
            "vision_counts": dict(vision_counts),
            "messages": processed,
        }