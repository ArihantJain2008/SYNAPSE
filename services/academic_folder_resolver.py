
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from difflib import SequenceMatcher
import re

from services.assignment_folder_scanner import (
    AssignmentFolderScanner,
    FolderRecord,
)


@dataclass
class FolderResolution:
    success: bool
    destination_path: Optional[str]
    academic_year: Optional[str]
    semester: Optional[str]
    subject: Optional[str]
    work_type: Optional[str]
    status: str
    message: str
    alternatives: list[str]
    suggested_path: Optional[str] = None


class AcademicFolderResolver:
    """
    READ-ONLY resolver.

    Resolves academic context to existing folders.
    Never creates folders or modifies files.

    Exact matches may be resolved automatically.
    Partial/fuzzy matches are suggestions or ambiguous results.
    """

    FUZZY_THRESHOLD = 0.70

    def __init__(self, assignments_root: str | Path):
        self.root = Path(assignments_root).expanduser().resolve()
        self.scanner = AssignmentFolderScanner(self.root)

    @staticmethod
    def _normalize(value: str) -> str:
        return "".join(
            character.lower()
            for character in value
            if character.isalnum()
        )

    @staticmethod
    def _extract_identifier(value: str) -> Optional[str]:
        """
        Extract a trailing numeric identifier.

        Examples:
            Assignment 7 -> 7
            Assignmet 7  -> 7
            CIA 3         -> 3
            ESE 2         -> 2
            Assignment 4 & 5 -> 4&5
        """
        match = re.search(r"(\d+(?:\s*&\s*\d+)?)\s*$", value)

        if not match:
            return None

        return re.sub(r"\s+", "", match.group(1))

    @classmethod
    def _name_without_identifier(cls, value: str) -> str:
        identifier = cls._extract_identifier(value)

        if identifier is None:
            return cls._normalize(value)

        return cls._normalize(value[: value.rfind(identifier.split("&")[0])])

    def _find_named_folder(
        self,
        folders: list[FolderRecord],
        requested_name: str,
    ) -> list[FolderRecord]:

        requested = self._normalize(requested_name)

        # 1. Exact normalized match.
        exact_matches = [
            folder
            for folder in folders
            if self._normalize(folder.name) == requested
        ]

        if exact_matches:
            return exact_matches

        requested_identifier = self._extract_identifier(requested_name)

        # 2. Identifier-aware partial matching.
        #
        # Numbered requests must match the same identifier.
        # This prevents Assignment 7 from matching Assignment 1/2/3.
        partial_matches = []

        for folder in folders:
            candidate_identifier = self._extract_identifier(folder.name)

            if requested_identifier is not None:
                if candidate_identifier != requested_identifier:
                    continue

            candidate = self._normalize(folder.name)

            if requested in candidate or candidate in requested:
                partial_matches.append(folder)

        # Partial matching is only considered when the identifier
        # is compatible with the request.
        if partial_matches:
            return partial_matches

        return []

    def _fuzzy_candidates(
        self,
        folders: list[FolderRecord],
        requested_name: str,
    ) -> list[tuple[FolderRecord, float]]:

        requested_identifier = self._extract_identifier(requested_name)
        requested_base = self._name_without_identifier(requested_name)

        scored = []

        for folder in folders:
            candidate_identifier = self._extract_identifier(folder.name)

            # If the request includes an identifier, candidates must
            # have the same identifier. No number guessing.
            if requested_identifier is not None:
                if candidate_identifier != requested_identifier:
                    continue

            candidate_base = self._name_without_identifier(folder.name)

            score = SequenceMatcher(
                None,
                requested_base,
                candidate_base,
            ).ratio()

            # Matching identifiers are mandatory when present.
            # This score only measures spelling similarity.
            if score >= self.FUZZY_THRESHOLD:
                scored.append((folder, score))

        scored.sort(key=lambda item: item[1], reverse=True)

        return scored

    def resolve(
        self,
        academic_year: str,
        semester: str,
        subject: str,
        work_type: str,
        work_name: Optional[str] = None,
    ) -> FolderResolution:

        inventory = self.scanner.scan()

        # --------------------------------------------------
        # Resolve academic year
        # --------------------------------------------------

        years = [
            folder
            for folder in inventory.subfolders
            if "YEAR" in folder.name.upper()
        ]

        year_matches = self._find_named_folder(
            years,
            academic_year,
        )

        if len(year_matches) != 1:
            return FolderResolution(
                success=False,
                destination_path=None,
                academic_year=academic_year,
                semester=semester,
                subject=subject,
                work_type=work_type,
                status="year_not_resolved",
                message=f"Could not uniquely resolve year: {academic_year}",
                alternatives=[folder.name for folder in years],
            )

        year_folder = year_matches[0]

        # --------------------------------------------------
        # Resolve semester
        # --------------------------------------------------

        semester_folders = [
            folder
            for folder in year_folder.subfolders
            if folder.name.upper().startswith("SEM")
        ]

        semester_matches = self._find_named_folder(
            semester_folders,
            semester,
        )

        if len(semester_matches) != 1:
            return FolderResolution(
                success=False,
                destination_path=None,
                academic_year=year_folder.name,
                semester=semester,
                subject=subject,
                work_type=work_type,
                status="semester_not_resolved",
                message=f"Could not uniquely resolve semester: {semester}",
                alternatives=[folder.name for folder in semester_folders],
            )

        semester_folder = semester_matches[0]

        # --------------------------------------------------
        # Resolve subject
        # --------------------------------------------------

        subject_matches = self._find_named_folder(
            semester_folder.subfolders,
            subject,
        )

        if len(subject_matches) != 1:
            return FolderResolution(
                success=False,
                destination_path=None,
                academic_year=year_folder.name,
                semester=semester_folder.name,
                subject=subject,
                work_type=work_type,
                status="subject_not_resolved",
                message=f"Could not uniquely resolve subject: {subject}",
                alternatives=[
                    folder.name
                    for folder in semester_folder.subfolders
                ],
            )

        subject_folder = subject_matches[0]

        # --------------------------------------------------
        # Resolve requested work folder
        # --------------------------------------------------

        if work_name:
            work_matches = self._find_named_folder(
                subject_folder.subfolders,
                work_name,
            )

            # Exact/identifier-safe match.
            if len(work_matches) == 1:
                destination_folder = work_matches[0]

                return FolderResolution(
                    success=True,
                    destination_path=str(
                        self.root / destination_folder.relative_path
                    ),
                    academic_year=year_folder.name,
                    semester=semester_folder.name,
                    subject=subject_folder.name,
                    work_type=work_type,
                    status="existing_work_folder",
                    message="Existing work folder uniquely resolved.",
                    alternatives=[],
                )

            # Multiple matches: never choose automatically.
            if len(work_matches) > 1:
                return FolderResolution(
                    success=False,
                    destination_path=None,
                    academic_year=year_folder.name,
                    semester=semester_folder.name,
                    subject=subject_folder.name,
                    work_type=work_type,
                    status="ambiguous_work_folder",
                    message="Multiple folders match the requested name.",
                    alternatives=[
                        folder.name
                        for folder in work_matches
                    ],
                )

            # --------------------------------------------------
            # Identifier-aware fuzzy spelling suggestions
            # --------------------------------------------------

            fuzzy_matches = self._fuzzy_candidates(
                subject_folder.subfolders,
                work_name,
            )

            if fuzzy_matches:
                best_folder, best_score = fuzzy_matches[0]

                return FolderResolution(
                    success=False,
                    destination_path=None,
                    academic_year=year_folder.name,
                    semester=semester_folder.name,
                    subject=subject_folder.name,
                    work_type=work_type,
                    status="fuzzy_match_suggestion",
                    message=(
                        f"Possible folder match found: "
                        f"{best_folder.name} "
                        f"(spelling similarity {best_score:.0%}). "
                        f"User confirmation is required."
                    ),
                    alternatives=[
                        f"{folder.name} ({score:.0%})"
                        for folder, score in fuzzy_matches
                    ],
                    suggested_path=str(
                        self.root / best_folder.relative_path
                    ),
                )

        # --------------------------------------------------
        # No specific work folder resolved
        # --------------------------------------------------

        return FolderResolution(
            success=True,
            destination_path=str(
                self.root / subject_folder.relative_path
            ),
            academic_year=year_folder.name,
            semester=semester_folder.name,
            subject=subject_folder.name,
            work_type=work_type,
            status="subject_resolved",
            message=(
                "Subject resolved, but no specific work folder "
                "was uniquely identified."
            ),
            alternatives=[
                folder.name
                for folder in subject_folder.subfolders
            ],
        )
