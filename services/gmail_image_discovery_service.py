"""
Discover image content in Gmail MIME payloads.

This service only discovers images. It does not download them,
access external URLs, or invoke AI vision.
"""


class GmailImageDiscoveryService:

    def discover_images(self, payload):
        """
        Recursively discover image MIME parts.

        Returns a list of image metadata dictionaries.
        """

        if not isinstance(payload, dict):
            raise TypeError("Payload must be a dictionary")

        images = []
        self._walk_payload(payload, images)

        return images

    def _walk_payload(self, part, images):
        if not isinstance(part, dict):
            return

        mime_type = (
            part.get("mimeType", "")
            .strip()
            .lower()
        )

        filename = part.get("filename", "") or ""

        body = part.get("body", {})
        if not isinstance(body, dict):
            body = {}

        attachment_id = body.get("attachmentId")
        inline_data = body.get("data")

        size = body.get("size", 0)

        if not isinstance(size, int) or isinstance(size, bool):
            size = 0

        if mime_type.startswith("image/"):
            images.append({
                "mime_type": mime_type,
                "filename": filename,
                "attachment_id": attachment_id,
                "has_inline_data": bool(inline_data),
                "size": size,
                "source": (
                    "inline_data"
                    if inline_data
                    else "gmail_attachment"
                    if attachment_id
                    else "unknown"
                ),
            })

        children = part.get("parts", [])

        if isinstance(children, list):
            for child in children:
                self._walk_payload(child, images)
                