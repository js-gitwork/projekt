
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

def prepare_field_binding_memory(
    proposals: list[dict[str, Any]],
    investigation: dict[str, Any],
    knowledge_index: dict[str, Any],
) -> list[dict[str, Any]]:
    """Forbered AI-genererede feltbindinger til KnowledgeCatalog.

    Feltbindinger gemmes som foreløbig viden.
    Observationer er ikke automatisk faglig verificering.
    """

    import hashlib
    import re
    import unicodedata

    if not isinstance(proposals, list):
        raise ValueError("Feltbindingsforslag skal være en liste.")

    if len(proposals) > 30:
        raise ValueError("For mange feltbindingsforslag.")

    if not isinstance(investigation, dict):
        raise ValueError("Ugyldig undersøgelse.")

    if not isinstance(knowledge_index, dict):
        raise ValueError("Ugyldigt vidensindeks.")

    project_id = investigation.get("project_id")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    entries = knowledge_index.get("entries")

    if not isinstance(entries, dict):
        raise ValueError("Vidensindeksets poster mangler.")

    available_fields = {}

    for key, entry in entries.items():

        assessment = entry.get("source_assessment", {})

        if (
            assessment.get("classification")
            != "documented_field_metadata"
        ):
            continue

        definition = entry.get("definition", {})

        table = definition.get("table")
        field = definition.get("field")

        if not isinstance(table, str):
            continue

        if not isinstance(field, str):
            continue

        identity = (
            table.upper(),
            field.upper(),
        )

        available_fields.setdefault(
            identity, []
        ).append(key)

    prepared = []
    seen = set()

    for proposal in proposals:

        if not isinstance(proposal, dict):
            raise ValueError("Ugyldigt feltbindingsforslag.")

        required_keys = {
            "concept",
            "table",
            "field",
            "meaning",
            "confidence",
            "reason",
            "zero_is_missing",
            "unit",
            "scope",
            "knowledge_keys",
        }

        if set(proposal) != required_keys:
            raise ValueError(
                "Ugyldige felter i feltbindingsforslag."
            )

        concept = proposal["concept"]
        table = proposal["table"]
        field = proposal["field"]
        meaning = proposal["meaning"]
        confidence = proposal["confidence"]
        reason = proposal["reason"]
        zero_is_missing = proposal["zero_is_missing"]
        unit = proposal["unit"]
        scope = proposal["scope"]

        for value in (
            concept,
            table,
            field,
            meaning,
            reason,
            scope,
        ):

            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > 2000
            ):
                raise ValueError(
                    "Ugyldig feltbindingsbeskrivelse."
                )

        table = table.strip().upper()
        field = field.strip().upper()
        concept = concept.strip()

        identity = (table, field)

        if identity not in available_fields:
            continue

        if confidence not in (
            "confirmed",
            "supported",
            "likely",
            "uncertain",
            "unknown",
        ):
            raise ValueError(
                "Ugyldigt foreslået sikkerhedsniveau."
            )

        # Utilstrækkeligt underbyggede forslag
        # gemmes ikke som genanvendelige bindinger.

        if confidence in ("uncertain", "unknown"):
            continue

        if (
            zero_is_missing is not None
            and type(zero_is_missing) is not bool
        ):
            raise ValueError("Ugyldig nulregel.")

        if unit is not None and (
            not isinstance(unit, str)
            or not unit.strip()
            or len(unit) > 100
        ):
            raise ValueError("Ugyldig måleenhed.")

        requested_keys = proposal["knowledge_keys"]

        if (
            not isinstance(requested_keys, list)
            or len(requested_keys) > 30
            or any(
                not isinstance(key, str)
                for key in requested_keys
            )
        ):
            raise ValueError("Ugyldige evidensreferencer.")

        if any(
            key not in entries
            for key in requested_keys
        ):
            continue

        documentation_keys = sorted(
            available_fields[identity]
        )

        references = sorted(
            set(documentation_keys + requested_keys)
        )

        observations = []

        for item in investigation.get(
            "investigations", []
        ):

            observation = item.get("observation", {})

            if observation.get("source") != "c5":
                continue

            if observation.get("project_id") != project_id:
                continue

            if observation.get("table") != table:
                continue

            row_count = observation.get("row_count")

            if type(row_count) is not int or row_count <= 0:
                continue

            profiles = observation.get("profiles", {})

            if field not in profiles:
                continue

            profile = profiles[field]

            if profile.get("row_count") != row_count:
                continue

            blank_count = profile.get(
                "null_or_blank_count"
            )

            zero_count = profile.get("zero_count")

            if not all(
                type(value) is int and value >= 0
                for value in (
                    blank_count,
                    zero_count,
                )
            ):
                continue

            if blank_count + zero_count > row_count:
                continue

            comparisons = []

            for comparison in observation.get(
                "comparisons", []
            ):

                left = comparison.get("left_field")
                right = comparison.get("right_field")

                if field not in (left, right):
                    continue

                counts = comparison.get("counts", {})

                required_counts = (
                    "equal",
                    "different",
                    "both_zero",
                    "both_blank",
                    "left_blank_only",
                    "right_blank_only",
                    "left_zero_only",
                    "right_zero_only",
                )

                if not all(
                    type(counts.get(name)) is int
                    and counts[name] >= 0
                    for name in required_counts
                ):
                    continue

                if counts["both_zero"] > counts["equal"]:
                    continue

                observed_total = (
                    counts["equal"]
                    + counts["different"]
                    + counts["both_blank"]
                    + counts["left_blank_only"]
                    + counts["right_blank_only"]
                )

                if observed_total != row_count:
                    continue

                comparisons.append({
                    "left_field": left,
                    "right_field": right,
                    "equal_nonzero": (
                        counts["equal"]
                        - counts["both_zero"]
                    ),
                    "different": counts["different"],
                    "both_zero": counts["both_zero"],
                    "both_blank": counts["both_blank"],
                    "left_blank_only": (
                        counts["left_blank_only"]
                    ),
                    "right_blank_only": (
                        counts["right_blank_only"]
                    ),
                    "left_zero_only": (
                        counts["left_zero_only"]
                    ),
                    "right_zero_only": (
                        counts["right_zero_only"]
                    ),
                })

            observations.append({
                "project": project_id,
                "row_count": row_count,
                "null_or_blank_count": blank_count,
                "zero_count": zero_count,
                "comparisons": comparisons,
                "observation_scope": "single_project",
                "consistent_snapshot_verified": False,
            })

        # Denne første version kræver både
        # dokumentation og en faktisk dataobservation.

        if not observations:
            continue

        normalized_concept = unicodedata.normalize(
            "NFKC",
            concept.casefold(),
        )

        normalized_concept = " ".join(
            normalized_concept.split()
        )

        concept_hash = hashlib.sha256(
            normalized_concept.encode("utf-8")
        ).hexdigest()[:16]

        concept_slug = re.sub(
            r"[^a-z0-9]+",
            "_",
            normalized_concept,
        ).strip("_")[:60]

        if not concept_slug:
            concept_slug = "concept"

        knowledge_key = (
            "field_binding:v1:"
            + table
            + ":"
            + field
            + ":"
            + concept_slug
            + ":"
            + concept_hash
        )

        if len(knowledge_key) > 255:
            raise ValueError("Vidensnøglen er for lang.")

        if knowledge_key in seen:
            continue

        seen.add(knowledge_key)

        # AI må foreslå høj sikkerhed, men denne
        # funktion foretager ingen verificering.

        confidence_ceiling = "likely"

        description = (
            f"Foreløbig feltbinding: {concept} "
            f"findes sandsynligvis i {table}.{field}. "
            f"{meaning.strip()}"
        )

        definition = {
            "binding_version": 1,
            "concept": concept,
            "table": table,
            "field": field,
            "meaning": meaning.strip(),
            "unit": unit,
            "zero_is_missing": zero_is_missing,
            "proposed_scope": scope.strip(),
            "evidence_scope": "single_project",
            "proposed_confidence": confidence,
            "confidence_ceiling": confidence_ceiling,
            "reason": reason.strip(),
            "documentation_keys": documentation_keys,
            "knowledge_references": references,
            "observations": observations,
            "evidence_method": (
                "documented_field_and_observed_data"
            ),
            "semantic_meaning_verified": False,
            "business_meaning_verified": False,
        }

        prepared.append({
            "source_key": "c5",
            "knowledge_key": knowledge_key,
            "knowledge_type": "field_meaning",
            "description": description,
            "definition": definition,
            "actor": "python:binding_memory",
            "reason": (
                "AI-genereret feltbinding understøttet "
                "af dokumentation og dataobservationer"
            ),
            "intended_verification_status": "discovered",
            "saved": False,
        })

    return prepared

