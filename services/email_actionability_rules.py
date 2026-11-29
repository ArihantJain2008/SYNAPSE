import re
from typing import Any


class EmailActionabilityRules:
    """Deterministic local-only classifier. No model inference."""

    RESULT_PATTERNS = [
        r"\bexam results?\b",
        r"\bresults? (?:are|have been|were) (?:out|declared|published)\b",
        r"\bmarks? (?:are|have been) published\b",
        r"\bscores? (?:are|have been) released\b",
    ]

    PROMO_PATTERNS = [
        r"\bdiscount\b",
        r"\bsave on\b",
        r"\blimited[- ]time offer\b",
        r"\bpromo(?:tion)?\b",
        r"\bsubscribe\b",
        r"\bshopping\b",
        r"\bnew image styles\b",
    ]

    MANDATORY_PATTERNS = [
        r"\bmandatory\b",
        r"\bcompulsory\b",
        r"\bmust register\b",
        r"\bregistration required\b",
        r"\bmandatory registration\b",
        r"\ball participants must\b",
        r"\ball students must\b",
    ]

    OPPORTUNITY_PATTERNS = [
        r"\bcompetition\b",
        r"\bcontest\b",
        r"\bhackathon\b",
        r"\bscholarship\b",
        r"\bfellowship\b",
        r"\binternship\b",
        r"\bchallenge\b",
        r"\bapply for\b",
        r"\bprizes?\b",
        r"\boptional\b.*\b(?:workshop|program|event|competition|training)\b",
        r"\bvoluntar(?:y|ily)\b.*\b(?:register|participate|attend|join)\b",
        r"\bworkshop registration\b",
    ]

    TASK_PATTERNS = [
        r"\bassignment\b",
        r"\bsubmit\b",
        r"\bsubmission\b",
        r"\bregistration required\b",
        r"\bregister by\b",
        r"\bcomplete (?:the )?(?:task|work|project|form|quiz)\b",
        r"\baction required\b",
        r"\bmust (?:complete|submit|register|attend)\b",
    ]

    CALENDAR_PATTERNS = [
        r"\b(?:exam|examination|midterm|mid[- ]term|quiz) (?:is )?scheduled\b",
        r"\b(?:class|lecture|workshop|webinar|meeting|event)\s+(?:is scheduled|scheduled for|on\s+\w|starts? at|will take place|takes place|held on)\b",
        r"\bschedule (?:change|updated|update)\b",
        r"\b(?:will take place|takes place|starts on|held on)\b",
    ]

    MATERIAL_PATTERNS = [
        r"\b(?:notes|slides|study material|reading material|lecture recording|recording|pdf|resources)\b",
        r"\bdownload (?:the )?(?:notes|slides|material|recording|pdf)\b",
    ]

    ACADEMIC_PATTERNS = [
        r"\b(?:university|college|classroom|course|professor|faculty|student|academic|campus|syllabus)\b",
        r"\b(?:nptel|christ|bca|semester|unit|lecture|exam|assignment)\b",
    ]

    DATE_PATTERN = re.compile(
        r"\b(?:"
        r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
        r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
        r"dec(?:ember)?)\s+\d{1,2}(?:,?\s+\d{4})?|"
        r"\d{1,2}\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|"
        r"may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|"
        r"nov(?:ember)?|dec(?:ember)?)(?:\s+\d{4})?"
        r")\b",
        re.IGNORECASE,
    )

    @staticmethod
    def _matches(text: str, patterns: list[str]) -> list[str]:
        return [
            pattern
            for pattern in patterns
            if re.search(pattern, text, re.IGNORECASE)
        ]

    def classify(
        self,
        subject: str,
        body: str = "",
        category: str | None = None,
    ) -> dict[str, Any]:

        subject = str(subject or "").strip()
        body = str(body or "")
        text = f"{subject}\n{body}".strip()
        normalized = text.casefold()

        # Completed results are not future exams/tasks.
        if self._matches(normalized, self.RESULT_PATTERNS):
            return self._decision(
                "NO_ACTION",
                "high",
                "completed_results",
                "Completed exam/result notification.",
                subject,
            )

        # Promotional content, unless it also clearly signals an opportunity/action.
        promo_hits = self._matches(normalized, self.PROMO_PATTERNS)
        action_hits = self._matches(
            normalized,
            self.OPPORTUNITY_PATTERNS + self.TASK_PATTERNS,
        )

        if promo_hits and not action_hits:
            return self._decision(
                "NO_ACTION",
                "high",
                "promotion",
                "Likely promotional content without a clear academic action.",
                subject,
            )

        # Mandatory obligations take precedence over opportunity keywords.
        if self._matches(normalized, self.MANDATORY_PATTERNS):
            dates = self.DATE_PATTERN.findall(text)

            confidence = (
                "high" if body and dates
                else "medium" if body
                else "low"
            )

            return self._decision(
                "CREATE_TASK",
                confidence,
                "mandatory_obligation",
                "Mandatory or required academic action detected.",
                subject,
                dates[0] if dates else None,
            )

        # Voluntary opportunities.
        if self._matches(normalized, self.OPPORTUNITY_PATTERNS):
            dates = self.DATE_PATTERN.findall(text)

            confidence = (
                "high"
                if body and any(
                    word in normalized
                    for word in ("competition", "hackathon", "scholarship")
                )
                else "medium"
            )

            return self._decision(
                "OPPORTUNITY",
                confidence,
                "opportunity_keywords",
                "Potential voluntary opportunity. Verify eligibility and details.",
                subject,
                dates[0] if dates else None,
            )

        # Explicit obligations.
        if self._matches(normalized, self.TASK_PATTERNS):
            dates = self.DATE_PATTERN.findall(text)

            confidence = (
                "high" if body and dates
                else "medium" if body
                else "low"
            )

            return self._decision(
                "CREATE_TASK",
                confidence,
                "task_keywords",
                "A concrete task/action appears to be requested. Verify details.",
                subject,
                dates[0] if dates else None,
            )

        # Events, exams, schedule changes.
        if self._matches(normalized, self.CALENDAR_PATTERNS):
            dates = self.DATE_PATTERN.findall(text)

            confidence = (
                "high" if body and dates
                else "medium" if body
                else "low"
            )

            return self._decision(
                "ADD_TO_CALENDAR",
                confidence,
                "calendar_keywords",
                "Potential event or schedule item. Verify date and relevance.",
                subject,
                dates[0] if dates else None,
            )

        # Study material.
        if (
            self._matches(normalized, self.MATERIAL_PATTERNS)
            and self._matches(normalized, self.ACADEMIC_PATTERNS)
        ):
            return self._decision(
                "SAVE_MATERIAL",
                "medium" if body else "low",
                "academic_material_keywords",
                "Potential academic resource. Verify that actual material is included.",
                subject,
            )

        # Academic message but unclear what action it requires.
        if (
            self._matches(normalized, self.ACADEMIC_PATTERNS)
            or category in {
                "academic_opportunity",
                "course_update",
                "announcement",
                "assessment",
                "assignment",
                "course_material",
            }
        ):
            return self._decision(
                "NEEDS_REVIEW",
                "medium" if body else "low",
                "academic_ambiguous",
                "Academic-related message without a sufficiently clear action.",
                subject,
            )

        return self._decision(
            "NO_ACTION",
            "medium" if body else "low",
            "no_action_signal",
            "No clear actionability signal detected.",
            subject,
        )

    @staticmethod
    def _decision(
        action: str,
        confidence: str,
        rule: str,
        reason: str,
        subject: str,
        date_hint: str | None = None,
    ) -> dict[str, Any]:

        return {
            "action": action,
            "confidence": confidence,
            "matched_rule": rule,
            "reason": reason,
            "proposed_title": (
                subject[:180]
                if action in {
                    "CREATE_TASK",
                    "ADD_TO_CALENDAR",
                    "OPPORTUNITY",
                    "SAVE_MATERIAL",
                    "NEEDS_REVIEW",
                }
                else None
            ),
            "date_hint": date_hint,
        }


