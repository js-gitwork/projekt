
"""Semantisk kandidatvurdering med eksisterende C5-viden.

Mistral vurderer observerede kandidatfelter og får
relevante tidligere observationer fra KnowledgeCatalog.

Sikkerhed:
- Modellen må kun vælge observerede kandidatfelter.
- Historiske kodeobservationer er ikke autoritative.
- Manglende eller ufuldstændig katalogviden markeres.
- Kun et begrænset antal observationer sendes til AI.
- Ingen C5- eller KnowledgeCatalog-skrivning.
"""

from __future__ import annotations

import json
from typing import Any

from projektstyring.backend.ai_gateway import ai


MAX_FIELD_OBSERVATIONS = 12
MAX_TOTAL_FIELD_OBSERVATIONS = 40


SYSTEM_PROMPT = """
Du er dataanalytiker i Rørbots undersøgelsesmotor.

Du modtager:
1. Et informationsbehov fra en dataplan.
2. Kandidatfelter fra C5.
3. Observerede værdifordelinger.
4. Tidligere viden fra KnowledgeCatalog.
5. Eventuelle historiske kodeobservationer.

Din opgave er at finde den mest relevante kandidat til
det efterspurgte GRUPPERINGSBEGREB.

Regler:
- Vælg kun felter i kandidatlisten.
- Skeln mellem installationstyper, aktiviteter og egenskaber.
- Skeln mellem rækker, installationer og udført arbejde.
- Et feltnavn beviser ikke feltets betydning.
- En værdifordeling beviser ikke kodebetydninger.
- Historiske kodeobservationer er ikke en officiel kodeordbog.
- En høj procentdel gør ikke en observation autoritativ.
- Medtag modstridende observationer i vurderingen.
- Respektér feltvidens verificeringsstatus.
- Ufuldstændige katalogopslag må ikke behandles som
  bevis for, at yderligere viden ikke findes.
- Dokumenterede oplysninger har forrang frem for
  modstridende uverificerede hypoteser.
- Ingen tidligere observation beviser alene, at et
  felt svarer til spørgsmålets ønskede registreringsenhed.
- Opfind ikke kodebetydninger eller relationer.
- Skriv ikke SQL.
- Hvis evidensen er utilstrækkelig, angiv det tydeligt.

Du må bruge historiske observationer til at foreslå
yderligere undersøgelser, men ikke til automatisk
at erklære en kodebetydning for verificeret.

Returnér udelukkende JSON:

{
  "status": "candidate_selected",
  "selected": {
    "table": "eksisterende tabel",
    "column": "eksisterende kolonne"
  },
  "alternatives": [],
  "reasoning": "Begrundelse",
  "uncertainty": "Hvad er ikke bevist?",
  "missing_evidence": [
    "Hvilken yderligere kontrol er nødvendig?"
  ]
}

Status er candidate_selected eller needs_more_evidence.
Ved needs_more_evidence skal selected være null.
Alternativer må være en tom liste.
""".strip()


def _compact_field_knowledge(
    field_knowledge: Any,
    *,
    remaining: int,
) -> tuple[dict[str, Any], int]:
    """Begræns feltviden uden at skjule ufuldstændighed."""

    if not isinstance(field_knowledge, dict):
        return {
            "observations": [],
            "available_count": 0,
            "included_count": 0,
            "complete": False,
            "note": "Feltviden blev ikke leveret.",
        }, 0

    observations = field_knowledge.get("observations", [])

    if not isinstance(observations, list):
        raise ValueError("Ugyldigt format for feltobservationer.")

    available = len(observations)
    allowance = max(
        0,
        min(MAX_FIELD_OBSERVATIONS, remaining),
    )

    selected = observations[:allowance]

    compact = []

    for item in selected:
        if not isinstance(item, dict):
            raise ValueError("Ugyldig feltobservation.")

        compact.append({
            "code": item.get("code"),
            "suggested_label": item.get("suggested_label"),
            "supporting_records": item.get(
                "supporting_records"
            ),
            "historical_records": item.get(
                "historical_records"
            ),
            "other_observed_labels": item.get(
                "other_observed_labels", []
            ),
            "verification_status": item.get(
                "verification_status"
            ),
            "evidence_method": item.get("evidence_method"),
            "scope": item.get("scope"),
            "authoritative_mapping": False,
        })

    search_complete = (
        field_knowledge.get("search_complete") is True
        and field_knowledge.get("lookup_failed") is not True
    )

    return {
        "observations": compact,
        "documentation": field_knowledge.get(
            "documentation", []
        ),
        "verified_knowledge": field_knowledge.get(
            "verified_knowledge", []
        ),
        "documented_metadata_available": field_knowledge.get(
            "documented_metadata_available", False
        ),
        "business_meaning_verified": field_knowledge.get(
            "business_meaning_verified", False
        ),
        "available_count": available,
        "included_count": len(compact),
        "complete": (
            search_complete
            and len(compact) == available
        ),
        "note": (
            "Historiske observationer; ikke verificerede "
            "kodeoversættelser. Flere observationer kan "
            "være udeladt af hensyn til størrelsen."
        ),
    }, len(compact)


