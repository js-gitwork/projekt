
"""Undersøgelsestilstand for Rørbots autonome C5-agent.

Holder styr på kandidater, undersøgelser og beslutninger.

Ingen C5-adgang, AI-kald eller databaseændringer.
Ingen faste C5-tabeller eller forretningsregler.
"""

from __future__ import annotations

from typing import Any


class InvestigationState:
    """Tilstand for én afgrænset undersøgelse."""

    def __init__(self, question: str, project_id: str):
        self.question = question
        self.project_id = project_id
        self.profiles: dict[str, dict[str, Any]] = {}
        self.inspected: set[tuple[str, str]] = set()
        self.decisions: list[dict[str, Any]] = []

    def record_profile(self, result: dict[str, Any]) -> None:
        """Registrér faktisk observerede kandidatfelter."""

        if result.get("project_id") != self.project_id:
            raise ValueError("Profilen vedrører et andet projekt.")

        table = result.get("table")

        if not isinstance(table, str) or not table:
            raise ValueError("Profilen mangler tabelnavn.")

        candidates = result.get("candidates")

        if not isinstance(candidates, list):
            raise ValueError("Profilen mangler kandidater.")

        self.profiles[table] = {
            item["column"]: {
                "distinct_values": item["distinct_values"],
                "distribution": item["distribution"],
            }
            for item in candidates
        }

    def record_inspection(self, table: str, column: str) -> None:
        """Registrér, at et felt er undersøgt."""

        self.inspected.add((table, column))

    def candidates(self) -> list[dict[str, Any]]:
        """Vis de kandidater, der faktisk blev fundet."""

        result = []

        for table, columns in self.profiles.items():
            for column, details in columns.items():
                result.append({
                    "table": table,
                    "column": column,
                    "distinct_values": details["distinct_values"],
                    "distribution": details["distribution"],
                    "inspected": (table, column) in self.inspected,
                })

        return result

    def choose_candidate(
        self,
        *,
        table: str,
        column: str,
        reasoning: str,
        uncertainty: str,
    ) -> dict[str, Any]:
        """Registrér et begrundet valg, ikke en verificering."""

        if table not in self.profiles:
            raise ValueError("Tabellen er ikke profileret.")

        if column not in self.profiles[table]:
            raise ValueError(
                "Feltet findes ikke blandt de observerede kandidater."
            )

        if not isinstance(reasoning, str) or not reasoning.strip():
            raise ValueError("Valget kræver en begrundelse.")

        if not isinstance(uncertainty, str) or not uncertainty.strip():
            raise ValueError("Usikkerheden skal beskrives.")

        decision = {
            "table": table,
            "column": column,
            "reasoning": reasoning.strip(),
            "uncertainty": uncertainty.strip(),
            "status": "candidate_selected",
            "business_meaning_verified": False,
            "distribution": self.profiles[table][column][
                "distribution"
            ],
        }

        self.decisions.append(decision)

        return decision

    def summary(self) -> dict[str, Any]:
        """Oversigt til agentens næste beslutning."""

        return {
            "question": self.question,
            "project_id": self.project_id,
            "profiled_tables": list(self.profiles),
            "candidate_count": sum(
                len(columns)
                for columns in self.profiles.values()
            ),
            "inspected_fields": len(self.inspected),
            "decisions": self.decisions,
            "unresolved": not bool(self.decisions),
        }
