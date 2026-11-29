import json
import re
from pathlib import Path
from datetime import date
from typing import Optional

class AcademicContextManager:
    """
    Read-only manager for AcademicAI's academic context configuration.

    Responsibilities:
    - Load academic context from JSON.
    - Retrieve current year and semester.
    - Retrieve configured semester subjects.
    - Validate academic context.
    - Match subjects using exact normalized names only.
    - Retrieve explicit task-level overrides.

    This service does NOT:
    - Guess academic context.
    - Fuzzy-match subjects.
    - Modify configuration.
    - Create academic folders.
    """

    VALID_YEARS = {
        "1ST YEAR",
        "2ND YEAR",
        "3RD YEAR",
        "4TH YEAR",
    }

    VALID_SEMESTERS = {
        "SEM 1",
        "SEM 2",
        "SEM 3",
        "SEM 4",
        "SEM 5",
        "SEM 6",
        "SEM 7",
        "SEM 8",
    }

    def __init__(self, config_path="config/academic_context.json"):
        self.config_path = Path(config_path)
        self.config = self._load_config()

    def _load_config(self):
        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Academic context configuration not found: "
                f"{self.config_path}"
            )

        try:
            with self.config_path.open("r", encoding="utf-8") as file:
                config = json.load(file)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "Academic context configuration contains invalid JSON."
            ) from exc

        if not isinstance(config, dict):
            raise ValueError("Configuration root must be a JSON object.")

        required_keys = {
            "version",
            "current_context",
            "semester_subjects",
            "task_overrides",
            "settings",
        }

        missing = required_keys - config.keys()

        if missing:
            raise ValueError(
                f"Missing configuration keys: {sorted(missing)}"
            )

        if not isinstance(config["current_context"], dict):
            raise ValueError("current_context must be an object.")

        if not isinstance(config["semester_subjects"], dict):
            raise ValueError("semester_subjects must be an object.")

        if not isinstance(config["task_overrides"], dict):
            raise ValueError("task_overrides must be an object.")

        if not isinstance(config["settings"], dict):
            raise ValueError("settings must be an object.")

        return config

    @staticmethod
    def normalize_name(value: str) -> str:
        if not isinstance(value, str):
            return ""

        return re.sub(
            r"[^a-z0-9]+",
            " ",
            value.lower()
        ).strip()

    @staticmethod
    def _normalize_context_value(value):
        if not isinstance(value, str):
            return None

        value = value.strip().upper()

        return value or None

    def get_current_context(self) -> dict:
        context = self.config["current_context"]

        return {
            "academic_year": context.get("academic_year"),
            "semester": context.get("semester"),
            "effective_from": context.get("effective_from"),
        }
    
    def get_active_context(self, as_of: Optional[date] = None) -> dict:
        """
        Return the configured context only if its effective date has arrived.

        Future contexts are not activated early.
        No previous context is guessed if one is not configured.
        """
        configured = self.get_current_context()

        effective_from = configured.get("effective_from")

        if not effective_from:
            return {
                "status": "date_not_configured",
                "active": False,
                "context": None,
                "configured_context": configured,
                "message": "No effective date is configured.",
            }

        try:
            activation_date = date.fromisoformat(effective_from)
        except (TypeError, ValueError):
            return {
                "status": "invalid_effective_date",
                "active": False,
                "context": None,
                "configured_context": configured,
                "message": "The effective date is invalid.",
            }

        current_date = as_of or date.today()

        if current_date < activation_date:
            return {
                "status": "not_yet_active",
                "active": False,
                "context": None,
                "configured_context": configured,
                "activation_date": activation_date.isoformat(),
                "message": (
                    f"Configured context activates on "
                    f"{activation_date.isoformat()}."
                ),
            }

        validation = self.validate_context(
            configured.get("academic_year"),
            configured.get("semester"),
        )

        if not validation["valid"]:
            return {
                "status": "invalid_context",
                "active": False,
                "context": None,
                "configured_context": configured,
                "errors": validation["errors"],
            }

        active_context = {
            "academic_year": validation["academic_year"],
            "semester": validation["semester"],
            "effective_from": activation_date.isoformat(),
        }

        return {
            "status": "active",
            "active": True,
            "context": active_context,
            "configured_context": configured,
            "activation_date": activation_date.isoformat(),
            "message": "Academic context is active.",
        }

    def get_current_year_and_semester(self) -> dict:
        context = self.get_current_context()

        return {
            "academic_year": context["academic_year"],
            "semester": context["semester"],
        }

    def validate_context(
        self,
        academic_year: Optional[str],
        semester: Optional[str],
    ) -> dict:
        year = self._normalize_context_value(academic_year)
        sem = self._normalize_context_value(semester)

        errors = []

        if year is None:
            errors.append("Academic year is required.")
        elif year not in self.VALID_YEARS:
            errors.append(f"Invalid academic year: {year}")

        if sem is None:
            errors.append("Semester is required.")
        elif sem not in self.VALID_SEMESTERS:
            errors.append(f"Invalid semester: {sem}")

        if year and sem:
            year_number = int(year[0])

            semester_number = int(
                re.search(r"\d+", sem).group()
            )

            expected_semesters = {
                1: {1, 2},
                2: {3, 4},
                3: {5, 6},
                4: {7, 8},
            }

            if (
                year_number in expected_semesters
                and semester_number
                not in expected_semesters[year_number]
            ):
                errors.append(
                    f"{sem} does not belong to {year}."
                )

        return {
            "valid": len(errors) == 0,
            "academic_year": year,
            "semester": sem,
            "errors": errors,
        }

    def get_subjects(
        self,
        academic_year: Optional[str] = None,
        semester: Optional[str] = None,
    ) -> list:
        if academic_year is None or semester is None:
            current = self.get_current_context()

            academic_year = academic_year or current["academic_year"]
            semester = semester or current["semester"]

        validation = self.validate_context(
            academic_year,
            semester,
        )

        if not validation["valid"]:
            return []

        year = validation["academic_year"]
        sem = validation["semester"]

        subjects = (
            self.config["semester_subjects"]
            .get(year, {})
            .get(sem, [])
        )

        return list(subjects) if isinstance(subjects, list) else []

    def match_subject(
        self,
        requested_subject: str,
        academic_year: Optional[str] = None,
        semester: Optional[str] = None,
    ) -> dict:
        subjects = self.get_subjects(
            academic_year=academic_year,
            semester=semester,
        )

        requested_normalized = self.normalize_name(
            requested_subject
        )

        if not requested_normalized:
            return {
                "matched": False,
                "subject": None,
                "status": "subject_required",
                "alternatives": subjects,
            }

        matches = [
            subject
            for subject in subjects
            if self.normalize_name(subject)
            == requested_normalized
        ]

        if len(matches) == 1:
            return {
                "matched": True,
                "subject": matches[0],
                "status": "exact_match",
                "alternatives": [],
            }

        if len(matches) > 1:
            return {
                "matched": False,
                "subject": None,
                "status": "ambiguous_match",
                "alternatives": matches,
            }

        return {
            "matched": False,
            "subject": None,
            "status": "subject_not_found",
            "alternatives": subjects,
        }

    def get_task_override(self, task_id: str) -> Optional[dict]:
        if not isinstance(task_id, str) or not task_id.strip():
            return None

        override = self.config["task_overrides"].get(
            task_id.strip()
        )

        if not isinstance(override, dict):
            return None

        return dict(override)

    def get_setting(self, setting_name: str, default=None):
        return self.config["settings"].get(
            setting_name,
            default,
        )

    def get_context_for_task(
        self,
        task_id: str,
        as_of: Optional[date] = None,
    ) -> dict:
        override = self.get_task_override(task_id)

        # Explicit task overrides take precedence over the global context.
        if override:
            validation = self.validate_context(
                override.get("academic_year"),
                override.get("semester"),
            )

            if validation["valid"]:
                return {
                    "source": "task_override",
                    "academic_year": validation["academic_year"],
                    "semester": validation["semester"],
                    "subject": override.get("subject"),
                    "valid": True,
                    "active": True,
                    "errors": [],
                }

            return {
                "source": "task_override",
                "academic_year": override.get("academic_year"),
                "semester": override.get("semester"),
                "subject": override.get("subject"),
                "valid": False,
                "active": False,
                "errors": validation["errors"],
            }

        # Global context must respect its activation date.
        active = self.get_active_context(as_of=as_of)

        if not active["active"]:
            return {
                "source": "current_context",
                "academic_year": None,
                "semester": None,
                "subject": None,
                "valid": False,
                "active": False,
                "status": active["status"],
                "configured_context": active["configured_context"],
                "errors": [],
                "message": active["message"],
            }

        context = active["context"]

        return {
            "source": "current_context",
            "academic_year": context["academic_year"],
            "semester": context["semester"],
            "subject": None,
            "valid": True,
            "active": True,
            "errors": [],
        }