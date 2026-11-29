from services.email_actionability_rules import EmailActionabilityRules

engine = EmailActionabilityRules()

samples = [
    {
        "subject": "Java Assignment 4 Submission",
        "body": "Complete the JDBC assignment and submit the source code through Google Classroom by November 25, 2026.",
        "expected": "CREATE_TASK",
    },
    {
        "subject": "Your NPTEL exam results are out",
        "body": "Your exam results have been published.",
        "expected": "NO_ACTION",
    },
    {
        "subject": "Upcoming Java midterm exam scheduled for November 25",
        "body": "The examination will be conducted on November 25, 2026.",
        "expected": "ADD_TO_CALENDAR",
    },
    {
        "subject": "Competition Launch: Santa 2026 - The Elf Calculator",
        "body": "Join our programming competition. Submit your entry by January 21, 2027. Prizes available.",
        "expected": "OPPORTUNITY",
    },
    {
        "subject": "Save on Google training for ₹7,499/year",
        "body": "Limited-time offer. Subscribe today.",
        "expected": "NO_ACTION",
    },
    {
        "subject": "Ready: YUVA AI for ALL",
        "body": "A new AI course is available for students. Learn more about the course.",
        "expected": "NEEDS_REVIEW",
    },
    {
        "subject": "Computer Networks Unit 5 Notes",
        "body": "Download the study material and lecture notes for your semester course.",
        "expected": "SAVE_MATERIAL",
    },
    {
        "subject": "University policy update: Smart Glasses",
        "body": "The university has announced a new policy regarding smart glasses on campus.",
        "expected": "NEEDS_REVIEW",
    },
]

correct = 0

for i, sample in enumerate(samples, 1):
    result = engine.classify(sample["subject"], sample["body"])
    passed = result["action"] == sample["expected"]
    correct += passed

    print(f"{i}. {'PASS' if passed else 'FAIL'}")
    print(f"   Subject: {sample['subject']}")
    print(f"   Expected: {sample['expected']}")
    print(f"   Actual:   {result['action']}")
    print(f"   Rule:     {result['matched_rule']}")
    print(f"   Date:     {result['date_hint']}")
    print()

print(f"Accuracy on synthetic cases: {correct}/{len(samples)}")
