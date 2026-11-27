"""Module III: Knowledge Representation & Forward-Chaining Rule Engine."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


class RuleEngine:
    """Evaluates structured college policies via Forward Chaining."""

    def __init__(self, rules_path: Path) -> None:
        with open(rules_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.exam_rules: list[dict[str, Any]] = sorted(
            data["exam_eligibility_rules"], key=lambda r: r["priority"]
        )
        self.scholarship_rules: list[dict[str, Any]] = data.get("scholarship_rules", [])

    def evaluate_exam_eligibility(
        self,
        attendance: float,
        medical_certificate: bool = False,
        fee_cleared: bool = True,
    ) -> dict[str, Any]:
        """Apply Forward Chaining over working memory facts to determine exam status."""
        facts = {
            "attendance": float(attendance),
            "medical_certificate": bool(medical_certificate),
            "fee_cleared": bool(fee_cleared),
        }
        trace: list[str] = [
            f"Working Memory Facts -> attendance={facts['attendance']}%, "
            f"medical_certificate={facts['medical_certificate']}, fee_cleared={facts['fee_cleared']}"
        ]

        for rule in self.exam_rules:
            cond = rule["conditions"]
            matched = self._matches_conditions(facts, cond)
            trace.append(f"Rule {rule['id']} ({cond}) -> {'FIRED' if matched else 'skipped'}")
            if matched:
                return {
                    "rule_id": rule["id"],
                    "status": rule["status"],
                    "title": rule["title"],
                    "explanation": rule["explanation"],
                    "next_step": rule["next_step"],
                    "facts": facts,
                    "trace": trace,
                }

        return {
            "rule_id": "DEFAULT",
            "status": "REVIEW",
            "title": "Manual Review Needed",
            "explanation": "Please contact the CSE HOD Office for a manual review.",
            "next_step": "Visit CSE Department Office.",
            "facts": facts,
            "trace": trace,
        }

    @staticmethod
    def _matches_conditions(facts: dict[str, Any], cond: dict[str, Any]) -> bool:
        if "fee_cleared" in cond and facts["fee_cleared"] != cond["fee_cleared"]:
            return False
        if "medical_certificate" in cond and facts["medical_certificate"] != cond["medical_certificate"]:
            return False
        if "min_attendance" in cond and facts["attendance"] < cond["min_attendance"]:
            return False
        if "max_attendance" in cond and facts["attendance"] > cond["max_attendance"]:
            return False
        return True

    @staticmethod
    def parse_eligibility_from_text(query: str) -> dict[str, Any] | None:
        """Extract attendance %, medical leave, and fee status if present in chat text."""
        q = query.lower()
        # Look for an attendance percentage or number near 'attendance'
        pct_match = re.search(r"(\d{1,3}(?:\.\d+)?)\s*%", q)
        att_match = re.search(r"attendance\s*(?:is|of|=|:)?\s*(\d{1,3}(?:\.\d+)?)", q)
        raw_val = pct_match.group(1) if pct_match else (att_match.group(1) if att_match else None)

        if raw_val is None:
            return None

        attendance = max(0.0, min(100.0, float(raw_val)))
        medical = any(k in q for k in ("medical", "doctor", "sick", "hospital", "condonation"))
        if any(k in q for k in ("no medical", "without medical", "medical no", "medical false")):
            medical = False

        fee_cleared = not any(
            k in q for k in ("fee due", "fees due", "unpaid", "not paid", "pending fee", "fee pending")
        )
        return {
            "attendance": attendance,
            "medical_certificate": medical,
            "fee_cleared": fee_cleared,
        }
