import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_reader import search_messages
from services.gmail_academic_processing_service import (
    GmailAcademicProcessingService,
)


TARGET_QUERY = 'subject:"Agentic AI" subject:"Water Monitoring"'


class SingleMessageClassificationStub:
    """Supplies exactly one target message to the processing service."""

    def __init__(self, message):
        self.message = message

    def classify_recent_messages(self, max_results=10):
        return {
            "total_messages": 1,
            "messages": [
                {
                    **self.message,
                    "category": "academic_opportunity",
                    "confidence": 1.0,
                    "requires_body": True,
                }
            ],
        }


def main():
    print("=" * 70)
    print("ACADEMIC AI - TARGETED VISION INTEGRATION TEST")
    print("=" * 70)
    print("Mode: READ-ONLY")
    print("Target: One verified IIT (BHU) academic email")
    print("Vision: ENABLED")
    print("Task creation: DISABLED")
    print("Task updates: DISABLED")
    print("Email body: NOT printed or saved")
    print("Vision text: NOT printed or saved")
    print("Gmail modifications: NONE")
    print()

    print("Searching for target email...")

    candidates = search_messages(
        query=TARGET_QUERY,
        max_results=10,
    )

    target = None

    for candidate in candidates:
        subject = candidate.get("subject", "").lower()

        if (
            "agentic ai" in subject
            and "water monitoring" in subject
            and "iit" in subject
        ):
            target = candidate
            break

    if target is None:
        print("Target email was not found.")
        print("Test aborted safely.")
        return

    print("Target email found.")
    print("Subject matched: Agentic AI + Water Monitoring + IIT")
    print("Message ID: NOT printed")
    print()

    classifier = SingleMessageClassificationStub(target)

    service = GmailAcademicProcessingService(
        classification_service=classifier,
        enable_vision=True,
        force_vision_for_testing=True,
    )

    print("Starting targeted processing...")
    print("Only the selected email will be processed.")
    print("Local vision inference may take several minutes.")
    print()

    report = service.process_recent_messages(max_results=1)

    messages = report.get("messages", [])

    if not messages:
        print("Processing returned no messages.")
        return

    message = messages[0]

    vision_results = message.get("vision_results", [])

    print("=" * 70)
    print("SANITIZED INTEGRATION RESULTS")
    print("=" * 70)

    print(f"Messages processed:     {report.get('total_messages')}")
    print(f"Category:              {message.get('category')}")
    print(f"Confidence:            {message.get('confidence')}")
    print(f"Body status:           {message.get('body_status')}")
    print(f"Body length:           {len(message.get('body') or '')}")
    print(f"Body truncated:        {message.get('body_truncated')}")
    print(f"Images detected:       {message.get('image_count')}")
    print(f"Images selected:       {message.get('images_selected')}")
    print(f"Images skipped:        {message.get('images_skipped')}")
    print(f"Vision status:         {message.get('vision_status')}")
    print(f"Review required:       {message.get('review_required')}")
    print(f"Vision results count:  {len(vision_results)}")

    for index, result in enumerate(vision_results, start=1):
        print(f"\nVision image #{index}")
        print(f"  Success:       {result.get('success')}")
        print(f"  MIME type:     {result.get('mime_type')}")
        print(f"  Error type:    {result.get('error_type')}")
        print(f"  Extracted text: NOT printed")

    print()
    print("=" * 70)
    print("SAFETY SUMMARY")
    print("=" * 70)
    print("Email body printed:       NO")
    print("Email body saved:         NO")
    print("Vision text printed:      NO")
    print("Vision text saved:        NO")
    print("Message IDs printed:      NO")
    print("Attachment IDs printed:   NO")
    print("Gmail modified:           NO")
    print("Tasks created:            NO")
    print("Tasks updated:            NO")
    print("=" * 70)


if __name__ == "__main__":
    main()
    