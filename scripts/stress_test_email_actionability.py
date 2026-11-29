from services.email_actionability_rules import EmailActionabilityRules

engine = EmailActionabilityRules()

cases = [
    # Task / calendar overlap
    ("Java Assignment due November 25",
     "Submit Assignment 4 by November 25, 2026. It covers the topic discussed before the midterm.",
     "CREATE_TASK"),

    # Completed exam results
    ("NPTEL Exam Results Published",
     "The exam is completed and results have been published. View your marks.",
     "NO_ACTION"),

    # Optional opportunity
    ("Optional AI Workshop Registration",
     "Students can voluntarily register for an AI workshop. Participation is optional.",
     "OPPORTUNITY"),

    # Promotional course email
    ("Special offer on AI courses",
     "Save 40 percent on our online courses. Subscribe today.",
     "NO_ACTION"),

    # Class announcement with no date
    ("Java class announcement",
     "The professor has shared an important announcement for the Java class.",
     "NEEDS_REVIEW"),

    # Study material containing lecture words
    ("Computer Networks Lecture Notes",
     "Download the PDF notes and study material for the networking lecture.",
     "SAVE_MATERIAL"),

    # Registration obligation
    ("Mandatory Hackathon Registration",
     "All participants must register by November 25, 2026.",
     "CREATE_TASK"),

    # Policy announcement
    ("University Policy: Smart Glasses",
     "The university has announced a new policy prohibiting smart glasses on campus.",
     "NEEDS_REVIEW"),

    # Event with explicit date
    ("Python Workshop on November 25",
     "The workshop will take place on November 25, 2026 at 2 PM.",
     "ADD_TO_CALENDAR"),

    # Deadline for optional opportunity
    ("Scholarship Application Open",
     "Students may apply for this scholarship by December 10, 2026.",
     "OPPORTUNITY"),

    # Assignment without a date
    ("Submit your database project",
     "Students must submit the database project through Classroom.",
     "CREATE_TASK"),

    # Material versus event keyword
    ("Semester study resources",
     "Download semester notes, slides and lecture PDFs from the portal.",
     "SAVE_MATERIAL"),

    # Result should not become an upcoming calendar item
    ("Midterm marks released",
     "Your midterm examination marks have been published.",
     "NO_ACTION"),

    # Ambiguous academic update
    ("New course available: YUVA AI for ALL",
     "A new course is available. Learn more about the program.",
     "NEEDS_REVIEW"),

    # Generic non-academic message
    ("Your shopping order has shipped",
     "Your order has been dispatched and is on its way.",
     "NO_ACTION"),
]

passed = 0
failed = []

print("=" * 70)
print("EMAIL ACTIONABILITY RULES - STRESS TEST")
print("=" * 70)

for i, (subject, body, expected) in enumerate(cases, 1):
    result = engine.classify(subject, body)
    actual = result["action"]
    ok = actual == expected

    if ok:
        passed += 1
    else:
        failed.append((subject, expected, actual))

    print(f"{i:02}. {'PASS' if ok else 'FAIL'}")
    print(f"    Subject:  {subject}")
    print(f"    Expected: {expected}")
    print(f"    Actual:   {actual}")
    print(f"    Rule:     {result['matched_rule']}")
    print()

print("=" * 70)
print(f"RESULT: {passed}/{len(cases)} passed")
print(f"Accuracy: {passed / len(cases) * 100:.1f}%")

if failed:
    print("\nFAILURES:")
    for subject, expected, actual in failed:
        print(f"- {subject}: expected {expected}, got {actual}")
else:
    print("\nAll stress-test cases passed.")
