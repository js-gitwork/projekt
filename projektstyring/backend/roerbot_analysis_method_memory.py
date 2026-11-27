"""Permanent hukommelse for vurderede analysemetoder.

Ansvar:
    Kontrollere analysemetoder inden permanent lagring.
    Dokumentere afhængigheder til KnowledgeCatalog.
    Kontrollere metodens integritet ved senere genbrug.

Sikkerhed:
    Metoder er data, ikke betroet applikationskode.
    Eksekvering skal altid foregå i AnalysisSandbox.
    AI-vurdering er ikke formel faglig verificering.

Version 1:
    Genbrug er afgrænset til samme spørgsmål og projekt.
    Ingen automatisk generalisering.
    Ingen lagring af aktuelle produktionsresultater.
"""

from __future__ import annotations

import hashlib
import json

from copy import deepcopy
from typing import Any

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
    validate_test_cases,
)

from projektstyring.backend.roerbot_analysis_result_contract import (
    validate_result_contract,
    result_contract_fingerprint,
)

from projektstyring.backend.roerbot_evidence_query import (
    create_evidence_query,
    execute_evidence_query,
)

from projektstyring.backend.roerbot_knowledge_search import (
    validate_reviewed_binding,
)

from projektstyring.backend.knowledge_service import (
    _validate_definition,
)


METHOD_MEMORY_VERSION = 1


class AnalysisMethodMemoryError(ValueError):
    """Metoden kan ikke gemmes eller genanvendes."""


# ============================================================
# METODEIDENTITET
# ============================================================

def analysis_method_identity(
    *,
    project_id: str,
    question: str,
) -> str:
    """Identificér en metode inden for sit anvendelsesområde."""

    if not isinstance(project_id, str) or not project_id.strip():
        raise AnalysisMethodMemoryError(
            "Projektidentifikator mangler."
        )

    if not isinstance(question, str) or not question.strip():
        raise AnalysisMethodMemoryError(
            "Spørgsmålet mangler."
        )

    identity = {
        "version": METHOD_MEMORY_VERSION,
        "project": project_id.strip().upper(),
        "question": question.strip(),
    }

    return (
        "analysis_method:v1:"
        + fingerprint(identity)
    )


# ============================================================
# FAGLIGE AFHÆNGIGHEDER
# ============================================================

def capture_method_evidence(
    *,
    plan: dict[str, Any],
    knowledge_index: dict[str, Any],
) -> dict[str, Any]:
    """Registrér metodens aktuelle faglige afhængigheder."""

    if plan.get("status") != "analysis_program_ready":
        raise AnalysisMethodMemoryError(
            "Analyseplanen er ikke klar."
        )

    project_id = plan["project_id"]

    binding_plan = plan["binding_plan"]

    if binding_plan["project_id"] != project_id:
        raise AnalysisMethodMemoryError(
            "Feltplanen vedrører et andet projekt."
        )

    entries = knowledge_index["entries"]

    concepts = set()
    fields = set()
    candidate_fields = set()

    required_keys = set()
    binding_keys = set()
    reference_fingerprints = {}

    for fact in binding_plan["facts"]:

        concepts.add(fact["concept"])

        fields.update(
            fact["selected_fields"]
        )

        candidate_fields.update(
            fact["candidate_fields"]
        )

        for reference in fact["knowledge_references"]:

            key = reference["knowledge_key"]

            current = entries.get(key)

            if current is None:
                raise AnalysisMethodMemoryError(
                    "Videnspost mangler: " + key
                )

            if fingerprint(current) != fingerprint(reference):
                raise AnalysisMethodMemoryError(
                    "Videnspost er ændret: " + key
                )

            classification = current[
                "source_assessment"
            ]["classification"]

            if current["knowledge_type"] in {
                "calculation_method",
                "investigation_method",
            }:
                raise AnalysisMethodMemoryError(
                    "Metoder må ikke anvendes som evidens."
                )

            reference_fingerprints[key] = fingerprint(
                current
            )

            if classification == "reviewed_field_binding":

                validation = validate_reviewed_binding(
                    knowledge_key=key,
                    project_id=project_id,
                    knowledge_index=knowledge_index,
                )

                if (
                    not validation["valid"]
                    or validation["requires_review"]
                ):
                    raise AnalysisMethodMemoryError(
                        "Ugyldig feltbinding: " + key
                    )

                binding_keys.add(key)

            elif classification in {
                "provisional_field_binding",
                "unverified_hypothesis",
            }:
                # Vejledende viden registreres som en
                # afhængighed, ikke som primær evidens.
                continue

            else:
                required_keys.add(key)

    if not fields or not required_keys:
        raise AnalysisMethodMemoryError(
            "Metodens evidensgrundlag er utilstrækkeligt."
        )

    query = create_evidence_query(
        project_id=project_id,
        concepts=sorted(concepts),
        fields=sorted(fields),
        candidate_fields=sorted(candidate_fields),
        required_keys=sorted(required_keys),
    )

    snapshot = execute_evidence_query(
        query=query,
        knowledge_index=knowledge_index,
    )

    if not snapshot["query_complete"]:
        raise AnalysisMethodMemoryError(
            "Metodens evidensforespørgsel er ufuldstændig."
        )

    return {
        "query": query,
        "query_fingerprint": snapshot[
            "query_fingerprint"
        ],
        "context_fingerprint": snapshot[
            "context_fingerprint"
        ],
        "reference_fingerprints": reference_fingerprints,
        "binding_keys": sorted(binding_keys),
    }


