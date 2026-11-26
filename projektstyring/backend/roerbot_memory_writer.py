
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
)


def store_investigation_memory(
    investigation: dict[str, Any],
    *,
    dry_run: bool = True,
    method_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Kontrollér eller gem nye relationsobservationer."""

    if type(dry_run) is not bool:
        raise ValueError("dry_run skal være true eller false.")

    prepared = prepare_investigation_memory(investigation)

    if method_result is not None:

        if method_result.get("project_id") != investigation.get(
            "project_id"
        ):
            raise ValueError("Metoden vedrører et andet projekt.")

        prepared.extend(
            prepare_distribution_method(method_result)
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
