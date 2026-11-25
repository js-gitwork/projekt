
"""Datakildeopdagelse for Rørbots planbaserede undersøgelser.

Samler projektets mulige C5-tabeller og relevant eksisterende viden.

Denne komponent vælger ikke C5-felter, udleder ikke
forretningsbetydning og ændrer ingen data.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.roerbot_query_plan import QueryPlan
from projektstyring.backend.roerbot_c5_project_discovery import (
    discover_project_tables,
)
from projektstyring.backend.roerbot_knowledge_search import (
    search_knowledge,
)


def resolve_plan_sources(
    plan: QueryPlan,
    *,
    table_limit: int = 60,
    knowledge_limit: int = 3,
) -> dict[str, Any]:
    """Find mulige datakilder til en valideret dataplan."""

    if not isinstance(plan, QueryPlan):
        raise TypeError("Der kræves en valideret QueryPlan.")

    if not 1 <= table_limit <= 60:
        raise ValueError("table_limit skal være mellem 1 og 60.")

    if not 1 <= knowledge_limit <= 10:
        raise ValueError("knowledge_limit skal være mellem 1 og 10.")

    discovery = discover_project_tables(
        project_id=plan.project_id,
        limit=table_limit,
    )

    tables = discovery["tables"]

    concepts = list(
        dict.fromkeys(
            list(plan.required_data) + list(plan.group_by)
        )
    )

    knowledge_results = []

    for concept in concepts:
        result = search_knowledge(
            query=concept,
            limit=knowledge_limit,
        )

        knowledge_results.append({
            "concept": concept,
            "matches": [
                {
                    "knowledge_key": item.get("knowledge_key"),
                    "description": item.get("description"),
                    "verification_status": item.get(
                        "verification_status"
                    ),
                    "definition": item.get("definition"),
                }
                for item in result.get("matches", [])
            ],
            "search_complete": result.get("search_complete"),
        })

    return {
        "project_id": plan.project_id,
        "goal": plan.goal,
        "required_concepts": concepts,
        "candidate_tables": [
            {
                "schema": item["schema_name"],
                "table": item["table_name"],
                "project_rows": item["row_count"],
                "business_meaning_verified": False,
            }
            for item in tables
        ],
        "knowledge": knowledge_results,
        "tables_checked": discovery["tables_checked"],
        "candidate_limit": discovery["candidate_limit"],
        "discovery_errors": discovery["errors"],
        "source_discovery_complete": False,
        "selected_bindings": {},
        "status": "needs_candidate_evaluation",
        "limitations": [
            "Tabelopdagelsen er begrænset til undersøgte kandidater.",
            "Tabellernes forretningsmæssige betydning er ikke fastslået.",
            "KnowledgeCatalog-matches er ikke automatisk beviser.",
            "Ingen logiske begreber er endnu bundet til C5-felter.",
        ],
    }
