"""Rørbots fælles mekanisme til evidensforespørgsler.

Ansvar:
- Strukturerede forespørgsler mod eksisterende KnowledgeCatalog.
- Udvælgelse af direkte og relateret evidens.
- Kontrol af projektmæssigt anvendelsesområde.
- Deterministiske fingeraftryk.
- Sporbar begrundelse for udvalgte vidensposter.

Ingen AI-kald, C5-opslag eller databaseændringer.

Relevans er ikke det samme som faglig verificering.
"""

from __future__ import annotations

import hashlib
import json
import re

from copy import deepcopy
from typing import Any

from projektstyring.backend.roerbot_knowledge_search import (
    _search_terms,
    _calculate_score,
)


EVIDENCE_QUERY_VERSION = 2

IDENTIFIER = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*$"
)

# Disse evidenstyper medtages konservativt,
# selv hvis tekstsøgningen ikke finder et match.
GENERAL_CONTEXT_CLASSES = frozenset({
    "user_business_statement",
    "business_verified",
    "technically_verified",
})

# Tidligere AI-konklusioner er ikke selvstændige
# kildebeviser. De kan dog pege på alternativer.
GUIDANCE_CLASSES = frozenset({
    "reviewed_field_binding",
    "provisional_field_binding",
    "unverified_hypothesis",
})


def fingerprint(value: Any) -> str:
    """Beregn deterministisk SHA-256."""

    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _normalize_field(value: str) -> str:

    if not isinstance(value, str):
        raise ValueError("Ugyldig feltidentitet.")

    parts = value.strip().upper().split(".")

    if (
        len(parts) != 2
        or not all(
            IDENTIFIER.fullmatch(part)
            for part in parts
        )
    ):
        raise ValueError(
            "Feltidentitet skal være TABEL.FELT."
        )

    return ".".join(parts)


def _normalize_strings(
    values: list[str] | None,
) -> list[str]:

    if values is None:
        return []

    if not isinstance(values, list):
        raise ValueError("Forventede en liste.")

    if any(
        not isinstance(value, str)
        or not value.strip()
        for value in values
    ):
        raise ValueError("Ugyldig tekstværdi.")

    return sorted({
        value.strip()
        for value in values
    })


def create_evidence_query(
    *,
    project_id: str,
    concepts: list[str],
    fields: list[str],
    required_keys: list[str] | None = None,
    candidate_fields: list[str] | None = None,
    excluded_keys: list[str] | None = None,
) -> dict[str, Any]:
    """Opret en normaliseret evidensforespørgsel.

    Kan konstrueres af Python ud fra eksisterende
    informationsbehov eller på baggrund af en AI-plan.
    """

    if (
        not isinstance(project_id, str)
        or not project_id.strip()
    ):
        raise ValueError("Projektidentifikator mangler.")

    concepts = _normalize_strings(concepts)

    fields = sorted({
        _normalize_field(value)
        for value in _normalize_strings(fields)
    })

    candidate_fields = sorted({
        _normalize_field(value)
        for value in _normalize_strings(
            candidate_fields
        )
    })

    required_keys = _normalize_strings(
        required_keys
    )

    excluded_keys = _normalize_strings(
        excluded_keys
    )

    if not concepts and not fields:

        raise ValueError(
            "Evidensforespørgslen mangler informationsbehov."
        )

    if set(required_keys).intersection(
        excluded_keys
    ):
        raise ValueError(
            "Krævet evidens må ikke ekskluderes."
        )

    return {
        "query_version": EVIDENCE_QUERY_VERSION,
        "project_id": project_id.strip().upper(),
        "concepts": concepts,
        "fields": fields,
        "candidate_fields": candidate_fields,
        "required_keys": required_keys,
        "excluded_keys": excluded_keys,
    }


