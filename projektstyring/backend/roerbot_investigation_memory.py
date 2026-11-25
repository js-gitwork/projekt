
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
