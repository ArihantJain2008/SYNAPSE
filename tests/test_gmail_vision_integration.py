
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_academic_processing_service import (
    GmailAcademicProcessingService,
)


class FakeClassificationService:
    def __init__(self, messages=None):
        self.messages = messages or [
            {
                "id": "short-email",
                "subject": "Important notice",
                "category": "announcement",
                "confidence": 0.95,
                "requires_body": False,
            },
            {
                "id": "long-email",
                "subject": "Detailed announcement",
                "category": "announcement",
                "confidence": 0.95,
                "requires_body": False,
            },
            {
                "id": "promotion",
                "subject": "Advertisement",
                "category": "promotional",
                "confidence": 0.90,
                "requires_body": False,
            },
        ]

    def classify_recent_messages(self, max_results=10):
        return {
            "total_messages": len(self.messages),
            "category_counts": {},
            "messages": self.messages,
        }


class FakeContentReader:
    def __init__(self, bodies=None, fail_ids=None):
        self.bodies = bodies or {
            "short-email": "Notice",
            "long-email": "A" * 500,
            "promotion": "Promotion body",
        }
        self.fail_ids = set(fail_ids or [])
        self.calls = []

    def read_message(self, message_id, max_chars=50000):
        self.calls.append(message_id)

        if message_id in self.fail_ids:
            raise RuntimeError("Simulated content failure")

        body = self.bodies.get(message_id, "")

        return {
            "message_id": message_id,
            "body": body[:max_chars],
            "format": "plain",
            "truncated": len(body) > max_chars,
            "original_length": len(body),
            "parts_read": 1,
        }


class FakeImageDiscoveryService:
    def __init__(self, images=None):
        self.images = images or []
        self.calls = []

    def discover_images(self, payload):
        self.calls.append(payload)
        return self.images


class FakeImageAttachmentService:
    def __init__(self, results=None, fail_ids=None):
        self.results = results or {}
        self.fail_ids = set(fail_ids or [])
        self.calls = []

    def analyze_attachment(
        self,
        message_id,
        attachment_id,
        context=None,
    ):
        self.calls.append((message_id, attachment_id, context))

        if attachment_id in self.fail_ids:
            return {
                "success": False,
                "extracted_text": None,
                "error_type": "VisionError",
            }

        return self.results.get(
            attachment_id,
            {
                "success": True,
                "extracted_text": f"Extracted notice from {attachment_id}",
                "error_type": None,
            },
        )


class FakeGmailService:
    def __init__(self, payloads=None, fail_ids=None):
        self.payloads = payloads or {}
        self.fail_ids = set(fail_ids or [])
        self.calls = []

    def users(self):
        return self

    def messages(self):
        return self

    def get(self, userId, id, format):
        self.calls.append((userId, id, format))
        self.current_id = id
        return self

    def execute(self):
        if self.current_id in self.fail_ids:
            raise RuntimeError("Simulated Gmail payload failure")

        return {
            "payload": self.payloads.get(
                self.current_id,
                {"mimeType": "multipart/mixed", "parts": []},
            )
        }


def check(condition, message):
    if not condition:
        raise AssertionError(message)

    print(f"PASS: {message}")


def make_service(
    enable_vision=True,
    images=None,
    vision_results=None,
    gmail_fail_ids=None,
    vision_fail_ids=None,
):
    classification = FakeClassificationService()
    reader = FakeContentReader()

    discovery = FakeImageDiscoveryService(images=images)

    attachment_service = FakeImageAttachmentService(
        results=vision_results,
        fail_ids=vision_fail_ids,
    )

    gmail = FakeGmailService(
        payloads={
            "short-email": {
                "mimeType": "multipart/mixed",
                "parts": [],
            }
        },
        fail_ids=gmail_fail_ids,
    )

    service = GmailAcademicProcessingService(
        classification_service=classification,
        content_reader=reader,
        image_discovery_service=discovery,
        image_attachment_service=attachment_service,
        gmail_service=gmail,
        enable_vision=enable_vision,
    )

    return service, reader, discovery, attachment_service, gmail


