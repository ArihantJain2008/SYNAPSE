from services.academic_email_extractor import _recover_actionable_instructions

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

# Test 1: Recover a missing CRUD instruction
instructions = [
    {
        "value": "Implement database connectivity using JDBC.",
        "evidence": "Implement database connectivity using JDBC."
    }
]

body = (
    "Implement database connectivity using JDBC. "
    "Create a Java program to connect to a database and perform "
    "insert, update, delete and display operations. "
    "Submit by 20 November 2026."
)

_recover_actionable_instructions(instructions, body, "assignment")

crud_instruction = (
    "Create a Java program to connect to a database and perform "
    "insert, update, delete and display operations."
)

check(
    "Missing CRUD instruction is recovered",
    any(item.get("value") == crud_instruction for item in instructions)
)

# Test 2: Existing instruction is not duplicated
check(
    "Existing JDBC instruction is not duplicated",
    sum(
        item.get("value") == "Implement database connectivity using JDBC."
        for item in instructions
    ) == 1
)

# Test 3: Negative submission statement is removed
instructions = [
    {
        "value": "No assignment or submission is required.",
        "evidence": "No assignment or submission is required."
    }
]

_recover_actionable_instructions(
    instructions,
    "The department seminar will take place on 20 November 2026. "
    "No assignment or submission is required.",
    "announcement"
)

check(
    "Negative submission statement is removed from instructions",
    not any(
        "no assignment or submission is required" in item.get("value", "").lower()
        for item in instructions
    )
)

# Test 4: Announcement does not gain assignment instructions
instructions = []

_recover_actionable_instructions(
    instructions,
    "The department seminar will take place on 20 November 2026. "
    "Students are invited to attend.",
    "announcement"
)

check(
    "Non-assessment announcement does not receive recovered instructions",
    len(instructions) == 0
)

# Test 5: Already-extracted CRUD instruction is not duplicated
instructions = [
    {
        "value": crud_instruction,
        "evidence": crud_instruction
    }
]

_recover_actionable_instructions(
    instructions,
    body,
    "assignment"
)

check(
    "Already-extracted CRUD instruction is not duplicated",
    sum(item.get("value") == crud_instruction for item in instructions) == 1
)

print()
print(f"Results: {passed}/{passed + failed} passed")

if failed:
    raise SystemExit(1)
