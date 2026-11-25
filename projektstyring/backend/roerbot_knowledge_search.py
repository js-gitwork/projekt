
"""Komplet, målrettet søgning i Rørbots KnowledgeCatalog.

Søger i alle relevante katalogposter uden at ændre
den eksisterende grænse i KnowledgeRepository.list_entries().

Kun de bedst rangerede resultater returneres til agenten.

Bevarer:
- Kildeafgrænsning til C5
- Skemafingerprint
- Beskyttelse mod deprecated viden
- Verificeringsstatus
- Læsende databaseadgang
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select

from projektstyring.backend.database.connection import SessionLocal
from projektstyring.backend.knowledge_service import KnowledgeService
from projektstyring.backend.db_models.knowledge import KnowledgeEntry


def _tokens(value: str) -> list[str]:
    return re.findall(
        r"[^\W_]+",
        value.casefold(),
        flags=re.UNICODE,
    )


def search_knowledge(
    query: str,
    limit: int = 10,
    knowledge_type: str | None = None,
) -> dict[str, Any]:
    """Søg i hele det aktive C5-videnskatalog."""

    query = str(query or "").strip()

    if not query:
        raise ValueError("Søgeord mangler.")

    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Limit skal være mellem 1 og 20.")

    terms = list(dict.fromkeys(_tokens(query)))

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
                KnowledgeEntry.knowledge_type == knowledge_type
            )

        statement = statement.order_by(
            KnowledgeEntry.knowledge_key
        )

        matches = []
        scanned = 0

        for entry in session.scalars(
            statement.execution_options(yield_per=100)
        ):
            scanned += 1

            definition = entry.definition or {}

            key = str(entry.knowledge_key).casefold()
            description = str(entry.description).casefold()

            definition_text = json.dumps(
                definition,
                ensure_ascii=False,
                default=str,
            ).casefold()

            score = 0

            for term in terms:
                if term in key:
                    score += 5
                if term in description:
                    score += 3
                if term in definition_text:
                    score += 1

            if score == 0:
                continue

            matches.append({
                "score": score,
                "knowledge_key": entry.knowledge_key,
                "knowledge_type": entry.knowledge_type,
                "description": entry.description,
                "definition": definition,
                "verification_status": entry.verification_status,
                "documentation_source": definition.get(
                    "documentation_source"
                ),
            })

        matches.sort(
            key=lambda item: (
                -item["score"],
                item["knowledge_key"],
            )
        )

        results = matches[:limit]

        return {
            "query": query,
            "matches": results,
            "returned_count": len(results),
            "total_matches_in_scanned_entries": len(matches),
            "scanned_entries": scanned,
            "search_complete": True,
            "note": (
                "Hele det aktive C5-katalog er gennemsøgt. "
                "Kun de bedst rangerede resultater returneres. "
                "Tekstligt match beviser ikke feltets betydning. "
                "Dokumenteret metadata og verificeret "
                "forretningsviden er forskellige ting."
            ),
        }
