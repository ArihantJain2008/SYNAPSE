from services.gmail_academic_processing_service import GmailAcademicProcessingService

service = GmailAcademicProcessingService()
report = service.process_recent_messages(max_results=10)

print("=" * 70)
print("ACADEMIC AI - PROCESSING DIAGNOSTICS")
print("=" * 70)

for i, message in enumerate(report.get("messages", []), 1):
    body = message.get("body") or ""

    print(f"\n{i}. {message.get('subject', '(no subject)')}")
    print(f"   Category:          {message.get('category')}")
    print(f"   Body status:      {message.get('body_status')}")
    print(f"   Body format:      {message.get('body_format', message.get('format'))}")
    print(f"   Body length:      {len(body)} characters")
    print(f"   Truncated:        {message.get('body_truncated')}")
    print(f"   Review required:  {message.get('review_required')}")
    print(f"   Available fields:  {', '.join(sorted(message.keys()))}")

print("\n" + "=" * 70)
print("Diagnostic complete. Email body content was NOT printed.")
print("=" * 70)
