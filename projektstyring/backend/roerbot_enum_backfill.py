
"""Gem observerede C5-kodebetegnelser i KnowledgeCatalog.

Ingen kodebetydning erklæres verificeret.
Eksisterende vidensposter overskrives aldrig.
Dry-run er standard.

En ændret måling får en ny indholdsbaseret nøgle,
så tidligere målinger bevares.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from projektstyring.backend.database.connection import SessionLocal
from projektstyring.backend.knowledge_service import KnowledgeService


def backfill_enum_observations(
    investigation: dict[str, Any],
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Forbered eller gem observerede kodebetegnelser."""

    if type(dry_run) is not bool:
        raise ValueError("dry_run skal være boolesk.")

    if not isinstance(investigation, dict):
        raise ValueError("Ugyldig undersøgelse.")

    # Første version accepterer kun vores undersøgte kilde.
    if (
        investigation.get("table") != "ETPROKONTROL"
        or investigation.get("field") != "INSTEJER"
        or investigation.get("tablefile") != 533
        or investigation.get("scope") != "cross_project"
        or investigation.get("authoritative_mapping") is not False
        or investigation.get("saved") is not False
    ):
        raise ValueError(
            "Undersøgelsen har ukendt kilde eller status."
        )

    candidates = investigation.get("candidates")

    if not isinstance(candidates, list):
        raise ValueError("Kandidater mangler.")

    if len(candidates) != investigation.get("candidate_count"):
        raise ValueError("Kandidatantallet stemmer ikke.")

    if not candidates:
        return {
            "dry_run": dry_run,
            "prepared_count": 0,
            "created_count": 0,
            "unchanged_count": 0,
            "conflict_count": 0,
            "entries": [],
        }

    prepared = []
    seen_codes = set()

    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("Ugyldig kandidat.")

        code = candidate.get("code")
        label = candidate.get("suggested_label")
        count = candidate.get("supporting_records")
        total = candidate.get("historical_records")
        others = candidate.get("other_observed_labels")

        if not isinstance(code, str) or not code.isdigit():
            raise ValueError("Ugyldig kode.")

        if code in seen_codes:
            raise ValueError("Dubleret kode.")

        seen_codes.add(code)

        if not isinstance(label, str) or not label.strip():
            raise ValueError("Ugyldig tekstbetegnelse.")

        if (
            type(count) is not int
            or type(total) is not int
            or not 1 <= count <= total
        ):
            raise ValueError("Ugyldige målinger.")

        if not isinstance(others, list):
            raise ValueError("Afvigelser skal være en liste.")

        if candidate.get("verified") is not False:
            raise ValueError(
                "Denne import accepterer kun observationer."
            )

        cleaned_others = []
        observed_total = count
        observed_labels = {label}

        for other in others:
            if not isinstance(other, dict):
                raise ValueError("Ugyldig afvigelse.")

            other_label = other.get("label")
            other_count = other.get("records")

            if (
                not isinstance(other_label, str)
                or not other_label.strip()
                or other_label in observed_labels
                or type(other_count) is not int
                or other_count < 1
            ):
                raise ValueError("Ugyldig afvigende måling.")

            observed_labels.add(other_label)
            observed_total += other_count

            cleaned_others.append({
                "label": other_label,
                "records": other_count,
            })

        if observed_total != total:
            raise ValueError(
                "Antal observationer stemmer ikke."
            )

        definition = {
            "table": "ETPROKONTROL",
            "field": "INSTEJER",
            "tablefile": 533,
            "code": code,
            "suggested_label": label,
            "supporting_records": count,
            "historical_records": total,
            "other_observed_labels": cleaned_others,
            "scope": "cross_project",
            "dataset_scope": "configured_C5_DATASET",
            "evidence_method": (
                "latest_ETLOG_label_joined_to_current_code"
            ),
            "authoritative_mapping": False,
            "business_meaning_verified": False,
        }

        serialized = json.dumps(
            definition,
            sort_keys=True,
            ensure_ascii=False,
        )

        digest = hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()

        knowledge_key = (
            "enum_observation:"
            "ETPROKONTROL:INSTEJER:"
            + code
            + ":"
            + digest[:24]
        )

        description = (
            "C5-historikobservation: INSTEJER kode "
            + code
            + " har senest logget betegnelsen "
            + label
            + " på "
            + str(count)
            + " af "
            + str(total)
            + " poster. Ikke autoritativ."
        )

        prepared.append({
            "knowledge_key": knowledge_key,
            "description": description,
            "definition": definition,
        })

    results = []

    with SessionLocal() as session:
        service = KnowledgeService(session)
        source = service.repository.get_source("c5")

        if source is None:
            raise ValueError(
                "C5-kilden mangler i KnowledgeCatalog."
            )

        for item in prepared:
            key = item["knowledge_key"]

            existing = service.repository.get_entry(
                source_id=source.id,
                knowledge_key=key,
            )

            if existing is not None:
                identical = (
                    existing.knowledge_type == "observation"
                    and existing.description == item["description"]
                    and existing.definition == item["definition"]
                    and existing.verification_status != "deprecated"
                )

                results.append({
                    "knowledge_key": key,
                    "action": (
                        "unchanged" if identical else "conflict"
                    ),
                })
                continue

            if dry_run:
                results.append({
                    "knowledge_key": key,
                    "action": "would_create",
                })
                continue

            service.remember(
                source_key="c5",
                knowledge_key=key,
                knowledge_type="observation",
                description=item["description"],
                definition=item["definition"],
                actor="python:enum_backfill",
                reason=(
                    "Tværgående, observeret C5-kodehistorik"
                ),
            )

            results.append({
                "knowledge_key": key,
                "action": "created",
            })

        if dry_run:
            session.rollback()
        else:
            session.commit()

    return {
        "dry_run": dry_run,
        "prepared_count": len(prepared),
        "created_count": sum(
            x["action"] == "created" for x in results
        ),
        "unchanged_count": sum(
            x["action"] == "unchanged" for x in results
        ),
        "conflict_count": sum(
            x["action"] == "conflict" for x in results
        ),
        "entries": results,
    }
