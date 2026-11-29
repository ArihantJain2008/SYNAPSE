
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_image_selection_service import (
    GmailImageSelectionService,
)


def image(
    filename,
    size,
    attachment_id,
    mime_type="image/jpeg",
):
    return {
        "mime_type": mime_type,
        "filename": filename,
        "attachment_id": attachment_id,
        "has_inline_data": False,
        "size": size,
        "source": "gmail_attachment",
    }


def check(condition, message):
    if not condition:
        raise AssertionError(message)

    print(f"PASS: {message}")


def main():
    print("Testing Gmail image selection service...\n")

    service = GmailImageSelectionService()

    images = [
        image("logo.jpg", 50000, "logo-1"),
        image("social-instagram.png", 40000, "social-1"),
        image("notice.jpg", 150000, "notice-1"),
        image("poster-event.jpg", 90000, "poster-1"),
        image("announcement.png", 120000, "announcement-1"),
        image("tiny-image.jpg", 3000, "tiny-1"),
        image("unknown.jpg", 60000, "unknown-1"),
        image("no-attachment.jpg", 100000, None),
    ]

    result = service.select_images(images)

    selected_ids = [
        item["attachment_id"]
        for item in result["selected"]
    ]

    skipped_reasons = {
        item.get("filename"): item["selection_reason"]
        for item in result["skipped"]
    }

    check(
        len(result["selected"]) <= 3,
        "Selection never exceeds the per-email image limit",
    )

    check(
        "logo-1" not in selected_ids
        and "social-1" not in selected_ids,
        "Decorative filenames are excluded",
    )

    check(
        "tiny-1" not in selected_ids,
        "Very small images are excluded",
    )

    check(
        "notice-1" in selected_ids,
        "Notice-like filenames are prioritized",
    )

    check(
        skipped_reasons.get("logo.jpg")
        == "decorative_filename",
        "Decorative exclusion reason is recorded",
    )

    check(
        skipped_reasons.get("tiny-image.jpg")
        == "below_minimum_size",
        "Small-image exclusion reason is recorded",
    )

    check(
        skipped_reasons.get("no-attachment.jpg")
        == "no_attachment_id",
        "Images without attachment IDs are skipped",
    )

    check(
        result["total_discovered"] == len(images),
        "Total discovered image count is preserved",
    )

    # Verify maximum image limit
    many_images = [
        image(f"notice-{i}.jpg", 20000 + i, f"id-{i}")
        for i in range(10)
    ]

    limited = service.select_images(many_images)

    check(
        limited["total_selected"] == 3,
        "Maximum of three images is selected",
    )

    check(
        limited["total_skipped"] == 7,
        "Images beyond the limit are reported as skipped",
    )

    # Verify notice filename ranking
    ranked = service.select_images([
        image("ordinary.jpg", 100000, "ordinary"),
        image("university-notice.jpg", 20000, "notice"),
    ])

    check(
        ranked["selected"][0]["attachment_id"] == "notice",
        "Notice filename signal outranks ordinary image size",
    )

    # Verify custom configuration
    custom = GmailImageSelectionService(
        max_images=2,
        min_image_bytes=1000,
    )

    custom_result = custom.select_images([
        image("image-1.jpg", 2000, "1"),
        image("image-2.jpg", 3000, "2"),
        image("image-3.jpg", 4000, "3"),
    ])

    check(
        custom_result["total_selected"] == 2,
        "Custom image limit works",
    )

    # Validation
    try:
        service.select_images("not-a-list")
        raise AssertionError("Expected TypeError")
    except TypeError:
        print("PASS: Invalid input type is rejected")

    try:
        GmailImageSelectionService(max_images=0)
        raise AssertionError("Expected ValueError")
    except ValueError:
        print("PASS: Invalid maximum image count is rejected")

    print("\nAll Gmail image selection tests passed.")


if __name__ == "__main__":
    main()
