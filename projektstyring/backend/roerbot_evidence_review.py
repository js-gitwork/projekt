
"""Kritisk efterprøvning af Rørbots datakildevalg.

Vurderer et tidligere kandidatvalg efter undersøgelse
af tabelomfang og observerede relationer.

Ændrer ikke C5 eller KnowledgeCatalog.
Godkender ikke datakilder til beregning.
"""

from __future__ import annotations

import json
from typing import Any

from projektstyring.backend.ai_gateway import ai


SYSTEM_PROMPT = """
Du er kritisk kvalitetskontrollør for Rørbots dataundersøgelser.

Du får:
- Brugerens informationsbehov
- Et foreløbigt kandidatvalg
- Alternative datakilder og kandidatfelter
- Observerede relationer mellem tabeller

Undersøg om den valgte kandidat faktisk kan opfylde
informationsbehovet.

Regler:
- Skeln mellem arbejdsopgaver og installationstyper.
- Skeln mellem aktiviteter, registreringer og installationer.
- Flere rækker betyder ikke automatisk bedre datadækning.
- En teknisk relation dokumenterer ikke dens betydning.
- Et felt med et lovende navn er ikke nødvendigvis korrekt.
- Du må ikke opfinde betydninger for kodeværdier.
- Du må ikke udlede delmængder alene fra rækkeantal.
- Vælg kun kandidater fra den oplyste liste.
- Du må gerne konkludere, at evidensen er utilstrækkelig.
- Foreslå den mest målrettede næste kontrol.
- Du skal ikke besvare brugerens oprindelige spørgsmål.

Returnér kun JSON med:

status:
  candidate_retained, candidate_revised eller needs_more_evidence

preferred_candidate:
  {"table": "...", "column": "..."} eller null

reasoning: tekst
uncertainty: tekst
next_checks: liste af konkrete undersøgelser

Hvis status er needs_more_evidence, skal preferred_candidate
være null.

Hvis en kandidat foreslås, er det stadig kun en hypotese.
""".strip()


def review_investigation(
    investigation: dict[str, Any],
) -> dict[str, Any]:
    """Efterprøv kandidatvalget med ét ekstra AI-kald."""

    if not isinstance(investigation, dict):
        raise TypeError("Undersøgelsen skal være et objekt.")

    decision = investigation.get("decision")
    scope = investigation.get("scope")

    if not isinstance(decision, dict):
        raise ValueError("Kandidatvurderingen mangler.")

    if not isinstance(scope, dict):
        raise ValueError("Datakildekontrollen mangler.")

    original = decision.get("selected")

    if not isinstance(original, dict):
        raise ValueError("Der findes intet foreløbigt kandidatvalg.")

    def reference_key(value: Any) -> tuple[str, str]:
        if not isinstance(value, dict):
            raise ValueError("Ugyldig kandidatreference.")

        table = value.get("table")
        column = value.get("column")

        if not isinstance(table, str) or not table:
            raise ValueError("Ugyldigt tabelnavn.")

        if not isinstance(column, str) or not column:
            raise ValueError("Ugyldigt kolonnenavn.")

        return table, column

    original_key = reference_key(original)
    allowed = {original_key}

    candidates = investigation.get("candidate_evidence", [])

    if not isinstance(candidates, list):
        raise ValueError("Ugyldigt kandidatevidensgrundlag.")

    for candidate in candidates:
        allowed.add(reference_key(candidate))

    sources = []

    for item in scope.get("comparisons", []):
        table = item["table"]
        columns = item["candidate_columns"]

        for column in columns:
            allowed.add(reference_key({
                "table": table,
                "column": column,
            }))

        sources.append({
            "table": table,
            "project_rows": item["project_rows"],
            "candidate_columns": columns,
        })

    relations = []

    for item in investigation.get("relations", []):
        relations.append({
            "source": "{}.{}".format(
                item["source_table"],
                item["source_column"],
            ),
            "target": "{}.{}".format(
                item["target_table"],
                item["target_column"],
            ),
            "matched": item["matched_references"],
            "nonnull": item["nonnull_references"],
            "missing": item["missing_references"],
            "duplicate_target_keys": item[
                "duplicate_target_key_values"
            ],
        })

    request = {
        "goal": investigation.get("goal"),
        "required_data": investigation.get("required_data"),
        "ambiguities": investigation.get("ambiguities"),
        "candidate_evidence": candidates,
        "knowledge": investigation.get("knowledge", []),
        "original_candidate": original,
        "original_reasoning": decision.get("reasoning"),
        "original_uncertainty": decision.get("uncertainty"),
        "selected_source": scope.get("selected"),
        "other_sources": sources,
        "observed_relations": relations,
        "allowed_candidates": [
            {"table": table, "column": column}
            for table, column in sorted(allowed)
        ],
        "limitations": investigation.get("limitations"),
    }

    response = ai.chat(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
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
        raise ValueError("Efterprøvningen blev ikke afsluttet.")

    content = choice.message.content

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Tomt svar fra Mistral.")

    try:
        answer = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError("Ugyldigt JSON fra Mistral.") from error

    if not isinstance(answer, dict):
        raise ValueError("Efterprøvningen skal være et objekt.")

    status = answer.get("status")
    preferred = answer.get("preferred_candidate")

    valid_statuses = {
        "candidate_retained",
        "candidate_revised",
        "needs_more_evidence",
    }

    if status not in valid_statuses:
        raise ValueError("Ugyldig efterprøvningsstatus.")

    if status == "needs_more_evidence":
        if preferred is not None:
            raise ValueError(
                "Uklar evidens må ikke give et kandidatvalg."
            )
    else:
        key = reference_key(preferred)

        if key not in allowed:
            raise ValueError(
                "Mistral har valgt et felt uden for evidensen."
            )

        # Python afgør deterministisk, om kandidaten
        # er fastholdt eller ændret.
        # Modellens statusbetegnelse er ikke autoritativ.
        status = (
            "candidate_retained"
            if key == original_key
            else "candidate_revised"
        )

    for field in ("reasoning", "uncertainty"):
        value = answer.get(field)

        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Efterprøvningen mangler {field}.")

    checks = answer.get("next_checks")

    if (
        not isinstance(checks, list)
        or not checks
        or len(checks) > 10
        or any(
            not isinstance(value, str) or not value.strip()
            for value in checks
        )
    ):
        raise ValueError("Ugyldige opfølgende kontroller.")

    return {
        "project_id": investigation.get("project_id"),
        "status": status,
        "original_candidate": original,
        "preferred_candidate": preferred,
        "reasoning": answer["reasoning"],
        "uncertainty": answer["uncertainty"],
        "next_checks": checks,
        "business_meaning_verified": False,
        "ready_to_execute": False,
    }
