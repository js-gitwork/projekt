
"""Indsamling af kandidatevidens til Rørbots dataplaner.

Profilerer mulige C5-tabeller og sammenholder fundne felter
med eksisterende observationer i KnowledgeCatalog.

Ingen faste C5-feltmappinger, AI-kald eller databaseændringer.

KnowledgeCatalog-observationer dokumenterer ikke automatisk
et felts forretningsmæssige betydning.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.roerbot_c5_field_profiler import (
    profile_categorical_columns,
)
from projektstyring.backend.roerbot_field_knowledge import (
    find_field_knowledge,
)


def collect_candidate_evidence(
    resolution: dict[str, Any],
    *,
    max_tables: int = 5,
    max_candidates_per_table: int = 12,
) -> dict[str, Any]:
    """Saml kategorifelter og relevant tidligere feltviden."""

    if not isinstance(resolution, dict):
        raise TypeError("Der kræves et resolver-resultat.")

    project_id = resolution.get("project_id")
    tables = resolution.get("candidate_tables")

    if not isinstance(project_id, str) or not project_id:
        raise ValueError("Projektidentifikator mangler.")

    if not isinstance(tables, list):
        raise ValueError("Resolver-resultatet mangler tabeller.")

    if (
        type(max_tables) is not int
        or not 1 <= max_tables <= 20
    ):
        raise ValueError("max_tables skal være mellem 1 og 20.")

    if (
        type(max_candidates_per_table) is not int
        or not 1 <= max_candidates_per_table <= 30
    ):
        raise ValueError(
            "max_candidates_per_table skal være mellem 1 og 30."
        )

    selected_tables = tables[:max_tables]
    candidates = []
    errors = []

    # Undgå gentagne katalogopslag for samme felt.
    knowledge_cache: dict[
        tuple[str, str], dict[str, Any]
    ] = {}

    for table_info in selected_tables:
        table = table_info["table"]

        try:
            profile = profile_categorical_columns(
                table=table,
                project_id=project_id,
                limit=max_candidates_per_table,
            )
        except (ValueError, RuntimeError) as error:
            errors.append({
                "table": table,
                "stage": "field_profiling",
                "error": str(error),
            })
            continue

        for item in profile.get("candidates", []):
            column = item["column"]
            field_key = (table.upper(), column.upper())

            if field_key not in knowledge_cache:
                try:
                    knowledge_cache[field_key] = (
                        find_field_knowledge(
                            table=table,
                            column=column,
                        )
                    )
                except Exception as error:
                    # Manglende hukommelsesadgang må ikke
                    # gøre en faktisk C5-profilering ugyldig.
                    errors.append({
                        "table": table,
                        "column": column,
                        "stage": "knowledge_lookup",
                        "error_type": type(error).__name__,
                        "error": str(error),
                    })

                    knowledge_cache[field_key] = {
                        "observations": [],
                        "observation_count": 0,
                        "search_complete": False,
                        "lookup_failed": True,
                    }

            field_knowledge = knowledge_cache[field_key]

            candidates.append({
                "table": table,
                "column": column,
                "distinct_values": item["distinct_values"],
                "distribution": item["distribution"],
                "project_rows": profile["rows_examined"],
                "semantic_verified": False,
                "evidence_type": "observed_distribution",
                "field_knowledge": {
                    "observations": field_knowledge.get(
                        "observations", []
                    ),
                    "observation_count": field_knowledge.get(
                        "observation_count", 0
                    ),
                    "search_complete": field_knowledge.get(
                        "search_complete", False
                    ),
                    "lookup_failed": field_knowledge.get(
                        "lookup_failed", False
                    ),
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
                    "authoritative_mapping": False,
                },
            })

    fields_with_knowledge = sum(
        bool(
            item["field_knowledge"]["observations"]
        )
        for item in candidates
    )

    return {
        "project_id": project_id,
        "goal": resolution.get("goal"),
        "required_concepts": resolution.get(
            "required_concepts", []
        ),
        "knowledge": resolution.get("knowledge", []),
        "candidates": candidates,
        "tables_profiled": len(selected_tables),
        "tables_available": len(tables),
        "fields_with_prior_knowledge": fields_with_knowledge,
        "errors": errors,
        "status": "needs_semantic_evaluation",
        "limitations": [
            "Kandidaterne er fundet statistisk.",
            "Feltprofileringen undersøger kun heltalsfelter.",
            "Tekstfelter og andre datatyper kan være relevante.",
            "Kun et begrænset antal tabeller er profileret.",
            "Historiske kodeobservationer er ikke en officiel enum.",
            "Katalogopslag kan være ufuldstændige.",
            "Antal rækker er ikke nødvendigvis antal installationer.",
        ],
    }
