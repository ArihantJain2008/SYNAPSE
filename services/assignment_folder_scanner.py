from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional


@dataclass
class FileRecord:
    name: str
    relative_path: str
    extension: str
    size_bytes: int
    category: str


@dataclass
class FolderRecord:
    name: str
    relative_path: str
    inferred_year: Optional[str]
    inferred_semester: Optional[str]
    inferred_subject: Optional[str]
    files: list[FileRecord]
    subfolders: list["FolderRecord"]
    dependency_directories: list[str]


class AssignmentFolderScanner:
    """
    READ-ONLY scanner for the user's assignment directory.

    Safety:
    - Does not create, rename, move, delete, or modify filesystem items.
    - Does not read file contents.
    - Collects names and metadata only.
    - Recognizes dependency/environment folders without scanning their contents.
    """

    CODE_EXTENSIONS = {
        ".py", ".java", ".cpp", ".c", ".cs", ".js",
        ".ts", ".html", ".css", ".sql", ".ipynb",
        ".php", ".r", ".go", ".rs",
    }

    DOCUMENT_EXTENSIONS = {
        ".doc", ".docx", ".odt", ".txt", ".rtf",
    }

    IMAGE_EXTENSIONS = {
        ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
    }

    DEPENDENCY_DIRECTORY_NAMES = {
        "node_modules",
        "venv",
        ".venv",
        "env",
        "virtualenv",
        "site-packages",
    }

    IGNORED_DIRECTORY_NAMES = {
        ".git",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".cache",
        "coverage",
        "dist",
        "build",
        ".next",
        "target",
    }

    def __init__(self, root_path: str | Path):
        self.root_path = Path(root_path).expanduser().resolve()

        if not self.root_path.exists():
            raise FileNotFoundError(
                f"Assignment root does not exist: {self.root_path}"
            )

        if not self.root_path.is_dir():
            raise NotADirectoryError(
                f"Assignment root is not a directory: {self.root_path}"
            )

    def _classify_file(self, extension: str) -> str:
        extension = extension.lower()

        if extension in self.CODE_EXTENSIONS:
            return "code"

        if extension in self.DOCUMENT_EXTENSIONS:
            return "document"

        if extension == ".pdf":
            return "pdf"

        if extension in self.IMAGE_EXTENSIONS:
            return "image"

        if extension in {".xlsx", ".xls", ".csv"}:
            return "spreadsheet/data"

        if extension in {".ppt", ".pptx"}:
            return "presentation"

        if extension in {".zip", ".rar", ".7z"}:
            return "archive"

        return "other"

    def _infer_context(self, relative_path: Path):
        parts = relative_path.parts

        year = None
        semester = None
        subject = None

        for part in parts:
            upper = part.upper()

            if "YEAR" in upper:
                year = part

            if upper.startswith("SEM"):
                semester = part

        # Infer subject as the folder immediately following SEMx.
        for index, part in enumerate(parts):
            if part.upper().startswith("SEM"):
                if index + 1 < len(parts):
                    subject = parts[index + 1]
                break

        return year, semester, subject

    def _scan_folder(self, folder_path: Path) -> FolderRecord:
        relative_path = folder_path.relative_to(self.root_path)

        year, semester, subject = self._infer_context(relative_path)

        files: list[FileRecord] = []
        subfolders: list[FolderRecord] = []
        dependency_directories: list[str] = []

        try:
            entries = sorted(
                folder_path.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower()),
            )
        except (PermissionError, OSError):
            entries = []

        for entry in entries:
            try:
                if entry.is_dir():
                    directory_name = entry.name.lower()

                    # Ignore generated/cache directories.
                    if directory_name in self.IGNORED_DIRECTORY_NAMES:
                        continue

                    # Recognize dependency/environment folders,
                    # but do not recursively scan their contents.
                    if directory_name in self.DEPENDENCY_DIRECTORY_NAMES:
                        dependency_directories.append(entry.name)
                        continue

                    # Recursively scan normal directories.
                    subfolders.append(self._scan_folder(entry))

                elif entry.is_file():
                    extension = entry.suffix.lower()

                    files.append(
                        FileRecord(
                            name=entry.name,
                            relative_path=str(
                                entry.relative_to(self.root_path)
                            ),
                            extension=extension,
                            size_bytes=entry.stat().st_size,
                            category=self._classify_file(extension),
                        )
                    )

            except (PermissionError, OSError):
                # Skip inaccessible items safely.
                continue

        return FolderRecord(
            name=folder_path.name,
            relative_path=str(relative_path),
            inferred_year=year,
            inferred_semester=semester,
            inferred_subject=subject,
            files=files,
            subfolders=subfolders,
            dependency_directories=dependency_directories,
        )

    def scan(self) -> FolderRecord:
        """Return a metadata-only inventory of the assignment directory."""
        return self._scan_folder(self.root_path)

    @staticmethod
    def print_tree(record: FolderRecord, indent: int = 0):
        prefix = "  " * indent

        print(f"{prefix}[DIR] {record.name}")

        # Display recognized environments/dependencies without scanning them.
        for dependency in record.dependency_directories:
            print(
                f"{prefix}  [DEPENDENCY/ENVIRONMENT] "
                f"{dependency} (contents not scanned)"
            )

        for file_record in record.files:
            print(
                f"{prefix}  [FILE] {file_record.name} "
                f"({file_record.category}, "
                f"{file_record.size_bytes} bytes)"
            )

        for subfolder in record.subfolders:
            AssignmentFolderScanner.print_tree(
                subfolder,
                indent + 1,
            )

    @staticmethod
    def to_dict(record: FolderRecord) -> dict:
        return asdict(record)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage:")
        print(
            'python services/assignment_folder_scanner.py '
            '"<Assignments folder path>"'
        )
        raise SystemExit(1)

    assignments_root = Path(sys.argv[1])

    scanner = AssignmentFolderScanner(assignments_root)
    inventory = scanner.scan()

    print("\n=== ASSIGNMENT DIRECTORY INVENTORY ===\n")
    scanner.print_tree(inventory)

    print("\n=== SCAN SUMMARY ===")
    print("Root:", scanner.root_path)

    def count_items(record: FolderRecord):
        folder_count = 1
        file_count = len(record.files)
        dependency_count = len(record.dependency_directories)

        for subfolder in record.subfolders:
            sub_folders, sub_files, sub_dependencies = count_items(subfolder)

            folder_count += sub_folders
            file_count += sub_files
            dependency_count += sub_dependencies

        return folder_count, file_count, dependency_count

    folder_count, file_count, dependency_count = count_items(inventory)

    print("Scanned folders:", folder_count)
    print("Scanned files:", file_count)
    print("Recognized dependency/environment directories:", dependency_count)
    print("\nREAD-ONLY SCAN COMPLETE.")