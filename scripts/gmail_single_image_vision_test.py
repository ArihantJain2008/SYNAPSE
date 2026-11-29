import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_auth import get_gmail_service
from services.gmail_reader import search_messages
from services.gmail_image_discovery_service import GmailImageDiscoveryService
from services.gmail_image_attachment_service import GmailImageAttachmentService
from services.gmail_image_vision_service import GmailImageVisionService


SEARCH_QUERY = 'subject:"Agentic AI" subject:"Water Monitoring"'
SUBJECT_MATCH = "Agentic AI for Intelligent Water Monitoring"


def main():
    print("=" * 70)
    print("ACADEMIC AI - REAL GMAIL IMAGE VISION TEST")
    print("=" * 70)

    print("Mode: READ-ONLY")
    print("Target: One verified academic email")
    print("Attachment: One image")
    print("Vision: Local Qwen3-VL")
    print("Email body: NOT printed or saved")
    print("Vision extraction: NOT printed or saved")
    print("Gmail modifications: NONE")
    print()

    # ---------------------------------------------------------
    # 1. Find target email
    # ---------------------------------------------------------
    print("Searching for target email...")

    candidates = search_messages(
        query=SEARCH_QUERY,
        max_results=10,
    )

    target = None

    for candidate in candidates:
        subject = candidate.get("subject", "")

        if SUBJECT_MATCH.lower() in subject.lower():
            target = candidate
            break

    if target is None:
        print("Target email not found.")
        return

    print("Target email found.")
    print(f"Subject: {target.get('subject', '')}")
    print()

    # ---------------------------------------------------------
    # 2. Retrieve MIME structure
    # ---------------------------------------------------------
    print("Inspecting image attachment metadata...")

    gmail_service = get_gmail_service()

    message = gmail_service.users().messages().get(
        userId="me",
        id=target["id"],
        format="full",
    ).execute()

    payload = message.get("payload", {})

    discovery = GmailImageDiscoveryService()
    images = discovery.discover_images(payload)

    print(f"Images discovered: {len(images)}")

    if not images:
        print("No image attachments found.")
        return

    # ---------------------------------------------------------
    # 3. Select one image
    # ---------------------------------------------------------
    selected_image = None

    for image in images:
        if image.get("attachment_id"):
            selected_image = image
            break

    if selected_image is None:
        print("No downloadable image attachment was found.")
        return

    print("Selected image:")
    print(f"  MIME type: {selected_image.get('mime_type')}")
    print(f"  Size:      {selected_image.get('size')} bytes")
    print(f"  Source:    {selected_image.get('source')}")
    print()

    # ---------------------------------------------------------
    # 4. Configure local vision
    # ---------------------------------------------------------
    print("-" * 70)
    print("STARTING LOCAL VISION ANALYSIS")
    print("-" * 70)
    print("Model: qwen3-vl:8b")
    print("Timeout: 600 seconds")
    print("Processing may take several minutes.")
    print("Nothing will be sent to a cloud AI API.")
    print()

    vision_service = GmailImageVisionService(
        timeout=600
    )

    attachment_service = GmailImageAttachmentService(
        gmail_service=gmail_service,
        vision_service=vision_service,
    )

    # ---------------------------------------------------------
    # 5. Analyze image
    # ---------------------------------------------------------
    result = attachment_service.analyze_attachment(
        message_id=target["id"],
        attachment_id=selected_image["attachment_id"],
        context=(
            "Academic announcement image. "
            "Extract information visible in the image."
        ),
    )

    # ---------------------------------------------------------
    # 6. Sanitized results
    # ---------------------------------------------------------
    print()
    print("=" * 70)
    print("VISION TEST RESULTS")
    print("=" * 70)

    print(f"Success:         {result.get('success')}")
    print(f"Model:           {result.get('model')}")
    print(f"Image size:      {result.get('image_size', 0)} bytes")
    print(f"Error type:      {result.get('error_type') or 'None'}")

    extracted_text = result.get("extracted_text", "")
    diagnostics = result.get("diagnostics", {})

    print(f"Extraction size: {len(extracted_text)} characters")

    # ---------------------------------------------------------
    # 7. Ollama diagnostics
    # ---------------------------------------------------------
    print()
    print("OLLAMA DIAGNOSTICS")
    print("-" * 70)

    if diagnostics:
        for key, value in diagnostics.items():
            print(f"{key}: {value}")
    else:
        print("No diagnostics were returned.")

    # ---------------------------------------------------------
    # 8. Vision status
    # ---------------------------------------------------------
    print()

    if result.get("success") and extracted_text.strip():
        print("Vision inference: SUCCESS")
        print("Extraction:       Available in memory")
        print("Extraction saved: NO")
        print("Extraction printed: NO")
    else:
        print("Vision inference: FAILED")

    # ---------------------------------------------------------
    # 9. Safety summary
    # ---------------------------------------------------------
    print()
    print("=" * 70)
    print("SAFETY SUMMARY")
    print("=" * 70)
    print("Email body printed:          NO")
    print("Email body saved:            NO")
    print("Image bytes saved:           NO")
    print("Extracted vision text:       NOT printed")
    print("Extracted vision text:       NOT saved")
    print("Gmail modified:              NO")
    print("Email sent:                  NO")
    print("Assignment submitted:         NO")
    print("Message IDs printed:         NO")
    print("Attachment IDs printed:      NO")
    print("=" * 70)


if __name__ == "__main__":
    main()