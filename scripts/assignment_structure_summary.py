from pathlib import Path
from collections import Counter
import sys
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.assignment_folder_scanner import AssignmentFolderScanner


ROOT = Path(
    r"C:\Users\Arihant Jain\OneDrive\Desktop\Assignments"
)


# ---------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------

def normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def classify_work_folder(name: str) -> str:
    normalized = normalize_name(name)
    compact = normalized.replace(" ", "")

    if "cia" in compact:
        return "CIA"

    if compact.startswith("ese"):
        return "ESE"

    if "practical" in normalized or "lab" in normalized:
        return "Practical"

    if "classactivity" in compact or "classassignment" in compact:
        return "Class Activity"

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

    return "Miscellaneous / Unclassified"


def is_semester_folder(folder) -> bool:
    return folder.name.strip().upper().startswith("SEM")


def is_year_folder(folder) -> bool:
    return "YEAR" in folder.name.upper()


# ---------------------------------------------------------
# Inventory helpers
# ---------------------------------------------------------

def count_tree(record):
    """
    Counts scanned folders and files.
    Dependency/environment directories are counted separately.
    """
    folders = 1
    files = len(record.files)
    dependencies = len(record.dependency_directories)

    for subfolder in record.subfolders:
        sub_folders, sub_files, sub_dependencies = count_tree(subfolder)

        folders += sub_folders
        files += sub_files
        dependencies += sub_dependencies

    return folders, files, dependencies


def collect_extensions(record, counter):
    for file in record.files:
        counter[file.extension or "[no extension]"] += 1

    for subfolder in record.subfolders:
        collect_extensions(subfolder, counter)


def print_folder_details(folder, indent=0):
    prefix = " " * indent

    folder_count, file_count, dependency_count = count_tree(folder)

    print(
        f"{prefix}{folder.name}: "
        f"{folder_count} folders, "
        f"{file_count} files, "
        f"{dependency_count} dependency/environment directories"
    )

    extensions = Counter()
    collect_extensions(folder, extensions)

    if extensions:
        print(
            f"{prefix}  File types: "
            + ", ".join(
                f"{ext}: {count}"
                for ext, count in extensions.most_common(6)
            )
        )

    # Immediate child folders classified by work type.
    if folder.subfolders:
        print(f"{prefix}  Work folders:")

        for child in folder.subfolders:
            category = classify_work_folder(child.name)

            child_folders, child_files, child_dependencies = count_tree(child)

            print(
                f"{prefix}    [{category}] {child.name} "
                f"({child_folders} folders, "
                f"{child_files} files, "
                f"{child_dependencies} dependency dirs)"
            )

    # Dependency/environment folders directly in this folder.
    if folder.dependency_directories:
        print(f"{prefix}  Dependency/environment folders:")

        for dependency in folder.dependency_directories:
            print(f"{prefix}    - {dependency} (contents not scanned)")


# ---------------------------------------------------------
# Main report
# ---------------------------------------------------------

scanner = AssignmentFolderScanner(ROOT)
inventory = scanner.scan()

print("=" * 80)
print("ACADEMIC ASSIGNMENT STRUCTURE SUMMARY")
print("=" * 80)

for year in inventory.subfolders:
    if not is_year_folder(year):
        continue

    print(f"\n{'=' * 80}")
    print(year.name)
    print("=" * 80)

    # Semester folders are identified strictly by their names.
    semester_folders = [
        folder for folder in year.subfolders
        if is_semester_folder(folder)
    ]

    # Everything else directly under the year is not assumed to be a semester.
    other_year_folders = [
        folder for folder in year.subfolders
        if not is_semester_folder(folder)
    ]

    # -----------------------------------------------------
    # Year-level folders
    # -----------------------------------------------------

    if other_year_folders:
        print("\nYEAR-LEVEL / OTHER FOLDERS")
        print("-" * 80)

        for folder in other_year_folders:
            print_folder_details(folder, indent=2)

    # -----------------------------------------------------
    # Semester folders
    # -----------------------------------------------------

    for semester in semester_folders:
        print(f"\n{semester.name}")
        print("-" * 80)

        # Only immediate folders beneath a semester are treated as subjects.
        subjects = semester.subfolders

        if not subjects:
            print("  No subject folders found.")
            continue

        for subject in subjects:
            print_folder_details(subject, indent=2)

# ---------------------------------------------------------
# Overall totals
# ---------------------------------------------------------

total_folders, total_files, total_dependencies = count_tree(inventory)

extensions = Counter()
collect_extensions(inventory, extensions)

print("\n" + "=" * 80)
print("OVERALL INVENTORY")
print("=" * 80)

print("Root:", scanner.root_path)
print("Scanned folders:", total_folders)
print("Scanned files:", total_files)
print(
    "Recognized dependency/environment directories:",
    total_dependencies,
)

if extensions:
    print("\nMost common file types:")

    for extension, count in extensions.most_common(15):
        print(f"  {extension}: {count}")

print("\nSUMMARY COMPLETE — READ ONLY")