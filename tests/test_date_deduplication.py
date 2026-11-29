from services.academic_email_extractor import _apply_semantic_safeguards

passed = 0
failed = 0

def check(name, condition):
    global passed, failed
    if condition:
        print(f"PASS: {name}")
        passed += 1
    else:
        print(f"FAIL: {name}")
        failed += 1

def run_safeguards(dates):
    data = {
        "deadline": {"value": None, "evidence": None},
        "submission_method": {"value": None, "evidence": None},
        "required_files": [],
        "important_dates": dates,
    }
    _apply_semantic_safeguards(data)
    return data["important_dates"]

# Test 1: Generic duplicate should be replaced by deadline-labelled entry
dates = run_safeguards([
    {
        "label": "date",
        "date_text": "20 November 2026",
        "evidence": "20 November 2026"
    },
    {
        "label": "Submission deadline",
        "date_text": "20 November 2026",
        "evidence": "Submit by 20 November 2026."
    }
])

check(
    "Generic date duplicate is replaced by deadline label",
    len(dates) == 1 and "deadline" in dates[0]["label"].lower()
)

# Test 2: Two meaningful events on the same date must both remain
dates = run_safeguards([
    {
        "label": "Java practical deadline",
        "date_text": "20 November 2026",
        "evidence": "Java practical deadline is 20 November 2026."
    },
    {
        "label": "German exam",
        "date_text": "20 November 2026",
        "evidence": "German exam is scheduled for 20 November 2026."
    }
])

check(
    "Two distinct events on the same date are preserved",
    len(dates) == 2
)

# Test 3: Different dates must remain
dates = run_safeguards([
    {
        "label": "Java practical deadline",
        "date_text": "20 November 2026",
        "evidence": "Java practical deadline is 20 November 2026."
    },
    {
        "label": "German exam",
        "date_text": "21 November 2026",
        "evidence": "German exam is scheduled for 21 November 2026."
    }
])

check(
    "Events on different dates are preserved",
    len(dates) == 2
)

print()
print(f"Results: {passed}/{passed + failed} passed")

if failed:
    raise SystemExit(1)
