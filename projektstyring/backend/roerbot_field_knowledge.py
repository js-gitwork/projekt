"""Målrettet genfinding af dokumenteret C5-feltviden.

Skelner mellem:
- Betroet feltdokumentation.
- Verificeret forretningsviden.
- Historiske kodeobservationer.

Ingen AI-kald, C5-adgang eller databaseændringer.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select

from projektstyring.backend.database.connection import (
    SessionLocal,
)
from projektstyring.backend.db_models.knowledge import (
    KnowledgeEntry,
)
from projektstyring.backend.knowledge_service import (
    KnowledgeService,
    _is_documented_field_dictionary,
)


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def find_field_knowledge(
    *,
    table: str,
    column: str,
) -> dict[str, Any]:
    """Find eksisterende viden om et konkret C5-felt."""

    for name, value in (
        ("table", table),
        ("column", column),
    ):
        if (
            not isinstance(value, str)
            or not IDENTIFIER.fullmatch(value)
        ):
            raise ValueError(
                f"Ugyldigt {name}: {value}"
            )

    table = table.upper()
    column = column.upper()

    prefix = f"enum_observation:{table}:{column}:"

    observations = []
    documentation = []
    verified_knowledge = []
    hypotheses = []
    scanned_entries = 0

    with SessionLocal() as session:
        service = KnowledgeService(session)
        source = service.repository.get_source("c5")

        if source is not None:
            statement = select(KnowledgeEntry).where(
                KnowledgeEntry.source_id == source.id,
                KnowledgeEntry.schema_fingerprint
                == source.schema_fingerprint,
                KnowledgeEntry.verification_status
                != "deprecated",
                KnowledgeEntry.knowledge_type.in_(
                    ("observation", "field_meaning")
                ),
            )

            for entry in session.scalars(statement):
                scanned_entries += 1

                definition = entry.definition

                if not isinstance(definition, dict):
                    continue

                if (
                    str(
                        definition.get("table", "")
                    ).upper() != table
                    or str(
                        definition.get("field", "")
                    ).upper() != column
                ):
                    continue

                if entry.knowledge_type == "field_meaning":

                    if _is_documented_field_dictionary(
                        session, entry
                    ):
                        documentation.append({
                            "knowledge_key": (
                                entry.knowledge_key
                            ),
                            "label": definition.get("label"),
                            "data_type": definition.get(
                                "data_type"
                            ),
                            "enum_text": definition.get(
                                "enum_text"
                            ),
                            "documentation_source": (
                                definition.get(
                                    "documentation_source"
                                )
                            ),
                            "documentation_sha256": (
                                definition.get(
                                    "documentation_sha256"
                                )
                            ),
                            "verification_status": (
                                entry.verification_status
                            ),
                            "classification": (
                                "documented_field_metadata"
                            ),
                            "priority": 80,
                            "business_meaning_verified": (
                                entry.verification_status
                                == "business_verified"
                            ),
                        })

                    elif (
                        entry.verification_status
                        == "business_verified"
                    ):
                        verified_knowledge.append({
                            "knowledge_key": (
                                entry.knowledge_key
                            ),
                            "description": entry.description,
                            "definition": definition,
                            "verification_status": (
                                entry.verification_status
                            ),
                            "priority": 100,
                        })

                    else:
                        hypotheses.append({
                            "knowledge_key": (
                                entry.knowledge_key
                            ),
                            "description": entry.description,
                            "definition": definition,
                            "verification_status": (
                                entry.verification_status
                            ),
                        })

                    continue

                if not entry.knowledge_key.upper().startswith(
                    prefix.upper()
                ):
                    continue

                if (
                    definition.get("authoritative_mapping")
                    is not False
                    or definition.get(
                        "business_meaning_verified"
                    ) is not False
                ):
                    continue

                observations.append({
                    "knowledge_key": entry.knowledge_key,
                    "code": definition.get("code"),
                    "suggested_label": definition.get(
                        "suggested_label"
                    ),
                    "supporting_records": definition.get(
                        "supporting_records"
                    ),
                    "historical_records": definition.get(
                        "historical_records"
                    ),
                    "other_observed_labels": definition.get(
                        "other_observed_labels", []
                    ),
                    "verification_status": (
                        entry.verification_status
                    ),
                    "evidence_method": definition.get(
                        "evidence_method"
                    ),
                    "scope": definition.get("scope"),
                    "authoritative_mapping": False,
                })

    observations.sort(
        key=lambda item: (
            str(item["code"]).zfill(10),
            item["knowledge_key"],
        )
    )

    documentation.sort(
        key=lambda item: item["knowledge_key"]
    )

    verified_knowledge.sort(
        key=lambda item: item["knowledge_key"]
    )

    return {
        "table": table,
        "column": column,
        "observations": observations,
        "observation_count": len(observations),
        "documentation": documentation,
        "documentation_count": len(documentation),
        "verified_knowledge": verified_knowledge,
        "hypotheses": hypotheses,
        "scanned_entries": scanned_entries,
        "search_complete": True,
        "authoritative_mapping": False,
        "documented_metadata_available": bool(
            documentation
        ),
        "business_meaning_verified": bool(
            verified_knowledge
            or any(
                item["business_meaning_verified"]
                for item in documentation
            )
        ),
        "note": (
            "Betroet feltdokumentation har forrang frem "
            "for historiske kodeobservationer om samme "
            "metadata. Dokumenteret kodebetydning er "
            "ikke automatisk bevis for arbejdsstatus, "
            "registreringsenhed eller andre "
            "forretningsregler."
        ),
    }
