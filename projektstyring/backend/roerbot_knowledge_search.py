"""Målrettet søgning i Rørbots aktive KnowledgeCatalog."""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select

from projektstyring.backend.database.connection import SessionLocal
from projektstyring.backend.knowledge_service import (
    KnowledgeService,
    _is_documented_field_dictionary,
)
from projektstyring.backend.db_models.knowledge import (
    KnowledgeEntry,
)


STOP_WORDS = {
    "c5",
    "vpo",
    "felt",
    "field",
    "definition",
    "meaning",
    "data",
    "system",
    "database",
    "og",
    "i",
    "af",
    "for",
    "med",
    "som",
    "til",
    "the",
    "and",
    "of",
    "in",
    "to",
    "a",
    "an",
}


def _tokens(value: str) -> list[str]:

    return re.findall(
        r"[^\W_]+",
        value.casefold(),
        flags=re.UNICODE,
    )


def _search_terms(query: str) -> list[str]:

    tokens = list(dict.fromkeys(_tokens(query)))

    meaningful = [
        token
        for token in tokens
        if token not in STOP_WORDS
        and len(token) >= 2
    ]

    return meaningful or tokens


def _calculate_score(
    *,
    query: str,
    terms: list[str],
    key: str,
    description: str,
    definition_text: str,
) -> int:

    key = key.casefold()
    description = description.casefold()
    definition_text = definition_text.casefold()

    if key == query.casefold():
        return 10000

    key_tokens = set(_tokens(key))
    description_tokens = set(_tokens(description))
    definition_tokens = set(_tokens(definition_text))

    score = 0
    matched_terms = 0

    for term in terms:

        matched = False

        if term in key_tokens:
            score += 12
            matched = True

        elif term in key:
            score += 5
            matched = True

        if term in description_tokens:
            score += 7
            matched = True

        elif term in description:
            score += 3
            matched = True

        if term in definition_tokens:
            score += 3
            matched = True

        elif term in definition_text:
            score += 1
            matched = True

        if matched:
            matched_terms += 1

    if not matched_terms:
        return 0

    score += matched_terms * 5

    if matched_terms == len(terms):
        score += 20

    return score


def _assess_source(
    session,
    entry,
) -> dict[str, Any]:

    definition = entry.definition or {}

    if _is_documented_field_dictionary(session, entry):

        return {
            "classification": "documented_field_metadata",
            "priority": 80,
            "documented_scope": [
                "field",
                "label",
                "data_type",
                "enum_text",
            ],
            "business_meaning_verified": (
                entry.verification_status
                == "business_verified"
            ),
            "note": (
                "Dokumenteret feltmetadata, "
                "ikke yderligere forretningsregler."
            ),
        }

    if entry.verification_status == "business_verified":

        return {
            "classification": "business_verified",
            "priority": 100,
        }

    if entry.verification_status == "technically_verified":

        return {
            "classification": "technically_verified",
            "priority": 90,
            "note": (
                "Teknisk verificering beviser ikke "
                "automatisk forretningsbetydning."
            ),
        }

    if (
        entry.knowledge_type == "business_concept"
        and entry.knowledge_key.startswith(
            "business_statement:v1:"
        )
        and definition.get("statement_version") == 1
        and definition.get("evidence_kind")
        == "user_business_statement"
        and isinstance(definition.get("statement"), str)
        and definition["statement"].strip()
    ):

        return {
            "classification": "user_business_statement",
            "priority": 70,
            "evidence_scope": definition.get("scope"),
            "project": definition.get("project"),
            "supports": [
                "business_terminology",
                "business_process",
                "business_intent",
                "registration_practice",
            ],
            "does_not_establish": [
                "physical_field_binding",
                "technical_relationship",
                "universal_validity",
                "authenticated_author",
            ],
            "note": (
                "Faglig forklaring modtaget fra brugeren. "
                "Anvendes til forståelse af faglig betydning "
                "og virksomhedens registreringspraksis. "
                "Beviser ikke alene en teknisk feltbinding. "
                "Brugerens identitet er endnu ikke verificeret."
            ),
        }

    if (
        entry.knowledge_type == "observation"
        and entry.knowledge_key.startswith(
            "field_observation:v1:"
        )
        and definition.get("observation_version") == 1
        and definition.get("operation")
        == "field_comparison"
        and definition.get("evidence_method")
        == "compare_candidate_fields"
    ):

        return {
            "classification": "observed_field_comparison",
            "priority": 60,
            "evidence_scope": definition.get("scope"),
            "project": definition.get("project"),
            "supports": [
                "observed_value_equality",
                "observed_value_difference",
                "observed_zero_patterns",
                "observed_missing_patterns",
            ],
            "does_not_establish": [
                "semantic_field_equivalence",
                "business_meaning",
                "cross_project_validity",
                "current_data_state",
                "data_copy_direction",
            ],
            "note": (
                "Historisk feltsammenligning på et konkret "
                "projekt. Dokumenterer observerede "
                "datamønstre, men ikke nødvendigvis "
                "felternes faglige betydning. "
                "Må ikke anvendes som aktuelle produktionsdata."
            ),
        }

    if (
        entry.knowledge_type == "field_meaning"
        and entry.knowledge_key.startswith(
            "field_binding:v1:"
        )
        and definition.get("binding_version") == 1
    ):

        return {
            "classification": "provisional_field_binding",
            "priority": 40,
            "proposed_confidence": definition.get(
                "proposed_confidence"
            ),
            "confidence_ceiling": definition.get(
                "confidence_ceiling"
            ),
            "evidence_scope": definition.get(
                "evidence_scope"
            ),
            "supports": [
                "candidate_field_selection",
                "investigation_guidance",
            ],
            "does_not_establish": [
                "verified_business_meaning",
                "verified_field_binding",
                "universal_validity",
            ],
            "note": (
                "Foreløbig feltbinding baseret på tidligere "
                "undersøgelser. Skal vurderes sammen med "
                "den oprindelige evidens og eventuelle "
                "modstridende oplysninger."
            ),
        }

    return {
        "classification": "unverified_hypothesis",
        "priority": 10,
        "note": (
            "Tidligere erfaring eller hypotese. "
            "Kræver selvstændig efterprøvning."
        ),
    }


