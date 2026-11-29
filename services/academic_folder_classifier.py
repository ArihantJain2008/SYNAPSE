import re


def normalize_name(name: str) -> str:
    """Normalize folder names for conservative classification."""
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def classify_work_folder(name: str) -> str:
    """
    Classify a folder using its name only.

    Unknown or ambiguous names are deliberately left unclassified.
    """

    normalized = normalize_name(name)
    compact = normalized.replace(" ", "")

    # Higher-specificity categories must come first.
    if "classactivity" in compact or "classassignment" in compact:
        return "Class Activity"

    if "cia" in compact:
        return "CIA"

    if compact.startswith("ese"):
        return "ESE"

    if "practical" in normalized or "lab" in normalized:
        return "Practical"

    if "assignment" in normalized or "assign" in normalized:
        return "Assignment"

    if "project" in normalized:
        return "Project"

    if "practice" in normalized:
        return "Practice"

    if "quiz" in normalized or "test" in normalized:
        return "Quiz/Test"

    if "notes" in normalized or "note" in normalized:
        return "Notes"

    return "Unclassified"
