
"""Planbaseret C5-undersøgelsesmotor med permanent hukommelse.

Arbejdsproces:
1. Udarbejd dataplan med Mistral.
2. Find mulige C5-datakilder og eksisterende viden.
3. Indsaml kategorikandidater.
4. Vurder kandidaterne med Mistral.
5. Kontrollér datagrundlagets omfang.
6. Undersøg mulige tabelrelationer.
7. Gem dokumenterede observationer i KnowledgeCatalog.

Sikkerhed:
- C5 anvendes udelukkende til læsning.
- AI-kandidatvalg gemmes ikke som verificeret viden.
- Kun fuldt matchede, entydige relationer gemmes.
- Eksisterende afvigende vidensposter overskrives ikke.
- Hukommelsesfejl afbryder ikke en afsluttet undersøgelse.
"""

from __future__ import annotations

from typing import Any

from projektstyring.backend.roerbot_query_planner import (
    create_query_plan,
)
from projektstyring.backend.roerbot_source_resolver import (
    resolve_plan_sources,
)
from projektstyring.backend.roerbot_candidate_evidence import (
    collect_candidate_evidence,
)
from projektstyring.backend.roerbot_candidate_evaluator import (
    evaluate_candidates,
)
from projektstyring.backend.roerbot_scope_review import (
    review_candidate_scope,
)
from projektstyring.backend.roerbot_c5_discovery import (
    describe_table,
)
from projektstyring.backend.roerbot_relation_candidates import (
    discover_relation_candidates,
)
from projektstyring.backend.roerbot_relation_checker import (
    check_relation_candidates,
)
from projektstyring.backend.roerbot_memory_writer import (
    store_investigation_memory,
)


def _save_observations(
    project_id: str,
    relations: list[dict[str, Any]],
    *,
    save_memory: bool,
) -> dict[str, Any]:
    """Gem sikre observationer uden at påvirke undersøgelsen."""

    if not save_memory:
        return {
            "status": "disabled",
            "created_count": 0,
            "unchanged_count": 0,
            "conflict_count": 0,
            "entries": [],
        }

    if not relations:
        return {
            "status": "no_observations",
            "created_count": 0,
            "unchanged_count": 0,
            "conflict_count": 0,
            "entries": [],
        }

    try:
        result = store_investigation_memory(
            {
                "project_id": project_id,
                "relations": relations,
            },
            dry_run=False,
        )

        return {
            "status": (
                "conflicts_detected"
                if result["conflict_count"] > 0
                else "saved"
            ),
            "created_count": result["created_count"],
            "unchanged_count": result["unchanged_count"],
            "conflict_count": result["conflict_count"],
            "entries": result["entries"],
        }

    except Exception as exc:
        # Hukommelsen er sekundær.
        # En gennemført C5-undersøgelse skal stadig kunne
        # returnere sit resultat.
        return {
            "status": "memory_error",
            "created_count": 0,
            "unchanged_count": 0,
            "conflict_count": 0,
            "entries": [],
            "error_type": type(exc).__name__,
            "error": str(exc),
        }


def investigate(
    question: str,
    *,
    project_id: str,
    max_tables: int = 5,
    save_memory: bool = True,
) -> dict[str, Any]:
    """Undersøg C5 og gem sikre observationsresultater."""

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Spørgsmålet mangler.")

    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("Projektidentifikator mangler.")

    if type(max_tables) is not int or not 1 <= max_tables <= 5:
        raise ValueError("max_tables skal være mellem 1 og 5.")

    if type(save_memory) is not bool:
        raise ValueError("save_memory skal være en boolesk værdi.")

    # 1. Udarbejd dataplan.
    plan = create_query_plan(
        question,
        project_id=project_id,
    )

    # 2. Find mulige kilder og eksisterende viden.
    resolution = resolve_plan_sources(plan)

    # 3. Indsaml observerede kategorifelter.
    evidence = collect_candidate_evidence(
        resolution,
        max_tables=max_tables,
    )

    if not evidence["candidates"]:
        return {
            "project_id": project_id,
            "goal": plan.goal,
            "status": "needs_more_evidence",
            "required_data": list(plan.required_data),
            "ambiguities": list(plan.ambiguities),
            "candidate_count": 0,
            "decision": None,
            "scope": None,
            "relations": [],
            "observed_relations": [],
            "relations_examined": 0,
            "ready_to_execute": False,
            "reason": "Ingen kategorikandidater blev fundet.",
            "memory": {
                "status": "no_observations",
                "created_count": 0,
                "unchanged_count": 0,
                "conflict_count": 0,
                "entries": [],
            },
        }

    # 4. Mistral vurderer kategorikandidaterne.
    decision = evaluate_candidates(evidence)

    # 5. Kontrollér datagrundlagets omfang.
    scope = review_candidate_scope(
        evidence,
        decision,
    )

    # 6. Undersøg mulige tabelrelationer.
    table_names = list(
        dict.fromkeys(
            item["table"]
            for item in evidence["candidates"]
        )
    )

    metadata = {
        table: describe_table(table=table)
        for table in table_names
    }

    relation_candidates = discover_relation_candidates(
        metadata
    )

    relation_candidates = relation_candidates[:20]

    relations = check_relation_candidates(
        relation_candidates,
        project_id=project_id,
        page_size=100,
        max_rows_per_table=500,
    )

    # Gem kun observerede relationer med:
    # - Mindst én reference
    # - 100 % match
    # - Entydige målnøgler
    #
    # Dette dokumenterer kun den tekniske observation
    # inden for det aktuelle projekt.
    observed_relations = [
        item
        for item in relations
        if (
            item["nonnull_references"] > 0
            and item["matched_references"]
            == item["nonnull_references"]
            and item["missing_references"] == 0
            and item["duplicate_target_key_values"] == 0
            and item["status"] == "data_checked"
            and item["relationship_verified"] is False
            and item["business_meaning_verified"] is False
        )
    ]

    # 7. Automatisk permanent læring.
    memory = _save_observations(
        project_id,
        observed_relations,
        save_memory=save_memory,
    )

    return {
        "project_id": project_id,
        "goal": plan.goal,
        "required_data": list(plan.required_data),
        "ambiguities": list(plan.ambiguities),
        "candidate_count": len(evidence["candidates"]),
        "candidate_evidence": evidence["candidates"],
        "knowledge": evidence.get("knowledge", []),
        "tables_profiled": table_names,
        "decision": decision,
        "scope": scope,
        "relations": relations,
        "observed_relations": observed_relations,
        "relations_examined": len(relations),
        "memory": memory,
        "status": "needs_evidence_review",
        "ready_to_execute": False,
        "limitations": [
            "Kun et begrænset antal tabeller er profileret.",
            "Ikke alle datatyper er undersøgt.",
            "Kandidatvalg er foreløbige.",
            "Fuldstændighed og registreringsenhed er ikke bevist.",
            "Relationer er observerede, ikke semantisk verificerede.",
            "Dataplanens beregning er ikke udført.",
        ],
    }
