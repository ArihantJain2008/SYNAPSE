import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.gmail_image_discovery_service import (
    GmailImageDiscoveryService,
)


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"PASS: {message}")


def main():
    print("Testing Gmail image discovery service...\n")

    service = GmailImageDiscoveryService()

    # Image attachment
    payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            {
                "mimeType": "text/plain",
                "body": {
                    "data": "text"
                }
            },
            {
                "mimeType": "image/jpeg",
                "filename": "notice.jpg",
                "body": {
                    "attachmentId": "attachment-123",
                    "size": 204800,
                },
            },
        ],
    }

    images = service.discover_images(payload)

    check(
        len(images) == 1,
        "Image attachment detected",
    )

    check(
        images[0]["mime_type"] == "image/jpeg",
        "Correct MIME type extracted",
    )

    check(
        images[0]["filename"] == "notice.jpg",
        "Filename extracted",
    )

    check(
        images[0]["attachment_id"] == "attachment-123",
        "Attachment ID extracted",
    )

    check(
        images[0]["source"] == "gmail_attachment",
        "Attachment source identified",
    )

    check(
        images[0]["size"] == 204800,
        "Image size extracted",
    )

    # Nested MIME image
    nested_payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {
                "mimeType": "text/plain",
                "body": {"data": "Plain text"},
            },
            {
                "mimeType": "multipart/related",
                "parts": [
                    {
                        "mimeType": "text/html",
                        "body": {"data": "HTML"},
                    },
                    {
                        "mimeType": "image/png",
                        "filename": "",
                        "body": {
                            "attachmentId": "inline-image-1",
                            "size": 1024,
                        },
                    },
                ],
            },
        ],
    }

    images = service.discover_images(nested_payload)

    check(
        len(images) == 1,
        "Nested MIME image detected",
    )

    check(
        images[0]["attachment_id"] == "inline-image-1",
        "Nested attachment ID extracted",
    )

    # Inline image data
    inline_payload = {
        "mimeType": "image/png",
        "body": {
            "data": "encoded-image-data",
            "size": 500,
        },
    }

    images = service.discover_images(inline_payload)

    check(
        len(images) == 1
        and images[0]["has_inline_data"],
        "Inline image data detected",
    )

    check(
        images[0]["source"] == "inline_data",
        "Inline source identified",
    )

    # Ignore non-image attachments
    non_image_payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            {
                "mimeType": "application/pdf",
                "filename": "assignment.pdf",
                "body": {
                    "attachmentId": "pdf-1",
                    "size": 10000,
                },
            },
            {
                "mimeType": "application/zip",
                "filename": "archive.zip",
                "body": {
                    "attachmentId": "zip-1",
                    "size": 20000,
                },
            },
        ],
    }

    images = service.discover_images(non_image_payload)

    check(
        images == [],
        "Non-image attachments ignored",
    )

    # Multiple images
    multi_payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            {
                "mimeType": "image/jpeg",
                "filename": "one.jpg",
                "body": {"attachmentId": "one"},
            },
            {
                "mimeType": "image/png",
                "filename": "two.png",
                "body": {"attachmentId": "two"},
            },
            {
                "mimeType": "image/webp",
                "filename": "three.webp",
                "body": {"attachmentId": "three"},
            },
        ],
    }

    images = service.discover_images(multi_payload)

    check(
        len(images) == 3,
        "Multiple images detected",
    )

    check(
        [item["mime_type"] for item in images]
        == [
            "image/jpeg",
            "image/png",
            "image/webp",
        ],
        "Multiple image MIME types preserved",
    )

    # Invalid input
    try:
        service.discover_images(None)
        raise AssertionError("Expected TypeError")
    except TypeError:
        print("PASS: Invalid payload type rejected")

    # Malformed child parts should not crash
    malformed_payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            None,
            "invalid",
            {
                "mimeType": "image/jpeg",
                "body": {},
            },
        ],
    }

    images = service.discover_images(malformed_payload)

    check(
        len(images) == 1
        and images[0]["source"] == "unknown",
        "Malformed MIME children handled safely",
    )

    print("\nAll Gmail image discovery tests passed.")


if __name__ == "__main__":
    main()
    