# ============================================================
# FORNYET EVIDENSKONTROL
# ============================================================

def validate_method_evidence(
    *,
    evidence: dict[str, Any],
    project_id: str,
    knowledge_index: dict[str, Any],
) -> None:
    """Afvis metoden, hvis dens faglige grundlag er ændret."""

    query = evidence["query"]

    if query["project_id"] != project_id:
        raise AnalysisMethodMemoryError(
            "Evidensen vedrører et andet projekt."
        )

    snapshot = execute_evidence_query(
        query=query,
        knowledge_index=knowledge_index,
    )

    if not snapshot["query_complete"]:
        raise AnalysisMethodMemoryError(
            "Metodens evidensgrundlag er ufuldstændigt."
        )

    if (
        snapshot["query_fingerprint"]
        != evidence["query_fingerprint"]
        or snapshot["context_fingerprint"]
        != evidence["context_fingerprint"]
    ):
        raise AnalysisMethodMemoryError(
            "Metodens faglige kontekst er ændret."
        )

    entries = knowledge_index["entries"]

    for key, expected in evidence[
        "reference_fingerprints"
    ].items():

        current = entries.get(key)

        if (
            current is None
            or fingerprint(current) != expected
        ):
            raise AnalysisMethodMemoryError(
                "Metodens vidensreference er ændret: "
                + key
            )

    for key in evidence["binding_keys"]:

        validation = validate_reviewed_binding(
            knowledge_key=key,
            project_id=project_id,
            knowledge_index=knowledge_index,
        )

        if (
            not validation["valid"]
            or validation["requires_review"]
        ):
            raise AnalysisMethodMemoryError(
                "Feltbinding kræver fornyet vurdering: "
                + key
            )


# ============================================================
# KLARGØRING TIL PERMANENT LAGRING
# ============================================================

def validate_review_context(
    *,
    plan: dict[str, Any],
    review: dict[str, Any],
) -> None:
    """Kontroller sammenhaengen mellem metode og vurdering.

    Ansvar:
        Efterberegne programmets faglige kontekst.
        Efterberegne den vurderede programdefinition.
        Efterberegne testdesignerens afgraensede kontekst.

    Sikkerhed:
        En vurdering maa ikke overfoeres til et andet
        program, dataskema eller evidensgrundlag.

    Kontrollen involverer ingen AI eller databaseadgang.
    """

    program = plan["analysis_program"]

    context = {
        "question": plan["question"].strip(),
        "dataset_schema": plan["dataset_schema"],
        "evidence": plan["evidence"],
        "result_contract": plan["result_contract"],
    }

    candidate = {
        key: program[key]
        for key in (
            "status",
            "method",
            "code",
            "required_fields",
            "assumptions",
            "unresolved",
        )
    }

    # Kontroller den fulde kontekst og programdefinition.

    context_hash = fingerprint(context)

    if (
        program["question"] != context["question"]
        or program["planning_input_fingerprint"]
        != context_hash
        or review["context_fingerprint"] != context_hash
        or review["program_fingerprint"]
        != fingerprint(candidate)
    ):
        raise AnalysisMethodMemoryError(
            "Metodevurderingen vedroerer et andet "
            "program eller kontekst."
        )

    # Testdesigneren modtager kun de felter,
    # som AnalysisDataLoader leverer til programmet.
    # Den tekniske raekkeidentifikator medtages altid.

    test_schema = {}

    for table, fields in candidate[
        "required_fields"
    ].items():

        selected = list(dict.fromkeys(
            [*fields, "ROWNUMBER"]
        ))

        test_schema[table] = {
            field: context["dataset_schema"][table][field]
            for field in selected
        }

    test_context = {
        **context,
        "dataset_schema": test_schema,
    }

    if (
        review["test_design"]["context_fingerprint"]
        != fingerprint(test_context)
    ):
        raise AnalysisMethodMemoryError(
            "Testdesignet vedroerer et andet datagrundlag."
        )


