import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_auth import get_gmail_service
from services.gmail_reader import search_messages
from services.gmail_image_discovery_service import GmailImageDiscoveryService


SEARCH_QUERY = 'subject:"Agentic AI" subject:"Water Monitoring"'
SUBJECT_MATCH = "Agentic AI for Intelligent Water Monitoring"


def main():
    print("=" * 70)
    print("ACADEMIC AI - SINGLE GMAIL IMAGE CANDIDATE INSPECTOR")
    print("=" * 70)
    print("Mode: READ-ONLY")
    print("Search: Targeted candidate")
    print("Bodies: Retrieved transiently for MIME inspection only")
    print("Body text: NOT printed or saved")
    print("Attachment bytes: NOT downloaded")
    print("Vision: NOT run")
    print("Gmail modifications: NONE")
    print()

    print("Searching for target candidate...")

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
        print("Target candidate was not found.")
        print("No full message was retrieved.")
        return

    print("Target candidate found.")
    print(f"Subject: {target.get('subject', '')}")
    print(f"Sender:  {target.get('sender', '')}")
    print(f"Date:    {target.get('date', '')}")
    print()

    print("Retrieving MIME structure for image metadata...")
    service = get_gmail_service()

    message = service.users().messages().get(
        userId="me",
        id=target["id"],
        format="full",
    ).execute()

    payload = message.get("payload", {})

    discovery = GmailImageDiscoveryService()
    images = discovery.discover_images(payload)

    print("\n" + "=" * 70)
    print("IMAGE DISCOVERY RESULTS")
    print("=" * 70)
    print(f"Images discovered: {len(images)}")

    for index, image in enumerate(images, start=1):
        print("-" * 70)
        print(f"Image #{index}")
        print(f"  Filename:        {image.get('filename') or '(no filename)'}")
        print(f"  MIME type:       {image.get('mime_type')}")
        print(f"  Size:            {image.get('size')} bytes")
        print(f"  Source:          {image.get('source')}")
        print(f"  Inline data:     {image.get('has_inline_data')}")

    print("\n" + "=" * 70)
    print("SAFETY SUMMARY")
    print("=" * 70)
    print("Email body printed:      NO")
    print("Email body saved:        NO")
    print("Attachment bytes decoded: NO")
    print("Attachments downloaded:   NO")
    print("Vision inference:        NO")
    print("Gmail modified:          NO")
    print("Message ID printed:      NO")
    print("Attachment IDs printed:  NO")
    print("=" * 70)


if __name__ == "__main__":
    main()