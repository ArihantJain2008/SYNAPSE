import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.gmail_image_attachment_service import (
    GmailImageAttachmentService,
)


class FakeRequest:
    def __init__(self, response):
        self.response = response

    def execute(self):
        return self.response


class FakeAttachments:
    def __init__(self, response):
        self.response = response
        self.last_request = None

    def get(self, **kwargs):
        self.last_request = kwargs
        return FakeRequest(self.response)


class FakeMessages:
    def __init__(self, attachment_response):
        self.attachment_api = FakeAttachments(
            attachment_response
        )

    def attachments(self):
        return self.attachment_api


class FakeUsers:
    def __init__(self, attachment_response):
        self.message_api = FakeMessages(
            attachment_response
        )

    def messages(self):
        return self.message_api


class FakeGmailService:
    def __init__(self, attachment_response):
        self.user_api = FakeUsers(
            attachment_response
        )

    def users(self):
        return self.user_api


class FakeVisionService:
    def __init__(self, result=None):
        self.result = result or {
            "success": True,
            "model": "qwen3-vl:8b",
            "extracted_text": "Extracted notice",
            "error_type": None,
        }

        self.calls = []

    def _validate_image(self, image_bytes):
        if not image_bytes.startswith(b"\xff\xd8\xff"):
            raise ValueError("Invalid image")

        return True

    def analyze_image(self, image_bytes, context=None):
        self.calls.append({
            "image_bytes": image_bytes,
            "context": context,
        })

        return self.result


def encoded(data):
    return base64.urlsafe_b64encode(
        data
    ).decode("ascii").rstrip("=")


def check(condition, message):
    if not condition:
        raise AssertionError(message)

    print(f"PASS: {message}")


def main():
    print("Testing Gmail image attachment service...\n")

    jpeg = b"\xff\xd8\xff" + b"fake-image-data"

    # Successful retrieval
    gmail = FakeGmailService({
        "data": encoded(jpeg),
        "size": len(jpeg),
    })

    vision = FakeVisionService()

    service = GmailImageAttachmentService(
        gmail_service=gmail,
        vision_service=vision,
    )

    result = service.retrieve_attachment(
        "message-1",
        "attachment-1",
    )

    check(
        result["success"],
        "Attachment retrieved successfully",
    )

    check(
        result["image_bytes"] == jpeg,
        "Base64 image decoded correctly",
    )

    check(
        result["size"] == len(jpeg),
        "Decoded image size reported",
    )

    check(
        gmail.user_api.message_api.attachment_api.last_request
        == {
            "userId": "me",
            "messageId": "message-1",
            "id": "attachment-1",
        },
        "Correct Gmail API attachment request",
    )

    # Invalid message ID
    result = service.retrieve_attachment(
        "",
        "attachment-1",
    )

    check(
        result["success"] is False
        and result["error_type"] == "ValueError",
        "Empty message ID rejected",
    )

    # Invalid attachment ID
    result = service.retrieve_attachment(
        "message-1",
        "",
    )

    check(
        result["success"] is False
        and result["error_type"] == "ValueError",
        "Empty attachment ID rejected",
    )

    # Missing data
    gmail = FakeGmailService({})
    service = GmailImageAttachmentService(
        gmail_service=gmail,
        vision_service=FakeVisionService(),
    )

    result = service.retrieve_attachment(
        "message-1",
        "attachment-1",
    )

    check(
        result["success"] is False
        and result["error_type"] == "MissingData",
        "Missing attachment data handled",
    )

    # Invalid Base64
    gmail = FakeGmailService({
        "data": "%%%INVALID%%%",
        "size": 10,
    })

    service = GmailImageAttachmentService(
        gmail_service=gmail,
        vision_service=FakeVisionService(),
    )

    result = service.retrieve_attachment(
        "message-1",
        "attachment-1",
    )

    check(
        result["success"] is False,
        "Invalid Base64 rejected",
    )

    # Declared oversized attachment
    gmail = FakeGmailService({
        "data": encoded(jpeg),
        "size": 11 * 1024 * 1024,
    })

    service = GmailImageAttachmentService(
        gmail_service=gmail,
        vision_service=FakeVisionService(),
    )

    result = service.retrieve_attachment(
        "message-1",
        "attachment-1",
    )

    check(
        result["success"] is False
        and result["error_type"] == "ImageTooLarge",
        "Declared oversized attachment rejected",
    )

    # Actual decoded oversized image
    large_jpeg = (
        b"\xff\xd8\xff"
        + b"x" * (10 * 1024 * 1024)
    )

    gmail = FakeGmailService({
        "data": encoded(large_jpeg),
        "size": len(large_jpeg),
    })

    service = GmailImageAttachmentService(
        gmail_service=gmail,
        vision_service=FakeVisionService(),
    )

    result = service.retrieve_attachment(
        "message-1",
        "attachment-1",
    )

    check(
        result["success"] is False
        and result["error_type"] == "ImageTooLarge",
        "Decoded oversized attachment rejected",
    )

    # Invalid image format
    invalid_image = b"NOT-AN-IMAGE"

    gmail = FakeGmailService({
        "data": encoded(invalid_image),
        "size": len(invalid_image),
    })

    service = GmailImageAttachmentService(
        gmail_service=gmail,
        vision_service=FakeVisionService(),
    )

    result = service.retrieve_attachment(
        "message-1",
        "attachment-1",
    )

    check(
        result["success"] is False
        and result["error_type"] == "InvalidImage",
        "Invalid image rejected",
    )

    # Vision integration
    gmail = FakeGmailService({
        "data": encoded(jpeg),
        "size": len(jpeg),
    })

    vision = FakeVisionService()

    service = GmailImageAttachmentService(
        gmail_service=gmail,
        vision_service=vision,
    )

    result = service.analyze_attachment(
        "message-1",
        "attachment-1",
        context="University announcement",
    )

    check(
        result["success"],
        "Attachment successfully analyzed",
    )

    check(
        result["extracted_text"] == "Extracted notice",
        "Vision text returned",
    )

    check(
        len(vision.calls) == 1,
        "Vision service called exactly once",
    )

    check(
        vision.calls[0]["context"] == "University announcement",
        "Context passed to vision",
    )

    check(
        "image_bytes" not in result,
        "Image bytes not returned after analysis",
    )

    print("\nAll Gmail image attachment tests passed.")


if __name__ == "__main__":
    main()
    