import json
from datetime import datetime
from pathlib import Path

from services.gmail_academic_processing_service import GmailAcademicProcessingService
from services.email_actionability_rules import EmailActionabilityRules

REPORT_DIR = Path("workspace")
REPORT_DIR.mkdir(exist_ok=True)


def classify_action(message, rules):
    subject = str(message.get("subject") or "")
    category = str(message.get("category") or "other").lower()
    body = str(message.get("body") or "")
    body_status = message.get("body_status") or "unknown"

    # Hard safety gates for incomplete or failed retrieval.
    if message.get("body_truncated"):
        return {
            "subject": subject,
            "category": category,
            "action": "NEEDS_REVIEW",
            "reason": "Body truncated; full context unavailable.",
            "confidence": "high",
            "matched_rule": "body_truncated",
            "date_hint": None,
            "body_status": body_status,
        }

    if body_status == "retrieval_failed":
        return {
            "subject": subject,
            "category": category,
            "action": "NEEDS_REVIEW",
            "reason": "Body retrieval failed; context unavailable.",
            "confidence": "high",
            "matched_rule": "retrieval_failed",
            "date_hint": None,
            "body_status": body_status,
        }

    # Classify even when the processing service skipped body retrieval.
    decision = rules.classify(
        subject=subject,
        body=body,
        category=category,
    )

    action = decision["action"]
    confidence = decision["confidence"]
    reason = decision["reason"]
    matched_rule = decision["matched_rule"]

    # Subject-only results can suggest actions but cannot trigger them.
    if not body.strip() and action not in ("NO_ACTION", "NEEDS_REVIEW"):
        original_action = action
        action = "NEEDS_REVIEW"
        confidence = "low"
        reason = (
            f"Subject suggests {original_action}, but email body is unavailable. "
            "Review before taking action."
        )
        matched_rule = f"subject_only_{matched_rule}"

    return {
        "subject": subject,
        "category": category,
        "action": action,
        "reason": reason,
        "confidence": confidence,
        "matched_rule": matched_rule,
        "date_hint": decision.get("date_hint"),
        "body_status": body_status,
    }

def main():
    print("=" * 70)
    print("ACADEMIC AI - RULE-BASED GMAIL ACTIONABILITY DRY RUN")
    print("=" * 70)
    print("Mode: READ-ONLY")
    print("Classifier: Deterministic rules")
    print("NPU/GPU model inference: DISABLED")
    print("Task creation: DISABLED")
    print("Task status updates: DISABLED")
    print("Gmail modifications: DISABLED")
    print("Email bodies: NOT printed or saved")
    print()

    processor = GmailAcademicProcessingService()
    rules = EmailActionabilityRules()

    report = processor.process_recent_messages(max_results=10)
    messages = report.get("messages", [])

    results = [
        classify_action(message, rules)
        for message in messages
    ]

    counts = {}
    for result in results:
        action = result["action"]
        counts[action] = counts.get(action, 0) + 1

    print("=" * 70)
    print("ACTIONABILITY SUMMARY")
    print("=" * 70)
    print(f"Messages examined: {len(messages)}")

    for action in [
        "CREATE_TASK",
        "ADD_TO_CALENDAR",
        "SAVE_MATERIAL",
        "OPPORTUNITY",
        "NEEDS_REVIEW",
        "NO_ACTION",
    ]:
        print(f"{action:<20}: {counts.get(action, 0)}")

    print()
    print("-" * 70)

    for index, result in enumerate(results, 1):
        print(f"{index}. {result['subject']}")
        print(f"   Category: {result['category']}")
        print(f"   Proposed action: {result['action']}")
        print(f"   Confidence: {result['confidence']}")
        print(f"   Rule: {result['matched_rule']}")
        print(f"   Reason: {result['reason']}")
        if result.get("date_hint"):
            print(f"   Date hint: {result['date_hint']}")
        print("-" * 70)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = REPORT_DIR / f"gmail_rules_dry_run_{timestamp}.json"

    output = {
        "timestamp": datetime.now().isoformat(),
        "mode": "read_only_rule_based_dry_run",
        "classifier": "EmailActionabilityRules",
        "messages_examined": len(messages),
        "action_counts": counts,
        "results": results,
        "safety": {
            "tasks_created": 0,
            "task_statuses_modified": 0,
            "gmail_modified": 0,
            "email_bodies_saved": 0,
            "model_inference": 0,
        },
    }

    report_path.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print()
    print(f"Report saved: {report_path.resolve()}")
    print()
    print("SAFETY CHECK:")
    print("  Tasks created: 0")
    print("  Task statuses modified: 0")
    print("  Gmail modified: 0")
    print("  Email bodies saved: 0")
    print("  NPU/GPU model inference: 0")
    print("=" * 70)


if __name__ == "__main__":
    main()

