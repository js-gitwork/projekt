
"""Validering af Rørbots planbaserede dataundersøgelser.

En dataplan beskriver informationsbehov, ikke C5-SQL.

Understøtter både:
- Opslag og lister uden beregninger
- Gruppering og optælling
- Beregninger og sammenligninger

Ingen databaseadgang, AI-kald eller ændringer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


PLAN_FIELDS = {
    "goal",
    "filters",
    "required_data",
    "group_by",
    "calculations",
    "verification",
    "ambiguities",
}

LIST_FIELDS = (
    "required_data",
    "group_by",
    "calculations",
    "verification",
    "ambiguities",
)


@dataclass(frozen=True)
class QueryPlan:
    project_id: str
    goal: str
    logical_filters: dict[str, str]
    required_data: tuple[str, ...]
    group_by: tuple[str, ...]
    calculations: tuple[str, ...]
    verification: tuple[str, ...]
    ambiguities: tuple[str, ...]

    @classmethod
    def from_model(
        cls,
        data: dict[str, Any],
        *,
        project_id: str,
    ) -> "QueryPlan":
        """Validér en AI-genereret dataplan."""

        if not isinstance(data, dict):
            raise ValueError("Dataplanen skal være et objekt.")

        if not PLAN_FIELDS.issubset(data):
            missing = PLAN_FIELDS - set(data)
            raise ValueError(
                f"Manglende planfelter: {sorted(missing)}"
            )

        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("Projektidentifikator mangler.")

        goal = data["goal"]

        if not isinstance(goal, str) or not goal.strip():
            raise ValueError("Dataplanen mangler et formål.")

        filters = data["filters"]

        if not isinstance(filters, dict):
            raise ValueError("Filtre skal være et objekt.")

        for key, value in filters.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise ValueError(
                    "Logiske filtre skal indeholde tekst."
                )

        declared_project = filters.get(
            "projekt_id",
            filters.get("project_id"),
        )

        if (
            declared_project is not None
            and declared_project.casefold()
            != project_id.casefold()
        ):
            raise ValueError(
                "Dataplanens projekt stemmer ikke "
                "med undersøgelsen."
            )

        validated = {}

        for field in LIST_FIELDS:
            values = data[field]

            if not isinstance(values, list):
                raise ValueError(
                    f"{field} skal være en liste."
                )

            if len(values) > 30:
                raise ValueError(
                    f"{field} indeholder for mange elementer."
                )

            if any(
                not isinstance(value, str) or not value.strip()
                for value in values
            ):
                raise ValueError(
                    f"{field} indeholder ugyldig tekst."
                )

            validated[field] = tuple(
                value.strip()
                for value in values
            )

        # Ethvert spørgsmål kræver et informationsbehov.
        if not validated["required_data"]:
            raise ValueError(
                "Dataplanen mangler databehov."
            )

        # Beregninger er valgfrie.
        #
        # En liste over eksisterende værdier kræver
        # ikke nødvendigvis en beregning.
        #
        # calculations=[] er derfor gyldigt.
        # Feltet skal stadig være til stede og være en liste.

        return cls(
            project_id=project_id,
            goal=goal.strip(),
            logical_filters=dict(filters),
            **validated,
        )

    def discovery_requirements(self) -> dict[str, Any]:
        """Returnér opgaven til datakildeopdageren."""

        return {
            "project_id": self.project_id,
            "goal": self.goal,
            "needed_concepts": list(self.required_data),
            "logical_filters": self.logical_filters,
            "grouping_concepts": list(self.group_by),
            "calculation_descriptions": list(
                self.calculations
            ),
            "verification_requirements": list(
                self.verification
            ),
            "unresolved_questions": list(
                self.ambiguities
            ),
            "database_bindings": {},
            "status": "needs_data_source_discovery",
            "note": (
                "Logiske begreber og eventuelle "
                "beregningsbeskrivelser må ikke udføres "
                "som SQL. Tabeller og kolonner skal "
                "først findes og verificeres."
            ),
        }