def prepare_analysis_method(
    *,
    plan: dict[str, Any],
    review: dict[str, Any],
    evidence: dict[str, Any],
    knowledge_index: dict[str, Any],
    known_limitations: list[str] | None = None,
) -> dict[str, Any]:
    """Klargør en vurderet metode til KnowledgeService."""

    project_id = plan["project_id"]

    question = plan["question"]

    if plan.get("status") != "analysis_program_ready":
        raise AnalysisMethodMemoryError(
            "Analyseplanen er ikke klar."
        )

    if review.get("status") != "method_candidate_ready":
        raise AnalysisMethodMemoryError(
            "Metodevurderingen er ikke gennemført."
        )

    if review.get("method_candidate_accepted") is not True:
        raise AnalysisMethodMemoryError(
            "Metodekandidaten er ikke accepteret."
        )

    program = plan["analysis_program"]

    if (
        program.get("status") != "ready"
        or program.get("unresolved") != []
        or program.get("technical_validation_passed")
        is not True
    ):
        raise AnalysisMethodMemoryError(
            "Analyseprogrammet er ikke klar."
        )

    code = program["code"]

    code_hash = hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()

    contract = validate_result_contract(
        plan["result_contract"]
    )

    contract_hash = result_contract_fingerprint(
        contract
    )

    if (
        program["result_contract"] != contract
        or program["result_contract_fingerprint"]
        != contract_hash
        or plan["result_contract_fingerprint"]
        != contract_hash
    ):
        raise AnalysisMethodMemoryError(
            "Resultatkontrakten stemmer ikke overens."
        )

    # Kontroller at vurderingen og testdesignet
    # vedroerer netop dette program og denne kontekst.

    validate_review_context(
        plan=plan,
        review=review,
    )

    assessment = review["method_review"]

    if (
        assessment["decision"] != "accept"
        or assessment["issues"]
    ):
        raise AnalysisMethodMemoryError(
            "Metoden har uafklarede faglige problemer."
        )

    design = review["test_design"]

    if (
        design["status"] != "ready"
        or design["unresolved"]
        or design["program_visible_to_test_designer"]
        is not False
    ):
        raise AnalysisMethodMemoryError(
            "Testgrundlaget er ikke godkendt."
        )

    test_cases = validate_test_cases(
        design["test_cases"]
    )

    tests_hash = fingerprint(test_cases)

    validation = review["validation"]

    if (
        validation["status"] != "passed"
        or validation["all_tests_passed"] is not True
        or validation["result_contract_applied"] is not True
        or validation["test_count"] != len(test_cases)
        or validation["passed_count"] != len(test_cases)
        or validation["failed_count"] != 0
    ):
        raise AnalysisMethodMemoryError(
            "Metodens tests er ikke bestået."
        )

    if (
        len(validation["results"]) != len(test_cases)
        or any(
            item.get("passed") is not True
            or item.get("reproducible") is not True
            or item.get("execution_completed") is not True
            for item in validation["results"]
        )
    ):
        raise AnalysisMethodMemoryError(
            "Metodens reproducerbarhed er ikke dokumenteret."
        )

    if (
        review["code_fingerprint"] != code_hash
        or validation["code_fingerprint"] != code_hash
        or review["result_contract_fingerprint"]
        != contract_hash
        or validation["result_contract_fingerprint"]
        != contract_hash
        or design["result_contract_fingerprint"]
        != contract_hash
        or design["test_suite_fingerprint"] != tests_hash
        or validation["test_suite_fingerprint"] != tests_hash
    ):
        raise AnalysisMethodMemoryError(
            "Metodens fingeraftryk stemmer ikke overens."
        )

    # Kontrollér, at den faglige kontekst ikke er
    # ændret mellem planlægning og metodevurdering.

    current_evidence = capture_method_evidence(
        plan=plan,
        knowledge_index=knowledge_index,
    )

    if current_evidence != evidence:
        raise AnalysisMethodMemoryError(
            "Evidensgrundlaget er ændret under vurderingen."
        )

    validate_method_evidence(
        evidence=evidence,
        project_id=project_id,
        knowledge_index=knowledge_index,
    )

    if known_limitations is None:
        known_limitations = []

    if (
        not isinstance(known_limitations, list)
        or any(
            not isinstance(item, str)
            or not item.strip()
            for item in known_limitations
        )
    ):
        raise AnalysisMethodMemoryError(
            "Ugyldige kendte begrænsninger."
        )

    limitations = list(dict.fromkeys(
        assessment["limitations"]
        + plan["caveats"]
        + known_limitations
    ))

    definition = {
        "method_memory_version": METHOD_MEMORY_VERSION,
        "scope": "single_project",
        "project": project_id,
        "question": question,
        "goal": plan["binding_plan"]["goal"],
        "reuse_mode": "exact_question",
        "code": code,
        "code_fingerprint": code_hash,
        "dataset_schema": deepcopy(
            plan["dataset_schema"]
        ),
        "required_fields": deepcopy(
            program["required_fields"]
        ),
        "result_contract": contract,
        "result_contract_fingerprint": contract_hash,
        "test_cases": test_cases,
        "test_suite_fingerprint": tests_hash,
        "evidence": deepcopy(evidence),
        "method_assessment": deepcopy(assessment),
        "limitations": limitations,
        "validation_summary": {
            "test_count": len(test_cases),
            "passed_count": validation["passed_count"],
            "all_tests_passed": True,
            "reproducible": True,
            "review_version": review["review_version"],
            "validation_version": validation[
                "validation_version"
            ],
        },
        "business_meaning_verified": False,
        "production_security_approved": False,
        "automatic_reuse_enabled": False,
    }

    definition["method_fingerprint"] = fingerprint(
        definition
    )

    definition = _validate_definition(
        definition
    )

    knowledge_key = analysis_method_identity(
        project_id=project_id,
        question=question,
    )

    return {
        "knowledge_key": knowledge_key,
        "knowledge_type": "calculation_method",
        "description": question,
        "definition": definition,
        "definition_bytes": len(
            json.dumps(
                definition,
                ensure_ascii=False,
            ).encode("utf-8")
        ),
        "actor": "python:analysis_method_memory",
        "reason": (
            "AI-vurderet og deterministisk testet "
            "analysemetode"
        ),
    }


