"""Sammenkæd Rørbots undersøgelse, evidens og dataudtræk.

Kandidatvalg efterprøves før dataudtræk.

Ingen AI-beslutning godkender automatisk et felts
forretningsmæssige betydning.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.roerbot_plan_engine import (
    investigate,
)
from projektstyring.backend.roerbot_query_executor import (
    execute_field_distribution,
)
from projektstyring.backend.roerbot_evidence_review import (
    review_investigation,
)


def run_field_distribution(
    question: str,
    *,
    project_id: str,
    max_tables: int = 5,
    save_memory: bool = True,
) -> dict[str, Any]:
    """Undersøg, efterprøv og hent en foreløbig feltfordeling."""

    investigation = investigate(
        question,
        project_id=project_id,
        max_tables=max_tables,
        save_memory=save_memory,
    )

    def unresolved(
        reason: str,
        review: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Returnér et uafklaret informationsbehov."""

        return {
            "status": "needs_more_evidence",
            "project_id": project_id,
            "investigation": investigation,
            "evidence_review": review,
            "data": None,
            "reason": reason,
            "memory": investigation.get("memory"),
            "business_meaning_verified": False,
            "ready_for_authoritative_answer": False,
        }

    if investigation.get("project_id") != project_id:
        raise ValueError(
            "Undersøgelsen vedrører et andet projekt."
        )

    decision = investigation.get("decision")

    if not isinstance(decision, dict):
        return unresolved(
            "Ingen kandidatvurdering blev udført."
        )

    if decision.get("status") != "candidate_selected":
        return unresolved(
            "Intet kandidatfelt blev valgt."
        )

    original = decision.get("selected")

    if not isinstance(original, dict):
        raise ValueError("Ugyldigt oprindeligt kandidatvalg.")

    candidates = investigation.get("candidate_evidence")

    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Kandidatevidens mangler.")

    observed_fields = {
        (item["table"], item["column"])
        for item in candidates
    }

    original_key = (
        original.get("table"),
        original.get("column"),
    )

    if original_key not in observed_fields:
        raise ValueError(
            "Oprindeligt kandidatvalg findes ikke i evidensen."
        )

    # Efterprøv det oprindelige kandidatvalg med
    # omfangskontrol, relationer og observerede feltdata.
    review = review_investigation(investigation)

    if not isinstance(review, dict):
        raise ValueError("Ugyldig evidensgennemgang.")

    if review.get("project_id") != project_id:
        raise ValueError(
            "Evidensgennemgangen vedrører et andet projekt."
        )

    if review.get("original_candidate") != original:
        raise ValueError(
            "Evidensgennemgangen har forkert udgangspunkt."
        )

    review_status = review.get("status")

    if review_status == "needs_more_evidence":
        return unresolved(
            "Evidensgennemgangen fandt utilstrækkeligt "
            "grundlag for at vælge en datakilde.",
            review,
        )

    if review_status not in (
        "candidate_retained",
        "candidate_revised",
    ):
        raise ValueError(
            "Ukendt status fra evidensgennemgangen."
        )

    selected = review.get("preferred_candidate")

    if not isinstance(selected, dict):
        raise ValueError(
            "Evidensgennemgangen mangler kandidatvalg."
        )

    table = selected.get("table")
    column = selected.get("column")

    if not all(
        isinstance(value, str) and value.strip()
        for value in (table, column)
    ):
        raise ValueError(
            "Ugyldig tabel eller kolonne."
        )

    selected_key = (table, column)

    if selected_key not in observed_fields:
        raise ValueError(
            "Det valgte felt findes ikke i evidensen."
        )

    if (
        review_status == "candidate_retained"
        and selected_key != original_key
    ):
        raise ValueError(
            "Et fastholdt kandidatvalg må ikke ændres."
        )

    if (
        review_status == "candidate_revised"
        and selected_key == original_key
    ):
        raise ValueError(
            "Et revideret kandidatvalg skal være ændret."
        )

    if table not in investigation.get(
        "tables_profiled", []
    ):
        raise ValueError(
            "Den valgte tabel er ikke profileret."
        )

    # Udfør alene et foreløbigt dataudtræk.
    # Evidensgennemgang er ikke forretningsverifikation.
    data = execute_field_distribution(
        project_id=project_id,
        table=table,
        column=column,
    )

    return {
        "status": "provisional_data_retrieved",
        "project_id": project_id,
        "original_candidate": original,
        "selected_field": {
            "table": table,
            "column": column,
        },
        "candidate_reasoning": review.get("reasoning"),
        "candidate_uncertainty": review.get("uncertainty"),
        "evidence_review": review,
        "data": data,
        "investigation_status": investigation.get("status"),
        "memory": investigation.get("memory"),
        "business_meaning_verified": False,
        "ready_for_authoritative_answer": False,
        "limitations": [
            "Feltvalget er efterprøvet, men foreløbigt.",
            "AI-gennemgang er ikke teknisk verificering.",
            "Kun fordelingen af ét felt er beregnet.",
            "Rækkeantal er ikke nødvendigvis installationsantal.",
            "Historiske kodebetegnelser er ikke autoritative.",
            "Dette er ikke en generel beregningsmotor.",
        ],
    }