def main():
    print("Testing Gmail vision integration...\n")

    # 1. Vision disabled
    service, reader, discovery, attachment, gmail = make_service(
        enable_vision=False,
        images=[
            {
                "mime_type": "image/jpeg",
                "filename": "notice.jpg",
                "attachment_id": "image-1",
            }
        ],
    )

    report = service.process_recent_messages(max_results=3)
    messages = {m["id"]: m for m in report["messages"]}

    check(
        messages["short-email"]["vision_status"] == "disabled",
        "Vision remains disabled by default",
    )
    check(
        discovery.calls == [],
        "Image discovery does not run when vision is disabled",
    )
    check(
        attachment.calls == [],
        "No image is analyzed when vision is disabled",
    )

    # 2. Vision enabled, but no images
    service, reader, discovery, attachment, gmail = make_service(
        enable_vision=True,
        images=[],
    )

    report = service.process_recent_messages(max_results=3)
    messages = {m["id"]: m for m in report["messages"]}

    check(
        messages["short-email"]["vision_status"] == "no_images",
        "Short email with no images is handled",
    )
    check(
        messages["short-email"]["images_detected"] is False,
        "No-image result is reported accurately",
    )

    # 3. Short body with image and successful vision
    image = {
    "mime_type": "image/jpeg",
    "filename": "notice.jpg",
    "attachment_id": "image-1",
    "has_inline_data": False,
    "size": 150000,
    "source": "gmail_attachment",
}

    service, reader, discovery, attachment, gmail = make_service(
        enable_vision=True,
        images=[image],
    )

    report = service.process_recent_messages(max_results=3)
    messages = {m["id"]: m for m in report["messages"]}

    check(
        messages["short-email"]["vision_status"] == "analyzed",
        "Short email with image triggers vision",
    )
    check(
        messages["short-email"]["image_count"] == 1,
        "Image count is reported",
    )
    check(
        len(attachment.calls) == 1,
        "Only the detected image attachment is analyzed",
    )
    check(
        messages["short-email"]["review_required"] is True,
        "Vision-derived content requires review",
    )

    # 4. Sufficient text skips vision
    check(
        messages["long-email"]["vision_status"]
        == "skipped_text_sufficient",
        "Long extracted text skips vision",
    )
    check(
        len(attachment.calls) == 1,
        "Long email does not trigger extra vision analysis",
    )

    # 5. Promotional email is skipped
    check(
        messages["promotion"]["body_status"]
        == "skipped_promotional",
        "Promotional email is skipped",
    )
    check(
        "promotion" not in reader.calls,
        "Promotional body is not retrieved",
    )

    # 6. Vision failure is contained
    service, reader, discovery, attachment, gmail = make_service(
        enable_vision=True,
        images=[image],
        vision_fail_ids={"image-1"},
    )

    report = service.process_recent_messages(max_results=3)
    messages = {m["id"]: m for m in report["messages"]}

    check(
        messages["short-email"]["vision_status"] == "analysis_failed",
        "Vision failure is reported without crashing",
    )

    # 7. Gmail payload retrieval failure
    service, reader, discovery, attachment, gmail = make_service(
        enable_vision=True,
        images=[image],
        gmail_fail_ids={"short-email"},
    )

    report = service.process_recent_messages(max_results=3)
    messages = {m["id"]: m for m in report["messages"]}

    check(
        messages["short-email"]["vision_status"]
        == "vision_pipeline_failed",
        "Gmail payload failure is contained",
    )
    check(
        messages["short-email"]["review_required"] is True,
        "Vision pipeline failure requires review",
    )

    # 8. Multiple images
    images = [
    {
        "mime_type": "image/jpeg",
        "filename": "notice-1.jpg",
        "attachment_id": "image-1",
        "has_inline_data": False,
        "size": 150000,
        "source": "gmail_attachment",
    },
    {
        "mime_type": "image/png",
        "filename": "announcement-2.png",
        "attachment_id": "image-2",
        "has_inline_data": False,
        "size": 120000,
        "source": "gmail_attachment",
    },
]
    service, reader, discovery, attachment, gmail = make_service(
        enable_vision=True,
        images=images,
    )

    report = service.process_recent_messages(max_results=3)
    messages = {m["id"]: m for m in report["messages"]}

    check(
        messages["short-email"]["image_count"] == 2,
        "Multiple detected images are counted",
    )

    check(
        messages["short-email"]["images_selected"] == 2,
        "Both eligible images are selected",
    )

    check(
        len(attachment.calls) == 2,
        "Multiple attachment images are analyzed",
    )
    
        # 9. Decorative images are filtered
    images = [
        {
            "mime_type": "image/jpeg",
            "filename": "notice.jpg",
            "attachment_id": "notice-image",
            "has_inline_data": False,
            "size": 150000,
            "source": "gmail_attachment",
        },
        {
            "mime_type": "image/png",
            "filename": "instagram-icon.png",
            "attachment_id": "social-icon",
            "has_inline_data": False,
            "size": 50000,
            "source": "gmail_attachment",
        },
        {
            "mime_type": "image/jpeg",
            "filename": "logo.jpg",
            "attachment_id": "logo-image",
            "has_inline_data": False,
            "size": 40000,
            "source": "gmail_attachment",
        },
    ]

    service, reader, discovery, attachment, gmail = make_service(
        enable_vision=True,
        images=images,
    )

    report = service.process_recent_messages(max_results=3)
    messages = {m["id"]: m for m in report["messages"]}

    check(
        messages["short-email"]["images_selected"] == 1,
        "Only eligible notice image is selected",
    )

    check(
        messages["short-email"]["images_skipped"] == 2,
        "Decorative images are reported as skipped",
    )

    check(
        [call[1] for call in attachment.calls]
        == ["notice-image"],
        "Decorative images are not sent to vision",
    )

    print("\nAll Gmail vision integration tests passed.")


if __name__ == "__main__":
    main()
