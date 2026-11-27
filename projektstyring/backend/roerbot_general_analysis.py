"""Orkestrering af Rørbots generelle analysepipeline.

Ansvar:
    Planlægning af informationsbehov.
    Hentning af aktuelle C5-data.
    Isoleret eksekvering af analyseprogrammer.
    Sporbarhed og behandlingstider.

Ingen faglige beregningsregler.
Kontrolleret genbrug af indlærte analysemetoder.
Ingen automatisk lagring af analyseprogrammer.
Kun til kontrollerede udviklingstests.
"""

from time import perf_counter
from typing import Any

import hashlib
import json

from projektstyring.backend.roerbot_analysis_result_contract import (
    validate_result_contract,
    result_contract_fingerprint,
    normalize_analysis_result,
)

from projektstyring.backend.roerbot_query_runner import (
    plan_general_analysis,
)

from projektstyring.backend.roerbot_analysis_data_loader import (
    load_analysis_data,
)

from projektstyring.backend.roerbot_analysis_sandbox import (
    execute_analysis,
)


ANALYSIS_VERSION = "1.1-development"


def run_general_analysis(
    question: str,
    *,
    project_id: str,
    development_execution: bool = False,
    reuse_learned_methods: bool = False,
) -> dict[str, Any]:
    """Planlæg og udfør en generel analyse.

    Eksekvering kræver eksplicit aktivering af
    udviklingstilstanden.

    Funktionen må endnu ikke anvendes direkte
    fra Rørbots almindelige brugergrænseflade.
    """

    if type(reuse_learned_methods) is not bool:
        raise ValueError(
            "Ugyldig indstilling for metodegenbrug."
        )

    if development_execution is not True:
        raise PermissionError(
            "Analyseeksekvering er endnu kun "
            "tilgængelig i udviklingstilstand."
        )

    if (
        not isinstance(question, str)
        or not question.strip()
    ):
        raise ValueError(
            "Analysespørgsmålet mangler."
        )

    if (
        not isinstance(project_id, str)
        or not project_id.strip()
    ):
        raise ValueError(
            "Projektidentifikator mangler."
        )

    project_id = project_id.strip().upper()

    question = question.strip()

    started = perf_counter()

    result = {
        "analysis_version": ANALYSIS_VERSION,
        "project_id": project_id,
        "question": question,
        "status": "planning",
        "timings": {},
        "business_meaning_verified": False,
        "production_security_approved": False,
        "development_execution": True,
    }

    def finish(status):

        result["status"] = status

        result["timings"]["total"] = round(
            perf_counter() - started,
            6,
        )

        return result

    # --------------------------------------------------------
    # 1. METODEVALG OG PLANLAEGNING
    # --------------------------------------------------------
    #
    # Genbrug og ny planlaegning leverer samme interne
    # eksekveringsgrundlag.
    #
    # Den faelles beregningspipeline nedenfor maa ikke
    # afhaenge af, hvor analyseprogrammet stammer fra.

    stage_started = perf_counter()

    plan = None

    result["method_reused"] = False
    result["method_source"] = "new_planning"

    if reuse_learned_methods:

        from projektstyring.backend.roerbot_knowledge_search import (
            build_knowledge_index,
        )

        from projektstyring.backend.roerbot_analysis_method_memory import (
            analysis_method_identity,
            validate_stored_analysis_method,
            AnalysisMethodMemoryError,
        )

        lookup_started = perf_counter()

        knowledge_key = analysis_method_identity(
            project_id=project_id,
            question=question,
        )

        index = build_knowledge_index()

        entry = index["entries"].get(knowledge_key)

        result["timings"]["method_lookup"] = round(
            perf_counter() - lookup_started,
            6,
        )

        result["method_lookup_key"] = knowledge_key

        if entry is None:

            result["method_lookup_status"] = "not_found"

        else:

            validation_started = perf_counter()

            try:

                if (
                    entry["knowledge_type"]
                    != "calculation_method"
                    or entry["verification_status"]
                    != "discovered"
                    or entry["source_assessment"]["classification"]
                    != "stored_analysis_method"
                ):
                    raise AnalysisMethodMemoryError(
                        "Ugyldig metoderegistrering."
                    )

                definition = entry["definition"]

                validate_stored_analysis_method(
                    definition=definition,
                    project_id=project_id,
                    question=question,
                    knowledge_index=index,
                )

                summary = definition["validation_summary"]

                if (
                    summary["all_tests_passed"] is not True
                    or summary["reproducible"] is not True
                    or summary["test_count"] < 3
                    or summary["test_count"]
                    != summary["passed_count"]
                    or definition["method_assessment"]["decision"]
                    != "accept"
                    or definition["method_assessment"]["issues"]
                ):
                    raise AnalysisMethodMemoryError(
                        "Metodens kvalitetskontrol er ugyldig."
                    )

            except (
                AnalysisMethodMemoryError,
                ValueError,
                KeyError,
                TypeError,
            ) as error:

                result["method_lookup_status"] = "invalid"

                result["method_rejection_reason"] = str(error)

                result["timings"]["method_validation"] = round(
                    perf_counter() - validation_started,
                    6,
                )

                return finish("stored_method_invalid")

            result["timings"]["method_validation"] = round(
                perf_counter() - validation_started,
                6,
            )

            # Eksplicit udviklingsgenbrug.
            # Aktiverer ikke permanent automatisk genbrug.

            result["method_reused"] = True

            result["method_source"] = "KnowledgeCatalog"

            result["method_lookup_status"] = "matched"

            result["method_fingerprint"] = definition[
                "method_fingerprint"
            ]

            result["method_limitations"] = definition[
                "limitations"
            ]

            result["automatic_reuse_enabled"] = False

            # Tilpas den validerede metodedefinition til
            # den eksisterende eksekveringsgraenseflade.
            # Ingen ny AI-planlaegning eller kodegenerering.

            plan = {
                "project_id": project_id,
                "question": question,
                "status": "analysis_program_ready",
                "plan_source": "stored_analysis_method",
                "dataset_schema": definition["dataset_schema"],
                "result_contract": definition["result_contract"],
                "result_contract_fingerprint": definition[
                    "result_contract_fingerprint"
                ],
                "analysis_program": {
                    "status": "ready",
                    "technical_validation_passed": True,
                    "validation_source": "stored_method_validation",
                    "unresolved": [],
                    "code": definition["code"],
                    "code_fingerprint": definition[
                        "code_fingerprint"
                    ],
                    "required_fields": definition[
                        "required_fields"
                    ],
                    "result_contract": definition[
                        "result_contract"
                    ],
                    "result_contract_fingerprint": definition[
                        "result_contract_fingerprint"
                    ],
                },
            }

    else:

        result["method_lookup_status"] = "disabled"

    if plan is None:

        plan = plan_general_analysis(
            question=question,
            project_id=project_id,
        )

    result["timings"]["planning"] = round(
        perf_counter() - stage_started,
        6,
    )

    result["plan"] = plan

    if plan.get("project_id") != project_id:
        raise ValueError(
            "Analyseplanen vedrører et andet projekt."
        )

    if plan.get("status") != "analysis_program_ready":

        return finish("planning_incomplete")

    program = plan.get("analysis_program")

    if not isinstance(program, dict):
        raise ValueError(
            "Analyseplanen mangler analyseprogrammet."
        )

    if program.get("status") != "ready":

        return finish("program_not_ready")

    if program.get(
        "technical_validation_passed"
    ) is not True:

        return finish(
            "program_validation_failed"
        )

    if program.get("unresolved") != []:

        return finish(
            "unresolved_analysis_requirements"
        )

    contract = plan.get("result_contract")

    if contract is None:

        raise ValueError(
            "Analyseplanen mangler resultatkontrakten."
        )

    contract = validate_result_contract(contract)

    contract_hash = result_contract_fingerprint(contract)

    if (
        plan.get("result_contract_fingerprint")
        != contract_hash
        or program.get("result_contract_fingerprint")
        != contract_hash
        or program.get("result_contract") != contract
    ):

        raise ValueError(
            "Analyseprogrammets resultatkontrakt er inkonsistent."
        )

    result["result_contract"] = contract

    result["result_contract_fingerprint"] = contract_hash

    code = program.get("code")

    if not isinstance(code, str) or not code.strip():
        raise ValueError(
            "Analyseprogrammet mangler Python-kode."
        )

    code_fingerprint = hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()

    if (
        code_fingerprint
        != program.get("code_fingerprint")
    ):
        raise ValueError(
            "Analyseprogrammets fingeraftryk stemmer ikke."
        )

    # 2. Hent aktuelle data.

    result["status"] = "loading_data"

    stage_started = perf_counter()

    loaded = load_analysis_data(
        project_id=project_id,
        dataset_schema=plan["dataset_schema"],
        required_fields=program["required_fields"],
    )

    result["timings"]["data_loading"] = round(
        perf_counter() - stage_started,
        6,
    )

    if loaded.get("project_id") != project_id:
        raise ValueError(
            "Datasættet vedrører et andet projekt."
        )

    if loaded.get("data_complete") is not True:

        return finish("incomplete_data")

    data = loaded["data"]

    # Bevar metadata, men ikke de rå C5-rækker
    # i det returnerede analyseresultat.

    result["data_source"] = {
        key: value
        for key, value in loaded.items()
        if key != "data"
    }

    # 3. Isoleret Python-eksekvering.

    result["status"] = "executing"

    stage_started = perf_counter()

    execution = execute_analysis(
        code=code,
        data=data,
    )

    result["timings"]["execution"] = round(
        perf_counter() - stage_started,
        6,
    )

    if (
        execution.get("input_fingerprint")
        != loaded["data_fingerprint"]
    ):
        raise ValueError(
            "Sandkassens input svarer ikke "
            "til det indlæste datagrundlag."
        )

    if (
        execution.get("code_fingerprint")
        != code_fingerprint
    ):
        raise ValueError(
            "Sandkassens kode svarer ikke "
            "til det planlagte analyseprogram."
        )

    if "result" not in execution:
        raise ValueError(
            "Sandkassen returnerede intet analyseresultat."
        )

    result["execution"] = {
        key: value
        for key, value in execution.items()
        if key != "result"
    }

    if execution.get("execution_status") != "completed":

        raise ValueError(
            "Sandkassens eksekvering blev ikke afsluttet."
        )

    normalization_started = perf_counter()

    normalized = normalize_analysis_result(
        execution["result"],
        contract=contract,
    )

    result["result"] = normalized

    result["normalized_result_fingerprint"] = hashlib.sha256(
        json.dumps(
            normalized,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()

    result["result_contract_validated"] = True

    result["timings"]["result_normalization"] = round(
        perf_counter() - normalization_started,
        6,
    )

    # En gennemført eksekvering er ikke det samme
    # som faglig verificering af analysemetoden.

    result["calculation_executed"] = True

    return finish("analysis_completed")
