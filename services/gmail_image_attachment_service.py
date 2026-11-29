"""
Retrieve Gmail image attachments safely through the Gmail API.

This service:
- Uses Gmail attachment IDs
- Does not access external image URLs
- Does not save images to disk
- Validates decoded image data
- Enforces a maximum image size
"""

import base64

from services.gmail_image_vision_service import (
    GmailImageVisionService,
)


class GmailImageAttachmentService:

    MAX_IMAGE_BYTES = 10 * 1024 * 1024

    def __init__(
        self,
        gmail_service,
        vision_service=None,
    ):
        if gmail_service is None:
            raise ValueError("Gmail service is required")

        self.gmail_service = gmail_service

        self.vision_service = (
            vision_service
            or GmailImageVisionService()
        )

    def retrieve_attachment(
        self,
        message_id,
        attachment_id,
    ):
        """
        Retrieve and validate one Gmail image attachment.

        Returns image bytes only for the duration of processing.
        """

        if not isinstance(message_id, str) or not message_id.strip():
            return self._failure("ValueError")

        if not isinstance(attachment_id, str) or not attachment_id.strip():
            return self._failure("ValueError")

        try:
            attachment = (
                self.gmail_service
                .users()
                .messages()
                .attachments()
                .get(
                    userId="me",
                    messageId=message_id,
                    id=attachment_id,
                )
                .execute()
            )

            if not isinstance(attachment, dict):
                return self._failure("InvalidResponse")

            encoded_data = attachment.get("data")

            if not isinstance(encoded_data, str) or not encoded_data:
                return self._failure("MissingData")

            declared_size = attachment.get("size")

            if (
                isinstance(declared_size, int)
                and not isinstance(declared_size, bool)
                and declared_size > self.MAX_IMAGE_BYTES
            ):
                return self._failure("ImageTooLarge")

            # Gmail uses URL-safe Base64.
            encoded_data += "=" * (
                (-len(encoded_data)) % 4
            )

            try:
                image_bytes = base64.b64decode(
    encoded_data.encode("ascii"),
    altchars=b"-_",
    validate=True,
)
            except Exception:
                return self._failure("InvalidBase64")

            if not image_bytes:
                return self._failure("EmptyImage")

            if len(image_bytes) > self.MAX_IMAGE_BYTES:
                return self._failure("ImageTooLarge")

            # Validate image format using the vision service's
            # existing image validation.
            try:
                self.vision_service._validate_image(image_bytes)
            except (TypeError, ValueError):
                return self._failure("InvalidImage")

            return {
                "success": True,
                "message_id": message_id,
                "attachment_id": attachment_id,
                "image_bytes": image_bytes,
                "size": len(image_bytes),
                "error_type": None,
            }

        except Exception as exc:
            return self._failure(type(exc).__name__)

    def analyze_attachment(
        self,
        message_id,
        attachment_id,
        context=None,
    ):
        """
        Retrieve an attachment and analyze it using local vision.

        Image bytes are not returned in this final result.
        """

        retrieved = self.retrieve_attachment(
            message_id,
            attachment_id,
        )

        if not retrieved["success"]:
            return {
                "success": False,
                "message_id": message_id,
                "attachment_id": attachment_id,
                "extracted_text": "",
                "error_type": retrieved["error_type"],
            }

        image_bytes = retrieved["image_bytes"]

        try:
            vision_result = self.vision_service.analyze_image(
                image_bytes,
                context=context,
            )

            return {
    "success": vision_result.get("success", False),
    "message_id": message_id,
    "attachment_id": attachment_id,
    "extracted_text": vision_result.get(
        "extracted_text",
        "",
    ),
    "model": vision_result.get("model"),
    "image_size": len(image_bytes),
    "error_type": vision_result.get("error_type"),
    "diagnostics": vision_result.get("diagnostics", {}),
}

        finally:
            # Release the temporary reference after analysis.
            del image_bytes

    @staticmethod
    def _failure(error_type):
        return {
            "success": False,
            "message_id": None,
            "attachment_id": None,
            "image_bytes": None,
            "size": 0,
            "error_type": error_type,
        }
    