def _applicable(
    entry: dict[str, Any],
    project_id: str,
) -> bool:
    """Kontrollér evidensens anvendelsesområde."""

    definition = entry["definition"]

    evidence_project = definition.get(
        "project"
    )

    if evidence_project is None:

        return (
            definition.get("scope")
            != "single_project"
        )

    return (
        isinstance(evidence_project, str)
        and evidence_project.strip().upper()
        == project_id
    )


def _entry_fields(
    entry: dict[str, Any],
) -> set[str]:
    """Find strukturerede fysiske feltidentiteter."""

    definition = entry["definition"]

    identities = set()

    table = definition.get("table")

    if not isinstance(table, str):
        return identities

    # Både enkeltfelter og sammenligninger
    # mellem flere felter understøttes.

    for name in (
        "field",
        "left_field",
        "right_field",
    ):

        field = definition.get(name)

        if not isinstance(field, str):
            continue

        try:

            identity = _normalize_field(
                f"{table}.{field}"
            )

        except ValueError:
            continue

        identities.add(identity)

    return identities


def _semantic_text(
    entry: dict[str, Any],
) -> str:
    """Udtræk fagligt indhold til relevanssøgning.

    Historiske fingeraftryk, kontekstnøgler og
    evidensreferencer indgår ikke som søgetekst.
    Ellers kan en feltbinding fejlagtigt matche
    alle felter i det oprindelige evidensgrundlag.
    """

    definition = entry["definition"]

    values = [
        entry.get("description", ""),
    ]

    for name in (
        "concept",
        "meaning",
        "statement",
        "label",
        "enum_text",
        "suggested_label",
        "reason",
        "limitations",
        "proposed_scope",
    ):

        value = definition.get(name)

        if isinstance(value, str):

            values.append(value)

        elif isinstance(value, list):

            values.extend(
                item
                for item in value
                if isinstance(item, str)
            )

    return " ".join(
        value
        for value in values
        if isinstance(value, str)
    )