def search_knowledge(
    query: str,
    limit: int = 10,
    knowledge_type: str | None = None,
) -> dict[str, Any]:

    query = str(query or "").strip()

    if not query:
        raise ValueError("Søgeord mangler.")

    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Limit skal være mellem 1 og 20.")

    terms = _search_terms(query)

    if not terms:
        raise ValueError("Søgeord indeholder ingen ord.")

    with SessionLocal() as session:

        service = KnowledgeService(session)

        source = service.repository.get_source("c5")

        if source is None:
            return {
                "query": query,
                "matches": [],
                "returned_count": 0,
                "total_matches_in_scanned_entries": 0,
                "scanned_entries": 0,
                "search_complete": True,
                "note": "C5-kilden er ikke registreret.",
            }

        statement = select(KnowledgeEntry).where(
            KnowledgeEntry.source_id == source.id,
            KnowledgeEntry.schema_fingerprint
            == source.schema_fingerprint,
            KnowledgeEntry.verification_status != "deprecated",
        )

        if knowledge_type is not None:
            statement = statement.where(
                KnowledgeEntry.knowledge_type
                == knowledge_type
            )

        statement = statement.order_by(
            KnowledgeEntry.knowledge_key
        )

        matches = []
        scanned = 0

        for entry in session.scalars(statement):

            scanned += 1

            definition = entry.definition or {}

            definition_text = json.dumps(
                definition,
                ensure_ascii=False,
                default=str,
            )

            score = _calculate_score(
                query=query,
                terms=terms,
                key=entry.knowledge_key,
                description=entry.description,
                definition_text=definition_text,
            )

            if score:

                matches.append((score, entry))

        matches.sort(
            key=lambda item: (
                -item[0],
                item[1].knowledge_key,
            )
        )

        results = []

        for score, entry in matches[:limit]:

            definition = entry.definition or {}

            results.append({
                "score": score,
                "knowledge_key": entry.knowledge_key,
                "knowledge_type": entry.knowledge_type,
                "description": entry.description,
                "definition": definition,
                "verification_status": (
                    entry.verification_status
                ),
                "documentation_source": definition.get(
                    "documentation_source"
                ),
                "source_assessment": _assess_source(
                    session, entry
                ),
            })

        return {
            "query": query,
            "search_terms": terms,
            "matches": results,
            "returned_count": len(results),
            "total_matches_in_scanned_entries": len(matches),
            "scanned_entries": scanned,
            "search_complete": True,
            "note": (
                "Hele det aktive katalog inden for "
                "den valgte vidensafgrænsning er gennemsøgt. "
                "Relevans er ikke det samme som bevisværdi. "
                "Anvend source_assessment og videnspostens "
                "oprindelige begrænsninger."
            ),
        }

def build_knowledge_index() -> dict[str, Any]:
    """Byg et kompakt indeks over aktiv C5-viden.

    Indekset er en orienteringsoversigt, ikke evidens.
    Fuld dokumentation hentes efter valg af vidensposter.
    """

    entries = {}
    lines = []
    documented_count = 0
    other_count = 0

    with SessionLocal() as session:

        service = KnowledgeService(session)
        source = service.repository.get_source("c5")

        if source is None:
            raise ValueError(
                "C5-kilden mangler i KnowledgeCatalog."
            )

        statement = select(KnowledgeEntry).where(
            KnowledgeEntry.source_id == source.id,
            KnowledgeEntry.schema_fingerprint
            == source.schema_fingerprint,
            KnowledgeEntry.verification_status != "deprecated",
        ).order_by(
            KnowledgeEntry.knowledge_type,
            KnowledgeEntry.knowledge_key,
        )

        for entry in session.scalars(statement):

            definition = entry.definition or {}
            assessment = _assess_source(session, entry)

            classification = assessment["classification"]

            item = {
                "knowledge_key": entry.knowledge_key,
                "knowledge_type": entry.knowledge_type,
                "description": entry.description,
                "definition": definition,
                "verification_status": entry.verification_status,
                "source_assessment": assessment,
            }

            entries[entry.knowledge_key] = item

            if classification == "documented_field_metadata":

                line = "{}.{} | {} | {}".format(
                    definition.get("table", ""),
                    definition.get("field", ""),
                    definition.get("label", ""),
                    definition.get("data_type", ""),
                )

                if definition.get("enum_text"):
                    line += " | " + definition["enum_text"]

                documented_count += 1

            else:

                description = " ".join(
                    entry.description.split()
                )

                line = "{} | {} | {} | {}".format(
                    entry.knowledge_key,
                    entry.knowledge_type,
                    classification,
                    description[:300],
                )

                other_count += 1

            lines.append(line)

    text_index = "\n".join(lines)

    return {
        "source": "c5",
        "index_text": text_index,
        "index_chars": len(text_index),
        "entry_count": len(entries),
        "documented_count": documented_count,
        "other_count": other_count,
        "entries": entries,
    }
