import sys
import json
import sqlite3
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_academic_processing_service import (
    GmailAcademicProcessingService,
)
from services.academic_email_extractor import AcademicEmailExtractor
from services.gmail_task_integration_service import (
    GmailTaskIntegrationService,
)

DB_PATH = PROJECT_ROOT / "data" / "academic_memory.db"
REPORT_DIR = PROJECT_ROOT / "workspace"

TASK_CATEGORIES = {
    "assignment": "assignment",
    "assessment": "exam",
}


def get_existing_gmail_ids_readonly():
    """Read duplicate IDs using SQLite read-only mode."""
    existing = set()

    if not DB_PATH.exists():
        return existing

    try:
        uri = f"file:{DB_PATH.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        if "tasks" not in tables:
            conn.close()
            return existing

        columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(tasks)")
        }

        select_columns = [
            column for column in ("source", "source_id", "metadata")
            if column in columns
        ]

        if not select_columns:
            conn.close()
            return existing

        query = "SELECT " + ", ".join(select_columns) + " FROM tasks"

        for row in conn.execute(query):
            record = dict(zip(select_columns, row))

            if record.get("source") == "gmail" and record.get("source_id"):
                existing.add(str(record["source_id"]))

            metadata = record.get("metadata")

            if isinstance(metadata, str):
                try:
                    metadata = json.loads(metadata)
                except Exception:
                    metadata = None

            if isinstance(metadata, dict):
                gmail_id = metadata.get("gmail_message_id")
                if gmail_id:
                    existing.add(str(gmail_id))

        conn.close()

    except Exception as exc:
        print(f"WARNING: Duplicate-check read failed: {type(exc).__name__}")

    return existing


def safe_value(value):
    if isinstance(value, dict):
        return value.get("value")
    return value


def main():
    max_results = 10

    print("=" * 70)
    print("ACADEMIC AI - GMAIL TASK DRY RUN")
    print("=" * 70)
    print(f"Messages requested: {max_results}")
    print("Mode: READ-ONLY")
    print("Task creation: DISABLED")
    print("Task status updates: DISABLED")
    print("Gmail modifications: DISABLED")
    print("Email bodies: NOT printed or saved")
    print()

    processing_service = GmailAcademicProcessingService()
    extractor = AcademicEmailExtractor()

    processing_report = processing_service.process_recent_messages(
        max_results=max_results
    )

    messages = processing_report.get("messages", [])
    existing_ids = get_existing_gmail_ids_readonly()

    report = {
        "created": 0,
        "proposed": 0,
        "duplicates": 0,
        "skipped": 0,
        "review_required": 0,
        "failed": 0,
        "messages": [],
    }

    for message in messages:
        message_id = str(message.get("id") or "")
        category = str(message.get("category") or "").lower()

        item = {
            "message_id": message_id or None,
            "subject": message.get("subject"),
            "category": category,
            "status": None,
        }

        try:
            task_type = TASK_CATEGORIES.get(category)

            if not task_type:
                item["status"] = "skipped_non_task_category"
                report["skipped"] += 1
                report["messages"].append(item)
                continue

            if message_id and message_id in existing_ids:
                item["status"] = "duplicate_existing_task"
                report["duplicates"] += 1
                report["messages"].append(item)
                continue

            if message.get("body_truncated"):
                item["status"] = "review_required_truncated"
                report["review_required"] += 1
                report["messages"].append(item)
                continue

            if message.get("review_required"):
                item["status"] = "review_required"
                report["review_required"] += 1
                report["messages"].append(item)
                continue

            body = message.get("body")

            if not isinstance(body, str) or not body.strip():
                item["status"] = "skipped_missing_body"
                report["skipped"] += 1
                report["messages"].append(item)
                continue

            extraction = extractor.extract(message)

            if not isinstance(extraction, dict):
                raise ValueError("Invalid extraction result")

            title = (
                safe_value(extraction.get("title"))
                or message.get("subject")
                or "Academic task"
            )

            raw_deadline = safe_value(extraction.get("deadline"))

            parsed_deadline = (
                GmailTaskIntegrationService._parse_deadline(raw_deadline)
                if raw_deadline
                else None
            )

            needs_clarification = bool(
                extraction.get("needs_clarification")
            )

            if extraction.get("confidence") == "low":
                needs_clarification = True

            if raw_deadline and not parsed_deadline:
                needs_clarification = True

            item.update({
                "status": (
                    "proposed_needs_clarification"
                    if needs_clarification
                    else "proposed"
                ),
                "proposed_task_type": task_type,
                "proposed_title": title,
                "raw_deadline": raw_deadline,
                "parsed_deadline": (
                    parsed_deadline.isoformat()
                    if parsed_deadline
                    else None
                ),
                "extraction_confidence": extraction.get("confidence"),
                "needs_clarification": needs_clarification,
                "clarification_questions": (
                    extraction.get("clarification_questions") or []
                ),
                "instructions": [
                    safe_value(x)
                    for x in extraction.get("instructions", [])
                    if safe_value(x)
                ],
                "submission_method": safe_value(
                    extraction.get("submission_method")
                ),
                "required_files": [
                    safe_value(x)
                    for x in extraction.get("required_files", [])
                    if safe_value(x)
                ],
            })

            report["proposed"] += 1

            if needs_clarification:
                report["review_required"] += 1

        except Exception as exc:
            item["status"] = "extraction_failed"
            item["error_type"] = type(exc).__name__
            report["failed"] += 1

        report["messages"].append(item)

    report["total_messages"] = len(messages)
    report["generated_at"] = datetime.now().astimezone().isoformat()
    report["mode"] = "read_only_dry_run"

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = REPORT_DIR / f"gmail_task_dry_run_{timestamp}.json"

    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("=" * 70)
    print("DRY-RUN SUMMARY")
    print("=" * 70)
    print(f"Messages examined:       {report['total_messages']}")
    print(f"Proposed tasks:         {report['proposed']}")
    print(f"Existing duplicates:    {report['duplicates']}")
    print(f"Skipped:                {report['skipped']}")
    print(f"Review required:        {report['review_required']}")
    print(f"Extraction failures:     {report['failed']}")
    print(f"Tasks actually created: {report['created']}")
    print()

    for index, item in enumerate(report["messages"], start=1):
        print("-" * 70)
        print(f"{index}. {item.get('subject') or '(No subject)'}")
        print(f"   Category: {item.get('category')}")
        print(f"   Status: {item.get('status')}")

        if item.get("proposed_title"):
            print(f"   Proposed title: {item['proposed_title']}")

        if item.get("proposed_task_type"):
            print(f"   Task type: {item['proposed_task_type']}")

        if item.get("raw_deadline"):
            print(f"   Extracted deadline: {item['raw_deadline']}")

        if item.get("parsed_deadline"):
            print(f"   Parsed deadline: {item['parsed_deadline']}")

        if item.get("error_type"):
            print(f"   Error: {item['error_type']}")

    print()
    print(f"Report saved: {report_path}")
    print()
    print("SAFETY CHECK:")
    print("  Tasks created: 0")
    print("  Task statuses modified: 0")
    print("  Gmail modified: 0")
    print("  Email bodies saved: 0")
    print("=" * 70)


if __name__ == "__main__":
    main()
