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

    if (
        entry.knowledge_type == "calculation_method"
        and entry.knowledge_key.startswith(
            "analysis_method:v1:"
        )
    ):

        return {
            "classification": "stored_analysis_method",
            "priority": 0,
            "evidence_scope": definition.get("scope"),
            "project": definition.get("project"),
            "supports": [
                "reusable_analysis_execution",
            ],
            "does_not_establish": [
                "verified_business_meaning",
                "physical_field_binding",
                "universal_validity",
                "current_data_state",
            ],
            "note": (
                "Genanvendelig analysemetode. "
                "Er ikke selvstaendig faglig evidens."
            ),
        }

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
            "implementation_evidence:v1:"
        )
        and definition.get("implementation_version") == 1
        and definition.get("evidence_kind")
        == "implementation_evidence"
        and definition.get("scope") == "single_project"
        and isinstance(definition.get("project"), str)
        and definition["project"].strip()
        and isinstance(definition.get("table"), str)
        and definition["table"].strip()
        and isinstance(definition.get("field"), str)
        and definition["field"].strip()
        and isinstance(definition.get("meaning"), str)
        and definition["meaning"].strip()
        and isinstance(definition.get("source_files"), list)
        and definition["source_files"]
        and isinstance(definition.get("limitations"), list)
        and definition["limitations"]
    ):

        return {
            "classification": "implementation_evidence",
            "priority": 65,
            "evidence_scope": definition.get("scope"),
            "project": definition.get("project"),
            "supports": [
                "existing_application_field_usage",
                "candidate_business_meaning",
                "implemented_registration_interpretation",
            ],
            "does_not_establish": [
                "verified_business_meaning",
                "universal_validity",
                "current_data_state",
                "authenticated_source_provenance",
            ],
            "note": (
                "Evidens om eksisterende domænekode. "
                "Beskriver implementeret feltanvendelse, "
                "men beviser ikke alene faglig korrekthed."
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
        and definition.get("evidence_method")
        == "reviewed_catalog_evidence"
        and definition.get(
            "learning_assessment", {}
        ).get("decision") == "accept"
        and definition.get("confidence_ceiling")
        == "likely"
        and definition.get("scope")
        == "single_project"
        and isinstance(
            definition.get("project"), str
        )
        and definition.get("project").strip()
        and definition.get("knowledge_references")
        and definition.get("proposal_fingerprint")
        and definition.get("evidence_fingerprint")
    ):

        return {
            "classification": "reviewed_field_binding",
            "priority": 75,
            "evidence_scope": "single_project",
            "project": definition["project"],
            "confidence_ceiling": "likely",
            "supports": [
                "previously_reviewed_field_selection",
                "provisional_business_meaning",
                "reusable_query_planning",
            ],
            "does_not_establish": [
                "verified_business_meaning",
                "universal_validity",
                "current_data_state",
                "technical_write_target",
            ],
            "note": (
                "Tidligere fagligt vurderet feltbinding. "
                "Kan genbruges inden for sit "
                "anvendelsesområde, hvis evidensgrundlaget "
                "fortsat er gyldigt. "
                "Bindingen er ikke formelt verificeret."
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

def validate_reviewed_binding(
    *,
    knowledge_key: str,
    project_id: str,
    knowledge_index: dict[str, Any],
) -> dict[str, Any]:
    """Kontroller en tidligere vurderet feltbindings evidens.

    Kontrollen foretager ingen AI-kald, ingen C5-opslag
    og ingen permanente databaseændringer.

    Et gyldigt fingeraftryk dokumenterer uændret
    evidensgrundlag, ikke verificeret faglig betydning.
    """

    import hashlib

    if not isinstance(knowledge_key, str) or not knowledge_key.strip():
        raise ValueError("Vidensnøgle mangler.")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    project_id = project_id.strip().upper()

    if not isinstance(knowledge_index, dict):
        raise ValueError("Ugyldigt vidensindeks.")

    entries = knowledge_index.get("entries")

    if not isinstance(entries, dict):
        raise ValueError("Vidensindeksets poster mangler.")

    result = {
        "knowledge_key": knowledge_key,
        "project_id": project_id,
        "valid": False,
        "evidence_integrity_valid": False,
        "context_integrity_verified": False,
        "legacy_reconstructed": False,
        "requires_review": True,
        "checked_evidence_keys": [],
        "missing_evidence_keys": [],
        "issues": [],
        "business_meaning_verified": False,
    }

    def fail(reason):

        result["issues"].append(reason)

        return result

    def fingerprint(value):

        return hashlib.sha256(
            json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

    def applicable(entry):

        definition = entry.get("definition", {})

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

    entry = entries.get(knowledge_key)

    if entry is None:
        return fail("binding_not_found_in_active_catalog")

    assessment = entry.get("source_assessment", {})
    definition = entry.get("definition", {})

    if (
        assessment.get("classification")
        != "reviewed_field_binding"
    ):
        return fail("binding_not_previously_reviewed")

    if entry.get("verification_status") != "discovered":
        return fail("unexpected_verification_status")

    if definition.get("scope") != "single_project":
        return fail("unsupported_binding_scope")

    if not applicable(entry):
        return fail("binding_outside_project_scope")

    if definition.get("confidence_ceiling") != "likely":
        return fail("unexpected_confidence_ceiling")

    table = definition.get("table")
    field = definition.get("field")

    if not all(
        isinstance(value, str) and value.strip()
        for value in (table, field)
    ):
        return fail("invalid_field_identity")

    table = table.strip().upper()
    field = field.strip().upper()

    stored_fingerprint = definition.get(
        "evidence_fingerprint"
    )

    if (
        not isinstance(stored_fingerprint, str)
        or not re.fullmatch(
            r"[0-9a-f]{64}",
            stored_fingerprint,
        )
    ):
        return fail("invalid_evidence_fingerprint")

    reviewed_keys = definition.get(
        "knowledge_references"
    )

    documentation_keys = definition.get(
        "documentation_keys"
    )

    for keys in (
        reviewed_keys,
        documentation_keys,
    ):

        if (
            not isinstance(keys, list)
            or not keys
            or any(
                not isinstance(key, str)
                or not key.strip()
                for key in keys
            )
        ):
            return fail("invalid_evidence_references")

    required_keys = set(
        reviewed_keys + documentation_keys
    )

    missing_keys = sorted(
        required_keys.difference(entries)
    )

    if missing_keys:

        result["missing_evidence_keys"] = missing_keys

        return fail("referenced_evidence_missing")

    # Kontroller dokumentationen for det
    # konkrete fysiske felt.

    for key in documentation_keys:

        documentation = entries[key]

        doc_assessment = documentation.get(
            "source_assessment", {}
        )

        doc_definition = documentation.get(
            "definition", {}
        )

        if (
            doc_assessment.get("classification")
            != "documented_field_metadata"
        ):
            return fail("field_documentation_changed")

        if (
            str(
                doc_definition.get("table", "")
            ).strip().upper()
            != table
        ):
            return fail("documentation_table_mismatch")

        if (
            str(
                doc_definition.get("field", "")
            ).strip().upper()
            != field
        ):
            return fail("documentation_field_mismatch")

    evidence_input_keys = definition.get(
        "evidence_input_keys"
    )

    if evidence_input_keys is None:

        # Ældre feltbindinger gemte ikke hele
        # listen over vurderingens evidensgrundlag.
        #
        # Forsøg at rekonstruere grundlaget.
        # Rekonstruktionen accepteres udelukkende,
        # hvis det oprindelige SHA-256-fingeraftryk
        # kan genskabes præcist.

        reconstructed_keys = set(required_keys)

        for key, candidate in entries.items():

            if not applicable(candidate):
                continue

            classification = candidate.get(
                "source_assessment", {}
            ).get("classification")

            candidate_definition = candidate.get(
                "definition", {}
            )

            if classification == "user_business_statement":

                reconstructed_keys.add(key)

            elif (
                classification
                == "observed_field_comparison"
            ):

                if (
                    str(
                        candidate_definition.get(
                            "table", ""
                        )
                    ).strip().upper()
                    == table
                ):
                    reconstructed_keys.add(key)

        evidence_input_keys = sorted(
            reconstructed_keys
        )

        result["legacy_reconstructed"] = True

    if (
        not isinstance(evidence_input_keys, list)
        or not evidence_input_keys
        or any(
            not isinstance(key, str)
            or not key.strip()
            for key in evidence_input_keys
        )
    ):
        return fail("invalid_evidence_input_keys")

    input_keys = set(evidence_input_keys)

    if not required_keys.issubset(input_keys):
        return fail("incomplete_evidence_input_keys")

    if knowledge_key in input_keys:
        return fail("self_referencing_binding")

    missing_keys = sorted(
        input_keys.difference(entries)
    )

    if missing_keys:

        result["missing_evidence_keys"] = missing_keys

        return fail("original_evidence_missing")

    evidence_entries = {}

    for key in sorted(input_keys):

        candidate = entries[key]

        if not applicable(candidate):
            return fail("evidence_outside_project_scope")

        evidence_entries[key] = candidate

    result["checked_evidence_keys"] = sorted(
        evidence_entries
    )

    calculated_fingerprint = fingerprint(
        evidence_entries
    )

    if calculated_fingerprint != stored_fingerprint:
        return fail("evidence_fingerprint_mismatch")

    result["evidence_integrity_valid"] = True
    result["valid"] = True

    # Nye bindinger anvender den gemte evidensforespoergsel.
    # Den direkte evidenskontrol ovenfor er stadig obligatorisk.

    if (
        "evidence_query" in definition
        or "evidence_query_fingerprint" in definition
    ):

        from projektstyring.backend.roerbot_evidence_query import (
            create_evidence_query,
            validate_evidence_query_snapshot,
        )

        try:

            query = create_evidence_query(
                project_id=project_id,
                concepts=[definition["concept"]],
                fields=[f"{table}.{field}"],
                required_keys=sorted(input_keys),
                excluded_keys=[knowledge_key],
            )

            if definition.get("evidence_query") != query:

                return fail(
                    "stored_evidence_query_mismatch"
                )

            snapshot = validate_evidence_query_snapshot(
                query=query,
                expected_fingerprint=definition.get(
                    "evidence_query_fingerprint"
                ),
                knowledge_index=knowledge_index,
            )

        except (ValueError, KeyError, TypeError):

            return fail(
                "invalid_stored_evidence_query"
            )

        result["context_mode"] = (
            "targeted_evidence_query"
        )

        result["evidence_query_validation"] = (
            snapshot
        )

        result["issues"].extend(
            snapshot["issues"]
        )

        result["context_integrity_verified"] = (
            snapshot["valid"]
        )

        result["requires_review"] = (
            not snapshot["valid"]
        )

        return result

    result["context_mode"] = "legacy_full_context"

    stored_context_hash = definition.get(
        "context_fingerprint"
    )

    stored_context_keys = definition.get(
        "context_keys"
    )

    if (
        not isinstance(stored_context_hash, str)
        or not re.fullmatch(
            r"[0-9a-f]{64}",
            stored_context_hash,
        )
        or not isinstance(stored_context_keys, list)
    ):

        result["issues"].append(
            "context_baseline_missing"
        )

        return result

    context_entries = []

    for candidate in entries.values():

        if not applicable(candidate):
            continue

        classification = candidate.get(
            "source_assessment", {}
        ).get("classification")

        if classification in (
            "user_business_statement",
            "observed_field_comparison",
            "implementation_evidence",
            "documented_field_metadata",
            "business_verified",
            "technically_verified",
        ):

            context_entries.append(candidate)

    context_entries.sort(
        key=lambda item: item["knowledge_key"]
    )

    current_context_keys = [
        item["knowledge_key"]
        for item in context_entries
    ]

    result["new_context_keys"] = sorted(
        set(current_context_keys)
        - set(stored_context_keys)
    )

    result["removed_context_keys"] = sorted(
        set(stored_context_keys)
        - set(current_context_keys)
    )

    current_context_hash = fingerprint(
        context_entries
    )

    if current_context_hash != stored_context_hash:

        result["issues"].append(
            "context_fingerprint_changed"
        )

        return result

    if current_context_keys != stored_context_keys:

        result["issues"].append(
            "context_keys_changed"
        )

        return result

    result["context_integrity_verified"] = True
    result["requires_review"] = False

    return result