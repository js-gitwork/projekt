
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
    *,
    binding_reviews: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Forbered fagligt vurderede feltbindinger.

    Genbruger eksisterende evidens fra KnowledgeCatalog.

    Accepterede feltbindinger gemmes som foreløbig viden,
    ikke som verificeret forretningslogik.

    Funktionen foretager ingen databaseændringer.
    """

    import hashlib
    import json
    import re
    import unicodedata

    from projektstyring.backend.roerbot_evidence_query import (
        create_binding_evidence_query,
        validate_evidence_query_snapshot,
    )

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

    project_id = project_id.strip().upper()

    entries = knowledge_index.get("entries")

    if not isinstance(entries, dict):
        raise ValueError("Vidensindeksets poster mangler.")

    # Uden en selvstændig læringsvurdering må
    # AI-genererede feltbindinger ikke gemmes.

    if binding_reviews is None:
        return []

    if not isinstance(binding_reviews, list):
        raise ValueError("Læringsvurderinger skal være en liste.")

    if len(binding_reviews) > 30:
        raise ValueError("For mange læringsvurderinger.")

    available_fields = {}

    for key, entry in entries.items():

        assessment = entry.get("source_assessment", {})
        definition = entry.get("definition", {})

        if (
            assessment.get("classification")
            != "documented_field_metadata"
        ):
            continue

        table = definition.get("table")
        field = definition.get("field")

        if not isinstance(table, str):
            continue

        if not isinstance(field, str):
            continue

        identity = (
            table.strip().upper(),
            field.strip().upper(),
        )

        available_fields.setdefault(
            identity, []
        ).append(key)

    prepared = []
    seen = set()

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

    def fingerprint(value):

        return hashlib.sha256(
            json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

    def applicable_to_project(definition):

        evidence_project = definition.get("project")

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

    for proposal in proposals:

        if not isinstance(proposal, dict):
            raise ValueError("Ugyldigt feltbindingsforslag.")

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
                or not key.strip()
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

        evidence_entries = {
            key: entries[key]
            for key in references
        }

        # Vurderingen skal vedrøre præcis dette
        # forslag, dette projekt og denne evidens.

        proposal_hash = fingerprint(proposal)
        evidence_hash = fingerprint(evidence_entries)

        matching_reviews = [
            review
            for review in binding_reviews
            if isinstance(review, dict)
            and review.get("project_id") == project_id
            and review.get("proposal_hash") == proposal_hash
            and review.get("evidence_hash") == evidence_hash
        ]

        if len(matching_reviews) != 1:
            continue

        review = matching_reviews[0]

        if review.get("test_only"):
            continue

        if review.get("decision") != "accept":
            continue

        if review.get("unsupported_claims") != []:
            continue

        review_reason = review.get("reason")
        limitations = review.get("limitations")
        reviewed_keys = review.get("knowledge_keys")

        if (
            not isinstance(review_reason, str)
            or not review_reason.strip()
            or len(review_reason) > 2000
        ):
            continue

        if (
            not isinstance(limitations, list)
            or len(limitations) > 20
            or any(
                not isinstance(value, str)
                or not value.strip()
                or len(value) > 1000
                for value in limitations
            )
        ):
            continue

        if (
            not isinstance(reviewed_keys, list)
            or not reviewed_keys
            or any(
                not isinstance(key, str)
                or key not in references
                for key in reviewed_keys
            )
        ):
            continue

        reviewed_keys = sorted(set(reviewed_keys))

        # Kvalitetskontrollen skal have anvendt
        # dokumentation for det konkrete felt.

        if not set(documentation_keys).intersection(
            reviewed_keys
        ):
            continue

        historical_observation_keys = []
        business_statement_keys = []
        implementation_evidence_keys = []
        verified_evidence_keys = []

        applicable = True

        for key in reviewed_keys:

            entry = entries[key]

            assessment = entry.get(
                "source_assessment", {}
            )

            definition = entry.get(
                "definition", {}
            )

            classification = assessment.get(
                "classification"
            )

            if not applicable_to_project(definition):

                applicable = False
                break

            if classification == "user_business_statement":

                business_statement_keys.append(key)

            elif (
                classification
                == "observed_field_comparison"
            ):

                if (
                    definition.get("table", "").upper()
                    != table
                ):
                    continue

                observed_fields = {
                    value.upper()
                    for value in (
                        definition.get("left_field"),
                        definition.get("right_field"),
                    )
                    if isinstance(value, str)
                }

                if field not in observed_fields:
                    continue

                row_count = definition.get("row_count")

                if (
                    type(row_count) is not int
                    or row_count <= 0
                ):
                    continue

                historical_observation_keys.append(key)

            elif classification == "implementation_evidence":

                evidence_table = definition.get(
                    "table", ""
                ).upper()

                evidence_field = definition.get(
                    "field", ""
                ).upper()

                if (
                    evidence_table == table
                    and evidence_field == field
                ):

                    implementation_evidence_keys.append(key)

            elif classification in (
                "business_verified",
                "technically_verified",
            ):

                verified_evidence_keys.append(key)

        if not applicable:
            continue

        # Dokumentation for det konkrete felt er
        # allerede kontrolleret ovenfor.
        #
        # Supplerende evidens kan have forskellige
        # former. Den faglige læringskontrol vurderer,
        # om evidensen faktisk understøtter forslaget.
        #
        # Der kræves ikke en bestemt kombination
        # af evidenstyper.

        if not any((
            business_statement_keys,
            historical_observation_keys,
            implementation_evidence_keys,
            verified_evidence_keys,
        )):
            continue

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

        # Projektet medtages i identiteten, så
        # projektafgrænsede bindinger ikke kolliderer
        # med bindinger fra andre projekter.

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

        # Rekonstruer forespoergslen uafhaengigt af AI.

        expected_query = create_binding_evidence_query(
            project_id=project_id,
            proposal=proposal,
            required_keys=references,
        )

        if expected_query["excluded_keys"] != [knowledge_key]:
            raise RuntimeError(
                "Feltbindingens identitet er inkonsistent."
            )

        if review.get("evidence_query") != expected_query:
            continue

        expected_fingerprint = review.get(
            "evidence_query_fingerprint"
        )

        if review.get("context_hash") != expected_fingerprint:
            continue

        try:

            snapshot = validate_evidence_query_snapshot(
                query=expected_query,
                expected_fingerprint=expected_fingerprint,
                knowledge_index=knowledge_index,
            )

        except (ValueError, KeyError, TypeError):
            continue

        if not snapshot["valid"]:
            continue

        if review.get("context_keys") != snapshot["evidence_keys"]:
            continue

        if knowledge_key in snapshot["evidence_keys"]:
            continue

        if knowledge_key in snapshot["guidance_keys"]:
            continue

        if len(knowledge_key) > 255:
            raise ValueError("Vidensnøglen er for lang.")

        if knowledge_key in seen:
            continue

        seen.add(knowledge_key)

        description = (
            f"Fagligt vurderet, foreløbig feltbinding: "
            f"{concept} findes sandsynligvis "
            f"i {table}.{field}. "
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
            "project": project_id,
            "scope": "single_project",
            "proposed_scope": scope.strip(),
            "evidence_scope": "single_project",
            "proposed_confidence": confidence,
            "confidence_ceiling": "likely",
            "reason": reason.strip(),
            "documentation_keys": documentation_keys,
            "knowledge_references": reviewed_keys,
            "evidence_input_keys": references,
            "business_statement_keys": (
                business_statement_keys
            ),
            "historical_observation_keys": (
                historical_observation_keys
            ),
            "implementation_evidence_keys": (
                implementation_evidence_keys
            ),
            "verified_evidence_keys": (
                verified_evidence_keys
            ),
            "evidence_method": (
                "reviewed_catalog_evidence"
            ),
            "proposal_fingerprint": proposal_hash,
            "evidence_fingerprint": evidence_hash,
            "evidence_query": expected_query,
            "evidence_query_fingerprint": expected_fingerprint,
            "context_fingerprint": review.get(
                "context_hash"
            ),
            "context_keys": review.get(
                "context_keys"
            ),
            "learning_assessment": {
                "decision": "accept",
                "reason": review_reason,
                "limitations": limitations,
            },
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
                "Fagligt vurderet feltbinding baseret "
                "på genanvendelig katalogevidens"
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