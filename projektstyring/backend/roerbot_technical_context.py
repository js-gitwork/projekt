"""Automatisk genfinding af relevant teknisk erfaring."""

from __future__ import annotations

import json
from typing import Any

from projektstyring.backend.roerbot_knowledge_search import (
    search_knowledge,
)


MAX_CONTEXT_CHARS = 8000
MAX_METHODS = 4


def build_technical_context(
    *,
    project_id: str | None = None,
) -> dict[str, Any]:

    queries = []

    if project_id:

        queries.append(
            "projektidentifikation projektnummer "
            "project identification filtering"
        )

    collected = {}
    omitted = 0

    for query in queries:

        result = search_knowledge(
            query=query,
            knowledge_type="investigation_method",
            limit=MAX_METHODS,
        )

        for entry in result["matches"]:

            key = entry["knowledge_key"]

            if key in collected:
                continue

            candidate = {
                "knowledge_key": key,
                "knowledge_type": entry["knowledge_type"],
                "description": entry["description"],
                "definition": entry["definition"],
                "verification_status": (
                    entry["verification_status"]
                ),
                "source_assessment": (
                    entry["source_assessment"]
                ),
            }

            proposed = [
                *collected.values(),
                candidate,
            ]

            size = len(json.dumps(
                proposed,
                ensure_ascii=False,
                default=str,
            ))

            if (
                size > MAX_CONTEXT_CHARS
                or len(collected) >= MAX_METHODS
            ):
                omitted += 1
                continue

            collected[key] = candidate

    return {
        "context_type": "technical_work_context",
        "methods": list(collected.values()),
        "returned_count": len(collected),
        "omitted_candidates": omitted,
        "new_source_evidence": False,
        "note": (
            "Automatisk genfundne tekniske erfaringer. "
            "De er ikke nye kildeobservationer. "
            "Efterprøv metodernes relevans og begrænsninger "
            "før anvendelse. Ingen gemt SQL udføres automatisk."
        ),
    }
