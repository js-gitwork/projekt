
"""Forbered viden fra Rørbots planbaserede undersøgelser.

Omsætter målte C5-relationer til KnowledgeCatalog-poster.

Denne version er bevidst dry-run:
- Ingen databaseændringer
- Ingen AI-genererede feltbetydninger
- Ingen automatisk verificering
- Ingen overskrivning af eksisterende viden
"""

from __future__ import annotations

from typing import Any


def prepare_investigation_memory(
    investigation: dict[str, Any],
) -> list[dict[str, Any]]:
    """Forbered observerede relationer til KnowledgeCatalog."""

    if not isinstance(investigation, dict):
        raise TypeError("Undersøgelsen skal være et objekt.")

    project_id = investigation.get("project_id")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    relations = investigation.get("relations", [])

    if not isinstance(relations, list):
        raise ValueError("Relationsresultater skal være en liste.")

    prepared = []
    seen = set()

    for relation in relations:
        if not isinstance(relation, dict):
            raise ValueError("Ugyldigt relationsresultat.")

        source_table = relation["source_table"]
        source_column = relation["source_column"]
        target_table = relation["target_table"]
        target_column = relation["target_column"]

        matched = relation["matched_references"]
        nonnull = relation["nonnull_references"]
        missing = relation["missing_references"]
        duplicates = relation["duplicate_target_key_values"]

        identifiers = (
            source_table,
            source_column,
            target_table,
            target_column,
        )

        if not all(
            isinstance(value, str) and value
            for value in identifiers
        ):
            raise ValueError("Ugyldige relationsfelter.")

        if not all(
            type(value) is int and value >= 0
            for value in (matched, nonnull, missing, duplicates)
        ):
            raise ValueError("Ugyldige målinger.")

        if matched + missing != nonnull:
            raise ValueError("Modstridende relationstællinger.")

        # Ingen observation kan dokumenteres uden faktiske matches.
        if matched == 0:
            continue

        identity = (
            project_id,
            source_table,
            source_column,
            target_table,
            target_column,
        )

        if identity in seen:
            raise ValueError("Dubleret relationsobservation.")

        seen.add(identity)

        knowledge_key = (
            "project_relation:"
            + ":".join(identity)
        )

        description = (
            f"Observeret C5-relation på projekt {project_id}: "
            f"{source_table}.{source_column} -> "
            f"{target_table}.{target_column}. "
            f"{matched} af {nonnull} referencer matcher."
        )

        definition = {
            "project": project_id,
            "left_table": source_table,
            "left_field": source_column,
            "right_table": target_table,
            "right_field": target_column,
            "relationship_type": "observed_join",
            "verification_method": (
                "check_relation_candidates"
            ),
            "checked_references": nonnull,
            "matched_references": matched,
            "unmatched_references": missing,
            "duplicate_target_key_values": duplicates,
            "observation_status": "data_checked",
            "business_meaning_verified": False,
            "scope": "single_project",
        }

        prepared.append({
            "source_key": "c5",
            "knowledge_key": knowledge_key,
            "knowledge_type": "observation",
            "description": description,
            "definition": definition,
            "actor": "python:plan_engine",
            "reason": (
                "Observeret under planbaseret C5-undersøgelse"
            ),
            "intended_verification_status": "discovered",
            "saved": False,
        })

    return prepared


def prepare_distribution_method(
    result: dict[str, Any],
) -> list[dict[str, Any]]:
    """Forbered en genanvendelig fordelingsmetode."""

    if not isinstance(result, dict):
        raise TypeError("Resultatet skal være et objekt.")

    if result.get("status") != "provisional_data_retrieved":
        return []

    selected = result.get("selected_field")
    review = result.get("evidence_review")
    data = result.get("data")

    if not all(
        isinstance(item, dict)
        for item in (selected, review, data)
    ):
        return []

    if review.get("status") not in (
        "candidate_retained",
        "candidate_revised",
    ):
        return []

    if review.get("preferred_candidate") != selected:
        return []

    table = selected.get("table")
    column = selected.get("column")

    if not all(
        isinstance(value, str) and value.strip()
        for value in (table, column)
    ):
        return []

    if (
        data.get("table") != table
        or data.get("column") != column
        or data.get("project_id") != result.get("project_id")
        or review.get("project_id") != result.get("project_id")
        or data.get("source") != "c5"
        or data.get("status") != "data_retrieved"
    ):
        return []

    if data.get("knowledge_search_complete") is not True:
        return []

    if data.get("all_observed_codes_documented") is not True:
        return []

    if data.get("documentation_errors"):
        return []

    distribution = data.get("distribution")

    if not isinstance(distribution, list) or not distribution:
        return []

    total = data.get("total_rows")

    if type(total) is not int or total <= 0:
        return []

    counts = []

    for item in distribution:

        if not isinstance(item, dict):
            return []

        count = item.get("count")

        if type(count) is not int or count <= 0:
            return []

        if item.get("label_authoritative") is not True:
            return []

        if item.get("documentation_conflicts"):
            return []

        counts.append(count)

    if sum(counts) != total:
        return []

    values = [item.get("value") for item in distribution]

    if not all(isinstance(value, str) for value in values):
        return []

    if len(set(values)) != len(values):
        return []

    documentation_keys = set()

    for item in distribution:
        evidence = item.get("documentation_evidence", [])

        if not isinstance(evidence, list) or not evidence:
            return []

        for reference in evidence:
            if not isinstance(reference, dict):
                return []

            key = reference.get("knowledge_key")

            if not isinstance(key, str) or not key:
                return []

            documentation_keys.add(key)

    knowledge_key = (
        f"method:field_distribution:v1:{table}:{column}"
    )

    description = (
        f"Fordeling og optælling af registreringer "
        f"efter dokumenterede kodebetegnelser "
        f"i C5-feltet {table}.{column}."
    )

    definition = {
        "method_version": 1,
        "operation": "field_distribution",
        "scope": "single_project",
        "table": table,
        "column": column,
        "aggregation": "count_rows_by_value",
        "result_unit": "table_rows",
        "label_strategy": "documented_enum",
        "documentation_keys": sorted(documentation_keys),
        "execution": "execute_field_distribution",
        "validation": [
            "current_schema",
            "complete_project_read",
            "consistent_row_count",
            "documented_code_labels",
        ],
        "evidence_method": (
            "successful_reviewed_field_distribution"
        ),
        "business_meaning_verified": False,
    }

    return [{
        "source_key": "c5",
        "knowledge_key": knowledge_key,
        "knowledge_type": "investigation_method",
        "description": description,
        "definition": definition,
        "actor": "python:plan_engine",
        "reason": (
            "Genanvendelig metode observeret under "
            "gennemført planbaseret undersøgelse"
        ),
        "intended_verification_status": "discovered",
        "saved": False,
    }]