# ============================================================
# INTEGRITETSKONTROL AF GEMT METODE
# ============================================================

def validate_stored_analysis_method(
    *,
    definition: dict[str, Any],
    project_id: str,
    question: str,
    knowledge_index: dict[str, Any],
) -> None:
    """Kontrollér en gemt metode uden at eksekvere den."""

    if (
        definition["method_memory_version"]
        != METHOD_MEMORY_VERSION
        or definition["scope"] != "single_project"
        or definition["reuse_mode"] != "exact_question"
        or definition["project"] != project_id
        or definition["question"] != question
    ):
        raise AnalysisMethodMemoryError(
            "Metodens anvendelsesområde passer ikke."
        )

    payload = deepcopy(definition)

    expected_hash = payload.pop(
        "method_fingerprint"
    )

    if fingerprint(payload) != expected_hash:
        raise AnalysisMethodMemoryError(
            "Metodens integritetskontrol fejlede."
        )

    code_hash = hashlib.sha256(
        definition["code"].encode("utf-8")
    ).hexdigest()

    if code_hash != definition["code_fingerprint"]:
        raise AnalysisMethodMemoryError(
            "Metodens programkode er ændret."
        )

    if (
        result_contract_fingerprint(
            definition["result_contract"]
        )
        != definition["result_contract_fingerprint"]
    ):
        raise AnalysisMethodMemoryError(
            "Metodens resultatkontrakt er ændret."
        )

    test_cases = validate_test_cases(
        definition["test_cases"]
    )

    if (
        fingerprint(test_cases)
        != definition["test_suite_fingerprint"]
    ):
        raise AnalysisMethodMemoryError(
            "Metodens testgrundlag er ændret."
        )

    validate_method_evidence(
        evidence=definition["evidence"],
        project_id=project_id,
        knowledge_index=knowledge_index,
    )
