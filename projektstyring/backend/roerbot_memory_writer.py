
"""Sikker lagring af Rørbots observerede C5-relationer.

Bruger eksisterende KnowledgeService og PostgreSQL.

Regler:
- Dry-run er standard.
- Kun strukturerede relationsobservationer accepteres.
- Eksisterende identiske poster genbruges.
- Eksisterende afvigende poster overskrives aldrig.
- Verificeringsstatus ændres ikke automatisk.
- Actor og kilde bestemmes af Python, ikke Mistral.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.database.connection import SessionLocal
from projektstyring.backend.knowledge_service import KnowledgeService
from projektstyring.backend.roerbot_investigation_memory import (
    prepare_investigation_memory,
    prepare_distribution_method,
    prepare_field_binding_memory,
    prepare_field_observation_memory,
    prepare_business_statement_memory,
)
def store_investigation_memory(
    investigation: dict[str, Any],
    *,
    dry_run: bool = True,
    method_result: dict[str, Any] | None = None,
    binding_proposals: list[dict[str, Any]] | None = None,
    binding_reviews: list[dict[str, Any]] | None = None,
    business_statement: str | None = None,
    business_context: str | None = None,
    business_project_id: str | None = None,
) -> dict[str, Any]:
    """Kontrollér eller gem observationer, metoder og feltbindinger."""

    if type(dry_run) is not bool:
        raise ValueError("dry_run skal være true eller false.")

    prepared = prepare_investigation_memory(investigation)

    prepared.extend(
        prepare_field_observation_memory(investigation)
    )

    if method_result is not None:

        if method_result.get("project_id") != investigation.get(
            "project_id"
        ):
            raise ValueError("Metoden vedrører et andet projekt.")

        prepared.extend(
            prepare_distribution_method(method_result)
        )

    if binding_proposals is not None:

        from projektstyring.backend.roerbot_knowledge_search import (
            build_knowledge_index,
        )

        knowledge_index = build_knowledge_index()

        prepared.extend(
            prepare_field_binding_memory(
                proposals=binding_proposals,
                investigation=investigation,
                knowledge_index=knowledge_index,
                binding_reviews=binding_reviews,
            )
        )

    if business_statement is not None:

        if (
            business_project_id is not None
            and business_project_id.strip().upper()
            != investigation["project_id"].strip().upper()
        ):
            raise ValueError(
                "Brugerforklaringen vedrører et andet projekt."
            )

        prepared.extend(
            prepare_business_statement_memory(
                statement=business_statement,
                context=business_context,
                project_id=business_project_id,
            )
        )

    results = []

    with SessionLocal() as session:
        service = KnowledgeService(session)

        for item in prepared:
            source_key = "c5"
            knowledge_key = item["knowledge_key"]

            source = service.repository.get_source(source_key)

            if source is None:
                raise ValueError(
                    "C5-kilden er ikke registreret i KnowledgeCatalog."
                )

            existing = service.repository.get_entry(
                source_id=source.id,
                knowledge_key=knowledge_key,
            )

            if existing is not None:
                identical = (
                    existing.knowledge_type == item["knowledge_type"]
                    and existing.description == item["description"]
                    and existing.definition == item["definition"]
                    and existing.verification_status != "deprecated"
                    and existing.schema_fingerprint
                    == source.schema_fingerprint
                )

                results.append({
                    "knowledge_key": knowledge_key,
                    "action": (
                        "unchanged" if identical else "conflict"
                    ),
                    "saved": False,
                    "verification_status": (
                        existing.verification_status
                    ),
                })

                continue

            if dry_run:
                results.append({
                    "knowledge_key": knowledge_key,
                    "action": "would_create",
                    "saved": False,
                    "verification_status": "discovered",
                })
                continue

            entry = service.remember(
                source_key=source_key,
                knowledge_key=knowledge_key,
                knowledge_type=item["knowledge_type"],
                description=item["description"],
                definition=item["definition"],
                actor=item["actor"],
                reason=item["reason"],
            )

            results.append({
                "knowledge_key": entry.knowledge_key,
                "action": "created",
                "saved": True,
                "verification_status": entry.verification_status,
            })

        if dry_run:
            session.rollback()
        else:
            session.commit()

    return {
        "project_id": investigation["project_id"],
        "dry_run": dry_run,
        "prepared_count": len(prepared),
        "created_count": sum(
            item["action"] == "created"
            for item in results
        ),
        "unchanged_count": sum(
            item["action"] == "unchanged"
            for item in results
        ),
        "conflict_count": sum(
            item["action"] == "conflict"
            for item in results
        ),
        "entries": results,
    }

def refresh_reviewed_field_bindings(
    *,
    project_id: str,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Forny evidensgrundlaget for vurderede feltbindinger.

    Foretager en samlet faglig læringsvurdering.
    Bevarer KnowledgeServices revisionshistorik.

    Ændrer aldrig verificerede vidensposter.
    """

    from copy import deepcopy

    from projektstyring.backend.roerbot_knowledge_search import (
        build_knowledge_index,
        validate_reviewed_binding,
    )

    from projektstyring.backend.roerbot_learning_review import (
        review_field_binding_proposals,
    )

    if type(dry_run) is not bool:
        raise ValueError("Ugyldig dry_run.")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    project_id = project_id.strip().upper()

    index = build_knowledge_index()

    proposals = []
    originals = {}

    for key, entry in index["entries"].items():

        assessment = entry["source_assessment"]
        definition = entry["definition"]

        if (
            assessment["classification"]
            != "reviewed_field_binding"
        ):
            continue

        if entry["verification_status"] != "discovered":
            continue

        if definition.get("project") != project_id:
            continue

        validation = validate_reviewed_binding(
            knowledge_key=key,
            project_id=project_id,
            knowledge_index=index,
        )

        if (
            validation["valid"]
            and not validation["requires_review"]
        ):
            continue

        evidence_keys = sorted(
            set(
                validation["checked_evidence_keys"]
                or definition["knowledge_references"]
            )
        )

        if not evidence_keys:
            raise ValueError(
                "Evidensgrundlaget mangler: " + key
            )

        proposals.append({
            "concept": definition["concept"],
            "table": definition["table"],
            "field": definition["field"],
            "meaning": definition["meaning"],
            "confidence": "likely",
            "reason": definition["reason"],
            "zero_is_missing": definition[
                "zero_is_missing"
            ],
            "unit": definition["unit"],
            "scope": definition["proposed_scope"],
            "knowledge_keys": evidence_keys,
        })

        originals[key] = entry

    if not proposals:
        return {
            "project_id": project_id,
            "dry_run": dry_run,
            "reviewed_count": 0,
            "revised_count": 0,
            "entries": [],
        }

    reviews = review_field_binding_proposals(
        project_id=project_id,
        proposals=proposals,
    )

    fresh_index = build_knowledge_index()

    prepared = prepare_field_binding_memory(
        proposals=proposals,
        investigation={
            "project_id": project_id,
        },
        knowledge_index=fresh_index,
        binding_reviews=reviews,
    )

    prepared_keys = {
        item["knowledge_key"]
        for item in prepared
    }

    if prepared_keys != set(originals):

        return {
            "project_id": project_id,
            "dry_run": dry_run,
            "reviewed_count": len(reviews),
            "revised_count": 0,
            "status": "revision_not_accepted",
            "reviews": reviews,
            "entries": [],
        }

    # Kontroller de nye definitioner inden lagring.

    candidate_index = deepcopy(fresh_index)

    for item in prepared:

        key = item["knowledge_key"]

        candidate_index["entries"][key][
            "definition"
        ] = item["definition"]

        candidate_index["entries"][key][
            "description"
        ] = item["description"]

    for item in prepared:

        validation = validate_reviewed_binding(
            knowledge_key=item["knowledge_key"],
            project_id=project_id,
            knowledge_index=candidate_index,
        )

        if (
            not validation["valid"]
            or validation["requires_review"]
        ):

            raise ValueError(
                "Det nye evidensgrundlag er ugyldigt: "
                + repr(validation)
            )

    results = []

    with SessionLocal() as session:

        service = KnowledgeService(session)

        source = service.repository.get_source("c5")

        if source is None:
            raise ValueError("C5-kilden mangler.")

        for item in prepared:

            key = item["knowledge_key"]

            existing = service.repository.get_entry(
                source_id=source.id,
                knowledge_key=key,
            )

            if existing is None:
                raise ValueError(
                    "Feltbindingen findes ikke længere."
                )

            if existing.verification_status != "discovered":
                raise ValueError(
                    "Feltbindingens status er ændret."
                )

            if (
                existing.schema_fingerprint
                != source.schema_fingerprint
            ):
                raise ValueError(
                    "Feltbindingens skema er ændret."
                )

            if (
                existing.definition
                != originals[key]["definition"]
                or existing.description
                != originals[key]["description"]
                or existing.knowledge_type
                != item["knowledge_type"]
            ):
                raise ValueError(
                    "Feltbindingen er ændret under revision."
                )

        for item in prepared:

            key = item["knowledge_key"]

            if dry_run:

                results.append({
                    "knowledge_key": key,
                    "action": "would_revise",
                    "saved": False,
                    "verification_status": "discovered",
                })

                continue

            entry = service.remember(
                source_key="c5",
                knowledge_key=key,
                knowledge_type=item["knowledge_type"],
                description=item["description"],
                definition=item["definition"],
                actor="python:binding_memory",
                reason=(
                    "Fornyet faglig vurdering og "
                    "opdateret evidensgrundlag"
                ),
            )

            if entry.verification_status != "discovered":
                raise ValueError(
                    "Uventet ændring af verificeringsstatus."
                )

            results.append({
                "knowledge_key": key,
                "action": "revised",
                "saved": True,
                "verification_status": (
                    entry.verification_status
                ),
            })

        if dry_run:
            session.rollback()
        else:
            session.commit()

    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "reviewed_count": len(reviews),
        "revised_count": sum(
            item["action"] == "revised"
            for item in results
        ),
        "status": "completed",
        "entries": results,
    }