def execute_evidence_query(
    *,
    query: dict[str, Any],
    knowledge_index: dict[str, Any],
) -> dict[str, Any]:
    """Udfør en evidensforespørgsel lokalt.

    Ingen afkortning af resultatet.

    Returnerer komplette evidensposter, separat
    vejledende viden og begrundelser for udvælgelse.

    Fingeraftrykket omfatter forespørgslen og de
    udvalgte primære evidensposter.
    """

    if not isinstance(query, dict):
        raise ValueError("Ugyldig evidensforespørgsel.")

    if query.get("query_version") != EVIDENCE_QUERY_VERSION:
        raise ValueError("Ukendt forespørgselsversion.")

    expected_keys = {
        "query_version",
        "project_id",
        "concepts",
        "fields",
        "candidate_fields",
        "required_keys",
        "excluded_keys",
    }

    if set(query) != expected_keys:

        raise ValueError(
            "Ugyldige felter i evidensforespørgslen."
        )

    query = create_evidence_query(
        project_id=query["project_id"],
        concepts=query["concepts"],
        fields=query["fields"],
        candidate_fields=query["candidate_fields"],
        required_keys=query["required_keys"],
        excluded_keys=query["excluded_keys"],
    )

    entries = knowledge_index.get("entries")

    if not isinstance(entries, dict):
        raise ValueError("Ugyldigt vidensindeks.")

    project_id = query["project_id"]

    target_fields = set(
        query["fields"]
        + query["candidate_fields"]
    )

    required_keys = set(
        query["required_keys"]
    )

    excluded_keys = set(
        query["excluded_keys"]
    )

    selected = {}
    guidance = {}
    selection_reasons = {}

    missing_required_keys = sorted(
        required_keys.difference(entries)
    )

    scope_rejected_keys = []

    for key in sorted(entries):

        if key in excluded_keys:
            continue

        entry = entries[key]

        if (
            entry.get("knowledge_type")
            in ("calculation_method", "investigation_method")
            or key.startswith("analysis_method:v1:")
            or entry["source_assessment"]["classification"]
            == "stored_analysis_method"
        ):

            if key in required_keys:

                scope_rejected_keys.append(key)

            continue

        if not _applicable(
            entry,
            project_id,
        ):

            if key in required_keys:

                scope_rejected_keys.append(
                    key
                )

            continue

        classification = entry[
            "source_assessment"
        ]["classification"]

        reasons = []

        if key in required_keys:

            reasons.append(
                "explicit_evidence_reference"
            )

        physical_fields = _entry_fields(
            entry
        )

        if physical_fields.intersection(
            target_fields
        ):

            reasons.append(
                "physical_field_match"
            )

        if classification in GENERAL_CONTEXT_CLASSES:

            reasons.append(
                "conservative_general_context"
            )

        semantic_text = _semantic_text(
            entry
        )

        for concept in query["concepts"]:

            terms = _search_terms(concept)

            if not terms:
                continue

            score = _calculate_score(
                query=concept,
                terms=terms,
                key="",
                description=semantic_text,
                definition_text="",
            )

            if score > 0:

                reasons.append(
                    "semantic_candidate_match"
                )

                break

        if not reasons:
            continue

        selection_reasons[key] = sorted(
            set(reasons)
        )

        if classification in GUIDANCE_CLASSES:

            guidance[key] = deepcopy(
                entry
            )

        else:

            selected[key] = deepcopy(
                entry
            )

    # Direkte refereret vejledende viden må
    # fremgå af resultatet, men må ikke blive
    # selvstændig primær kildeevidens.

    related_fields = set(target_fields)

    for entry in selected.values():

        related_fields.update(
            _entry_fields(entry)
        )

    for entry in guidance.values():

        related_fields.update(
            _entry_fields(entry)
        )

    # Dokumentation for relaterede fysiske felter
    # medtages uden at udvide til hele tabeller.

    for key in sorted(entries):

        if key in selected or key in excluded_keys:
            continue

        entry = entries[key]

        if not _applicable(entry, project_id):
            continue

        if (
            entry["source_assessment"]["classification"]
            != "documented_field_metadata"
        ):
            continue

        if not _entry_fields(entry).intersection(
            related_fields
        ):
            continue

        selected[key] = deepcopy(entry)

        selection_reasons[key] = [
            "related_field_documentation"
        ]

    selected_keys = sorted(selected)

    guidance_keys = sorted(guidance)

    # Kun fagligt indhold fra vejledende viden
    # indgaar i dens fingeraftryk.
    #
    # Interne kontrolnoegler, tidligere konteksthashes
    # og revisionshistorik udelades for at undgaa
    # cirkulaere afhaengigheder.

    guidance_context = {}

    for key in guidance_keys:

        entry = guidance[key]
        definition = entry["definition"]

        guidance_context[key] = {
            "classification": entry[
                "source_assessment"
            ]["classification"],
            "verification_status": entry[
                "verification_status"
            ],
            "description": entry.get(
                "description"
            ),
            "definition": {
                name: definition.get(name)
                for name in (
                    "table",
                    "field",
                    "left_field",
                    "right_field",
                    "concept",
                    "meaning",
                    "statement",
                    "suggested_label",
                    "unit",
                    "zero_is_missing",
                    "scope",
                    "project",
                    "confidence_ceiling",
                    "proposed_confidence",
                    "limitations",
                )
            },
        }

    guidance_hash = fingerprint(
        guidance_context
    )

    required_guidance_keys = sorted(
        required_keys.intersection(guidance)
    )

    complete = not (
        missing_required_keys
        or scope_rejected_keys
        or required_guidance_keys
    )

    context_hash = fingerprint({
        "query": query,
        "evidence": selected,
        "guidance_fingerprint": guidance_hash,
    })

    return {
        "query": query,
        "query_fingerprint": fingerprint(query),
        "context_fingerprint": context_hash,
        "evidence": selected,
        "evidence_keys": selected_keys,
        "evidence_count": len(selected_keys),
        "guidance": guidance,
        "guidance_keys": guidance_keys,
        "guidance_count": len(guidance_keys),
        "guidance_fingerprint": guidance_hash,
        "guidance_context": guidance_context,
        "related_fields": sorted(related_fields),
        "required_guidance_keys": required_guidance_keys,
        "selection_reasons": selection_reasons,
        "missing_required_keys": missing_required_keys,
        "scope_rejected_keys": scope_rejected_keys,
        "scanned_entries": len(entries),
        "query_complete": complete,
        "business_meaning_verified": False,
    }

