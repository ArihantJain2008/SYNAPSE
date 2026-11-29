
import sys
import json
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_academic_processing_service import (
    GmailAcademicProcessingService,
)

REPORT_DIR = PROJECT_ROOT / "workspace" / "reports"


def sanitize_message(message, index):
    """Create a sanitized report without email bodies, IDs, or extracted text."""

    vision_results = []

    for image_index, result in enumerate(message.get("vision_results", []), start=1):
        vision_results.append({
            "image_index": image_index,
            "mime_type": result.get("mime_type"),
            "success": result.get("success"),
            "selection_score": result.get("selection_score"),
            "error_type": result.get("error_type"),
            # Excludes filename, attachment ID, extracted_text and raw errors.
        })

    selection = []

    for image_index, image in enumerate(message.get("image_selection", []), start=1):
        selection.append({
            "image_index": image_index,
            "selected": image.get("selected"),
            "selection_reason": image.get("selection_reason"),
            "selection_score": image.get("selection_score"),
            # Excludes filenames and attachment IDs.
        })

    return {
        "index": index,
        "category": message.get("category"),
        "confidence": message.get("confidence"),
        "body_status": message.get("body_status"),
        "body_format": message.get("body_format"),
        "body_length": len(message.get("body") or ""),
        "body_truncated": message.get("body_truncated"),
        "review_required": message.get("review_required"),
        "images_detected": message.get("images_detected"),
        "image_count": message.get("image_count"),
        "images_selected": message.get("images_selected"),
        "images_skipped": message.get("images_skipped"),
        "vision_status": message.get("vision_status"),
        "image_selection": selection,
        "vision_results": vision_results,
        "retrieval_error": bool(message.get("retrieval_error")),
        "vision_error": bool(message.get("vision_error")),
    }


def main():
    max_results = 3

    print("=" * 70)
    print("ACADEMIC AI - REAL GMAIL VISION DRY RUN")
    print("=" * 70)
    print(f"Messages requested: {max_results}")
    print("Mode: READ-ONLY")
    print("Vision: ENABLED")
    print("Task creation: DISABLED")
    print("Task updates: DISABLED")
    print("Gmail modifications: DISABLED")
    print("Email bodies: NOT printed or saved")
    print("Vision extracted text: NOT printed or saved")
    print("Gmail message IDs: NOT printed or saved")
    print()

    service = GmailAcademicProcessingService(
        enable_vision=True,
    )

    print("Processing recent Gmail messages...")
    print("Local vision inference may take several minutes per image.\n")

    processing_report = service.process_recent_messages(
        max_results=max_results,
    )

    messages = processing_report.get("messages", [])

    sanitized_messages = [
        sanitize_message(message, index)
        for index, message in enumerate(messages, start=1)
    ]

    report = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "mode": "read_only_vision_dry_run",
        "messages_requested": max_results,
        "total_messages": processing_report.get("total_messages", 0),
        "body_counts": processing_report.get("body_counts", {}),
        "vision_counts": processing_report.get("vision_counts", {}),
        "messages": sanitized_messages,
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = REPORT_DIR / f"gmail_vision_dry_run_{timestamp}.json"

    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("=" * 70)
    print("DRY-RUN SUMMARY")
    print("=" * 70)
    print(f"Messages processed: {report['total_messages']}")

    print("\nBody retrieval:")
    for status, count in sorted(report["body_counts"].items()):
        print(f"  {status}: {count}")

    print("\nVision processing:")
    for status, count in sorted(report["vision_counts"].items()):
        print(f"  {status}: {count}")

    print("\nIndividual messages:")
    for message in sanitized_messages:
        print("-" * 70)
        print(f"Message #{message['index']}")
        print(f"  Category:          {message['category']}")
        print(f"  Confidence:        {message['confidence']}")
        print(f"  Body status:       {message['body_status']}")
        print(f"  Body length:       {message['body_length']} characters")
        print(f"  Images detected:   {message['image_count']}")
        print(f"  Images selected:   {message['images_selected']}")
        print(f"  Images skipped:    {message['images_skipped']}")
        print(f"  Vision status:     {message['vision_status']}")
        print(f"  Review required:   {message['review_required']}")

        if message["vision_results"]:
            for image_index, result in enumerate(
                message["vision_results"], start=1
                ):
                print(
                    f"  Vision image #{image_index}: "
                    f"success={result['success']} | "
                f"error={result['error_type']}"
                )

    print("\n" + "=" * 70)
    print("SAFETY CHECK")
    print("=" * 70)
    print("Gmail modified:      NO")
    print("Tasks created:       NO")
    print("Tasks updated:       NO")
    print("Bodies saved:        NO")
    print("Vision text saved:   NO")
    print(f"Report saved:        {report_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