def prepare_field_observation_memory(
    investigation: dict[str, Any],
) -> list[dict[str, Any]]:
    """Forbered objektive feltsammenligninger til KnowledgeCatalog."""

    import hashlib
    import json
    import re
    from datetime import datetime, timezone

    if not isinstance(investigation, dict):
        raise ValueError("Ugyldig undersøgelse.")

    project_id = investigation.get("project_id")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    prepared = []
    seen = set()

    observed_at = datetime.now(timezone.utc).isoformat()

    for item in investigation.get("investigations", []):

        observation = item.get("observation", {})

        if observation.get("source") != "c5":
            continue

        if observation.get("project_id") != project_id:
            continue

        table = observation.get("table")
        row_count = observation.get("row_count")

        if not isinstance(table, str) or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            table,
        ):
            continue

        if type(row_count) is not int or row_count <= 0:
            continue

        profiles = observation.get("profiles", {})

        for comparison in observation.get("comparisons", []):

            left = comparison.get("left_field")
            right = comparison.get("right_field")

            if not all(
                isinstance(field, str)
                and re.fullmatch(
                    r"[A-Za-z_][A-Za-z0-9_]*",
                    field,
                )
                for field in (left, right)
            ):
                continue

            if left == right:
                continue

            if left not in profiles or right not in profiles:
                continue

            counts = comparison.get("counts", {})

            required_counts = (
                "equal",
                "different",
                "both_blank",
                "left_blank_only",
                "right_blank_only",
                "both_zero",
                "left_zero_only",
                "right_zero_only",
            )

            if not all(
                type(counts.get(name)) is int
                and counts[name] >= 0
                for name in required_counts
            ):
                continue

            total = (
                counts["equal"]
                + counts["different"]
                + counts["both_blank"]
                + counts["left_blank_only"]
                + counts["right_blank_only"]
            )

            if total != row_count:
                continue

            if counts["both_zero"] > counts["equal"]:
                continue

            if (
                counts["left_zero_only"]
                + counts["right_zero_only"]
                > counts["different"]
            ):
                continue

            if any(
                counts[name] > row_count
                for name in required_counts
            ):
                continue

            definition = {
                "observation_version": 1,
                "operation": "field_comparison",
                "project": project_id,
                "table": table,
                "left_field": left,
                "right_field": right,
                "row_count": row_count,
                "equal_nonzero": (
                    counts["equal"] - counts["both_zero"]
                ),
                "counts": {
                    name: counts[name]
                    for name in required_counts
                },
                "scope": "single_project",
                "semantic_meaning_verified": False,
                "consistent_snapshot_verified": False,
                "evidence_method": (
                    "compare_candidate_fields"
                ),
            }

            fingerprint = hashlib.sha256(
                json.dumps(
                    definition,
                    sort_keys=True,
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest()[:24]

            knowledge_key = (
                "field_observation:v1:"
                + fingerprint
            )

            if knowledge_key in seen:
                continue

            seen.add(knowledge_key)

            description = (
                f"Observeret feltsammenligning i {table} "
                f"på projekt {project_id}: "
                f"{left} og {right}. "
                f"{counts['equal']} ens værdier, "
                f"{counts['different']} forskellige værdier, "
                f"heraf {counts['both_zero']} fælles nuller "
                f"blandt de ens værdier. "
                f"Grundlag: {row_count} registreringer. "
                "Felternes faglige betydning er ikke bevist."
            )

            prepared.append({
                "source_key": "c5",
                "knowledge_key": knowledge_key,
                "knowledge_type": "observation",
                "description": description,
                "definition": definition,
                "actor": "python:field_observation",
                "reason": (
                    "Objektiv C5-feltsammenligning "
                    f"observeret {observed_at}"
                ),
                "intended_verification_status": "discovered",
                "saved": False,
            })

    return prepared

def prepare_business_statement_memory(
    statement: str,
    *,
    context: str | None = None,
    project_id: str | None = None,
) -> list[dict[str, Any]]:
    """Forbered en faglig brugerforklaring som selvstændig evidens.

    Brugerens formulering bevares uden AI-fortolkning.
    Forklaringen er ikke automatisk verificeret viden.
    """

    import hashlib
    import json

    if not isinstance(statement, str):
        raise ValueError("Forklaringen skal være tekst.")

    statement = statement.strip()

    if not statement or len(statement) > 4000:
        raise ValueError("Ugyldig faglig forklaring.")

    if context is not None:

        if not isinstance(context, str):
            raise ValueError("Konteksten skal være tekst.")

        context = context.strip()

        if not context or len(context) > 2000:
            raise ValueError("Ugyldig faglig kontekst.")

    if project_id is not None:

        if not isinstance(project_id, str):
            raise ValueError("Ugyldigt projektnummer.")

        project_id = project_id.strip().upper()

        if not project_id or len(project_id) > 50:
            raise ValueError("Ugyldigt projektnummer.")

    scope = (
        "single_project"
        if project_id is not None
        else "user_stated_business_context"
    )

    definition = {
        "statement_version": 1,
        "evidence_kind": "user_business_statement",
        "statement": statement,
        "context": context,
        "project": project_id,
        "scope": scope,
        "business_meaning_verified": False,
        "technical_binding_established": False,
    }

    fingerprint = hashlib.sha256(
        json.dumps(
            definition,
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()

    knowledge_key = (
        "business_statement:v1:"
        + fingerprint
    )

    description = (
        "Faglig brugerforklaring: "
        + statement
    )

    if context:
        description += f" Kontekst: {context}"

    return [{
        "source_key": "c5",
        "knowledge_key": knowledge_key,
        "knowledge_type": "business_concept",
        "description": description,
        "definition": definition,
        "actor": "python:business_statement",
        "reason": (
            "Faglig forklaring indsendt "
            "gennem dialogmekanismen"
        ),
        "intended_verification_status": "discovered",
        "saved": False,
    }]