def validate_evidence_query_snapshot(
    *,
    query: dict[str, Any],
    expected_fingerprint: str,
    knowledge_index: dict[str, Any],
) -> dict[str, Any]:
    """Kontrollér et tidligere udvalgt evidensgrundlag.

    Anvendes både før permanent lagring og ved
    senere genbrug af lærte feltbindinger.

    Ingen AI-kald eller databaseændringer.
    """

    if (
        not isinstance(expected_fingerprint, str)
        or not re.fullmatch(
            r"[0-9a-f]{64}",
            expected_fingerprint,
        )
    ):
        raise ValueError(
            "Ugyldigt evidensfingeraftryk."
        )

    result = execute_evidence_query(
        query=query,
        knowledge_index=knowledge_index,
    )

    issues = []

    if not result["query_complete"]:

        issues.append(
            "evidence_query_incomplete"
        )

    fingerprint_matches = (
        result["context_fingerprint"]
        == expected_fingerprint
    )

    if not fingerprint_matches:

        issues.append(
            "evidence_query_context_changed"
        )

    valid = not issues

    return {
        "valid": valid,
        "requires_review": not valid,
        "query_complete": result[
            "query_complete"
        ],
        "fingerprint_matches": fingerprint_matches,
        "expected_fingerprint": expected_fingerprint,
        "current_fingerprint": result[
            "context_fingerprint"
        ],
        "evidence_keys": result[
            "evidence_keys"
        ],
        "guidance_keys": result[
            "guidance_keys"
        ],
        "missing_required_keys": result[
            "missing_required_keys"
        ],
        "scope_rejected_keys": result[
            "scope_rejected_keys"
        ],
        "required_guidance_keys": result[
            "required_guidance_keys"
        ],
        "issues": issues,
        "business_meaning_verified": False,
    }

def create_binding_evidence_query(
    *,
    project_id: str,
    proposal: dict[str, Any],
    required_keys: list[str],
) -> dict[str, Any]:
    """Konstruér en reproducerbar forespørgsel for en feltbinding.

    Feltbindingens egen vidensnøgle beregnes før lagring,
    så bindingen aldrig indgår i sin egen evidenskontekst.

    Identitetsberegningen følger den eksisterende
    feltbindingsmodel i roerbot_investigation_memory.
    """

    import unicodedata

    project_id = project_id.strip().upper()

    table = proposal["table"].strip().upper()
    field = proposal["field"].strip().upper()
    concept = proposal["concept"].strip()

    normalized_concept = unicodedata.normalize(
        "NFKC",
        concept.casefold(),
    )

    normalized_concept = " ".join(
        normalized_concept.split()
    )

    concept_slug = re.sub(
        r"[^a-z0-9]+",
        "_",
        normalized_concept,
    ).strip("_")[:50]

    if not concept_slug:
        concept_slug = "concept"

    binding_hash = fingerprint({
        "project": project_id,
        "table": table,
        "field": field,
        "concept": normalized_concept,
    })[:24]

    knowledge_key = (
        f"field_binding:v1:"
        f"{table}:{field}:"
        f"{concept_slug}:{binding_hash}"
    )

    return create_evidence_query(
        project_id=project_id,
        concepts=[concept],
        fields=[f"{table}.{field}"],
        required_keys=required_keys,
        excluded_keys=[knowledge_key],
    )