def evaluate_candidates(
    evidence: dict[str, Any],
) -> dict[str, Any]:
    """Foretag ét AI-kald med relevant evidens."""

    if not isinstance(evidence, dict):
        raise TypeError("Evidens skal være et objekt.")

    candidates = evidence.get("candidates")

    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Ingen kandidatfelter at vurdere.")

    allowed = set()
    compact_candidates = []
    included_observations = 0

    for item in candidates:
        if not isinstance(item, dict):
            raise ValueError("Ugyldig kandidat.")

        table = item["table"]
        column = item["column"]

        if (
            not isinstance(table, str)
            or not table
            or not isinstance(column, str)
            or not column
        ):
            raise ValueError("Ugyldig kandidatidentifikation.")

        key = (table, column)

        if key in allowed:
            raise ValueError("Dubleret kandidat.")

        allowed.add(key)

        remaining = (
            MAX_TOTAL_FIELD_OBSERVATIONS
            - included_observations
        )

        field_knowledge, used = _compact_field_knowledge(
            item.get("field_knowledge"),
            remaining=remaining,
        )

        included_observations += used

        compact_candidates.append({
            "table": table,
            "column": column,
            "distribution": item["distribution"],
            "project_rows": item["project_rows"],
            "field_knowledge": field_knowledge,
        })

    compact_knowledge = []

    for item in evidence.get("knowledge", []):
        compact_knowledge.append({
            "concept": item.get("concept"),
            "matches": [
                {
                    "description": match.get("description"),
                    "verification_status": match.get(
                        "verification_status"
                    ),
                }
                for match in item.get("matches", [])[:3]
            ],
        })

    request = {
        "goal": evidence.get("goal"),
        "required_concepts": evidence.get(
            "required_concepts", []
        ),
        "candidates": compact_candidates,
        "knowledge": compact_knowledge,
        "limitations": evidence.get("limitations", []),
        "field_observations_included": included_observations,
        "field_knowledge_note": (
            "Discovered-observationer er ikke autoritative. "
            "Feltviden kan være delvist udeladt. "
            "Katalogopslag uden resultater beviser ikke, "
            "at ingen dokumentation eksisterer."
        ),
    }

    response = ai.chat(
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": json.dumps(
                    request,
                    ensure_ascii=False,
                    default=str,
                ),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
        max_tokens=1500,
    )

    choice = response.choices[0]

    if choice.finish_reason != "stop":
        raise ValueError(
            "Kandidatvurderingen blev ikke afsluttet: "
            f"{choice.finish_reason}"
        )

    content = choice.message.content

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Mistral returnerede et tomt svar.")

    try:
        decision = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError("Ugyldigt JSON fra Mistral.") from error

    if not isinstance(decision, dict):
        raise ValueError("Kandidatvurderingen skal være et objekt.")

    status = decision.get("status")

    if status not in (
        "candidate_selected",
        "needs_more_evidence",
    ):
        raise ValueError("Ugyldig kandidatstatus.")

    def validate_reference(
        reference: Any,
    ) -> dict[str, str]:
        if not isinstance(reference, dict):
            raise ValueError(
                "Kandidatreference skal være et objekt."
            )

        table = reference.get("table")
        column = reference.get("column")

        if (
            not isinstance(table, str)
            or not isinstance(column, str)
            or (table, column) not in allowed
        ):
            raise ValueError(
                f"Modellen valgte et ukendt felt: "
                f"{table}.{column}"
            )

        return {
            "table": table,
            "column": column,
        }

    selected = decision.get("selected")

    if selected is not None:
        selected = validate_reference(selected)

    if status == "candidate_selected" and selected is None:
        raise ValueError(
            "Kandidatstatus kræver et valgt felt."
        )

    if status == "needs_more_evidence" and selected is not None:
        raise ValueError(
            "needs_more_evidence kræver selected=null."
        )

    alternatives = decision.get("alternatives", [])

    if not isinstance(alternatives, list):
        raise ValueError("Alternativer skal være en liste.")

    if len(alternatives) > 10:
        raise ValueError("For mange alternativer.")

    validated_alternatives = [
        validate_reference(reference)
        for reference in alternatives
    ]

    for key in ("reasoning", "uncertainty"):
        value = decision.get(key)

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Vurderingen mangler {key}."
            )

    missing = decision.get("missing_evidence")

    if not isinstance(missing, list) or any(
        not isinstance(value, str) or not value.strip()
        for value in missing
    ):
        raise ValueError(
            "Ugyldig liste over manglende evidens."
        )

    return {
        "project_id": evidence.get("project_id"),
        "status": status,
        "selected": selected,
        "alternatives": validated_alternatives,
        "reasoning": decision["reasoning"],
        "uncertainty": decision["uncertainty"],
        "missing_evidence": missing,
        "field_observations_considered": (
            included_observations
        ),
        "business_meaning_verified": False,
        "ready_to_execute": False,
    }
