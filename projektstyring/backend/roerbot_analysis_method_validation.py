"""Generel validering af Rørbots analysemetoder.

Ansvar:
    Eksekvere analyseprogrammer mod syntetiske testdata.
    Sammenligne faktiske og forventede resultater.
    Kontrollere reproducerbarhed.
    Dokumentere testresultater og fingeraftryk.

Ingen C5-adgang.
Ingen AI-kald.
Ingen permanent lagring.
Ingen specifikke faglige beregningsregler.
"""

from copy import deepcopy
from time import perf_counter
from typing import Any

import hashlib
import json

from projektstyring.backend.roerbot_analysis_sandbox import (
    execute_analysis,
)


from projektstyring.backend.roerbot_analysis_result_contract import (
    validate_result_contract,
    result_contract_fingerprint,
    normalize_analysis_result,
)


from projektstyring.backend.roerbot_analysis_parameter_contract import (
    validate_parameter_contract,
    normalize_analysis_parameters,
    parameter_contract_fingerprint,
    AnalysisParameterContractError,
)


VALIDATION_VERSION = "1.2-development"

MIN_TEST_CASES = 3

MAX_TEST_CASES = 20

MAX_TEST_DATA_BYTES = 1024 * 1024

MAX_EXPECTED_RESULT_BYTES = 1024 * 1024


REQUIRED_CATEGORIES = {
    "normal",
    "boundary",
    "empty",
}


ALLOWED_CATEGORIES = {
    "normal",
    "boundary",
    "empty",
    "missing_values",
    "changed_values",
    "duplicates",
    "multiple_datasets",
    "data_quality",
    "other",
}


class AnalysisMethodValidationError(ValueError):
    """Ugyldig definition af en analysetest."""


def canonical_json(value: Any) -> bytes:

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def fingerprint(value: Any) -> str:

    return hashlib.sha256(
        canonical_json(value)
    ).hexdigest()


def validate_test_cases(
    test_cases: list[dict[str, Any]],
    *,
    parameter_contract: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Kontrollér testdefinitionerne inden eksekvering."""

    if (
        not isinstance(test_cases, list)
        or not MIN_TEST_CASES
        <= len(test_cases)
        <= MAX_TEST_CASES
    ):

        raise AnalysisMethodValidationError(
            "Ugyldigt antal analysetests."
        )

    required_keys = {
        "name",
        "category",
        "description",
        "data",
        "expected_result",
    }

    if parameter_contract is not None:

        parameter_contract = validate_parameter_contract(
            parameter_contract
        )

        required_keys.add("parameters")

    names = set()

    categories = set()

    prepared = []

    for case in test_cases:

        if (
            not isinstance(case, dict)
            or set(case) != required_keys
        ):

            raise AnalysisMethodValidationError(
                "Ugyldig testdefinition."
            )

        name = case["name"]

        if (
            not isinstance(name, str)
            or not name.strip()
            or len(name) > 200
            or name in names
        ):

            raise AnalysisMethodValidationError(
                "Ugyldigt eller dubleret testnavn."
            )

        category = case["category"]

        if (
            not isinstance(category, str)
            or category not in ALLOWED_CATEGORIES
        ):

            raise AnalysisMethodValidationError(
                "Ukendt testkategori."
            )

        description = case["description"]

        if (
            not isinstance(description, str)
            or not description.strip()
            or len(description) > 2000
        ):

            raise AnalysisMethodValidationError(
                "Ugyldig testbeskrivelse."
            )

        data = case["data"]

        if not isinstance(data, dict):

            raise AnalysisMethodValidationError(
                "Testdata skal være et JSON-objekt."
            )

        if len(canonical_json(data)) > MAX_TEST_DATA_BYTES:

            raise AnalysisMethodValidationError(
                "Testdatasættet er for stort."
            )

        if (
            len(canonical_json(case["expected_result"]))
            > MAX_EXPECTED_RESULT_BYTES
        ):

            raise AnalysisMethodValidationError(
                "Det forventede resultat er for stort."
            )

        names.add(name)

        categories.add(category)

        prepared_case = deepcopy(case)

        if parameter_contract is not None:

            try:

                prepared_case["parameters"] = (
                    normalize_analysis_parameters(
                        case["parameters"],
                        contract=parameter_contract,
                    )
                )

            except AnalysisParameterContractError as error:

                raise AnalysisMethodValidationError(
                    "Ugyldige testparametre i "
                    + name
                    + ": "
                    + str(error)
                ) from error

        prepared.append(prepared_case)

    missing_categories = (
        REQUIRED_CATEGORIES - categories
    )

    if missing_categories:

        raise AnalysisMethodValidationError(
            "Obligatoriske testkategorier mangler: "
            + ", ".join(sorted(missing_categories))
        )

    return prepared

def validate_parameter_coverage(
    test_cases: list[dict[str, Any]],
    *,
    parameter_contract: dict[str, Any],
    result_contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Kontrollér testgrundlagets dækning af analyseparametre.

    For hver parameter kræves mindst ét testpar med:

        - Identisk datagrundlag.
        - Identiske øvrige parametre.
        - Forskellig værdi for den aktuelle parameter.
        - Forskelligt forventet resultat.

    Funktionen eksekverer ikke analyseprogrammet.

    Anvendes både af testdesigneren og den endelige
    metodevalidator, så dækningskravene kun er
    implementeret ét sted.
    """

    parameter_contract = validate_parameter_contract(
        parameter_contract
    )

    prepared = validate_test_cases(
        test_cases,
        parameter_contract=parameter_contract,
    )

    def normalize(value):

        if result_contract is None:
            return value

        return normalize_analysis_result(
            value,
            contract=result_contract,
        )

    coverage = {}

    for definition in parameter_contract["parameters"]:

        name = definition["name"]

        matching_pairs = []

        for index, first in enumerate(prepared):

            for second in prepared[index + 1:]:

                if (
                    fingerprint(first["data"])
                    != fingerprint(second["data"])
                ):
                    continue

                first_values = first["parameters"]
                second_values = second["parameters"]

                changed = {
                    key
                    for key in first_values
                    if first_values[key] != second_values[key]
                }

                if changed != {name}:
                    continue

                if canonical_json(
                    normalize(first["expected_result"])
                ) == canonical_json(
                    normalize(second["expected_result"])
                ):
                    continue

                matching_pairs.append([
                    first["name"],
                    second["name"],
                ])

        if not matching_pairs:

            raise AnalysisMethodValidationError(
                "Utilstraekkelig testdaekning for parameter: "
                + name
            )

        coverage[name] = matching_pairs

    return coverage

def validate_analysis_method(
    *,
    code: str,
    test_cases: list[dict[str, Any]],
    result_contract: dict[str, Any] | None = None,
    parameter_contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Afprøv analyseprogrammet mod uafhængige testcases.

    Alle resultater skal stemme præcist med det
    forventede JSON-resultat.

    Hver succesfuld test eksekveres to gange for
    at kontrollere observeret reproducerbarhed.

    Beståede tests er ikke bevis for universel
    faglig korrekthed.
    """

    started = perf_counter()

    if not isinstance(code, str) or not code.strip():

        raise AnalysisMethodValidationError(
            "Analyseprogrammet mangler."
        )

    code_fingerprint = hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()

    # Parameterkontrakten valideres inden nogen
    # analyseprogrammer eksekveres.

    parameter_contract_hash = None

    if parameter_contract is not None:

        parameter_contract = validate_parameter_contract(
            parameter_contract
        )

        parameter_contract_hash = parameter_contract_fingerprint(
            parameter_contract
        )

    prepared = validate_test_cases(
        test_cases,
        parameter_contract=parameter_contract,
    )

    contract_hash = None

    if result_contract is not None:

        result_contract = validate_result_contract(
            result_contract
        )

        contract_hash = result_contract_fingerprint(
            result_contract
        )

    def normalize(value):

        if result_contract is None:
            return value

        return normalize_analysis_result(
            value,
            contract=result_contract,
        )

    # Kontroller alle forventede resultater inden
    # foerste eksekvering.

    for case in prepared:

        normalize(case["expected_result"])

    # --------------------------------------------------------
    # KONTROL AF PARAMETERDÆKNING
    # --------------------------------------------------------

    parameter_coverage = {}

    if parameter_contract is not None:

        parameter_coverage = validate_parameter_coverage(
            prepared,
            parameter_contract=parameter_contract,
            result_contract=result_contract,
        )

    results = []

    sandbox_calls = 0

    for case in prepared:

        case_started = perf_counter()

        expected = normalize(
            case["expected_result"]
        )

        expected_fingerprint = fingerprint(expected)

        input_fingerprint = fingerprint(case["data"])

        execution_arguments = {}

        parameter_hash = None
        execution_hash = None

        if parameter_contract is not None:

            execution_arguments["parameters"] = (
                case["parameters"]
            )

            parameter_hash = fingerprint(
                case["parameters"]
            )

            execution_hash = fingerprint({
                "code": code,
                "data": case["data"],
                "parameters": case["parameters"],
            })

        actual = None

        issues = []

        reproduced = False

        execution_completed = False

        try:

            sandbox_calls += 1

            execution = execute_analysis(
                code=code,
                data=deepcopy(case["data"]),
                **deepcopy(execution_arguments),
            )

            if (
                execution.get("execution_status")
                != "completed"
            ):

                issues.append(
                    "execution_not_completed"
                )

            elif "result" not in execution:

                issues.append(
                    "missing_analysis_result"
                )

            elif (
                execution.get("code_fingerprint")
                != code_fingerprint
            ):

                issues.append(
                    "code_fingerprint_mismatch"
                )

            elif (
                execution.get("input_fingerprint")
                != input_fingerprint
            ):

                issues.append(
                    "input_fingerprint_mismatch"
                )

            elif (
                parameter_contract is not None
                and execution.get("parameter_fingerprint")
                != parameter_hash
            ):

                issues.append(
                    "parameter_fingerprint_mismatch"
                )

            elif (
                parameter_contract is not None
                and execution.get("execution_fingerprint")
                != execution_hash
            ):

                issues.append(
                    "execution_fingerprint_mismatch"
                )

            else:

                execution_completed = True

                actual = normalize(
                    execution["result"]
                )

                if (
                    canonical_json(actual)
                    != canonical_json(expected)
                ):

                    issues.append(
                        "unexpected_result"
                    )

                else:

                    sandbox_calls += 1

                    repeated = execute_analysis(
                        code=code,
                        data=deepcopy(case["data"]),
                        **deepcopy(execution_arguments),
                    )

                    reproduced = (
                        repeated.get("execution_status")
                        == "completed"
                        and "result" in repeated
                        and repeated.get("code_fingerprint")
                        == code_fingerprint
                        and repeated.get("input_fingerprint")
                        == input_fingerprint
                        and (
                            parameter_contract is None
                            or (
                                repeated.get(
                                    "parameter_fingerprint"
                                ) == parameter_hash
                                and repeated.get(
                                    "execution_fingerprint"
                                ) == execution_hash
                            )
                        )
                        and canonical_json(
                            normalize(repeated["result"])
                        )
                        == canonical_json(actual)
                    )

                    if not reproduced:

                        issues.append(
                            "result_not_reproducible"
                        )

        except Exception as error:

            issues.append(
                "execution_error:"
                + type(error).__name__
            )

        passed = (
            execution_completed
            and reproduced
            and not issues
        )

        results.append({
            "name": case["name"],
            "category": case["category"],
            "description": case["description"],
            "passed": passed,
            "execution_completed": execution_completed,
            "reproducible": reproduced,
            "expected_result": expected,
            "actual_result": actual,
            "input_fingerprint": input_fingerprint,
            "expected_fingerprint": expected_fingerprint,
            "parameter_fingerprint": parameter_hash,
            "execution_fingerprint": execution_hash,
            "issues": issues,
            "elapsed_seconds": round(
                perf_counter() - case_started,
                6,
            ),
        })

    passed_count = sum(
        item["passed"]
        for item in results
    )

    all_passed = (
        passed_count == len(prepared)
    )

    return {
        "validation_version": VALIDATION_VERSION,
        "status": (
            "passed"
            if all_passed
            else "failed"
        ),
        "code_fingerprint": code_fingerprint,
        "test_suite_fingerprint": fingerprint(prepared),
        "result_contract_fingerprint": contract_hash,
        "parameter_contract_fingerprint": parameter_contract_hash,
        "parameter_contract_applied": (
            parameter_contract is not None
        ),
        "parameter_coverage": parameter_coverage,
        "result_contract_applied": (
            result_contract is not None
        ),
        "test_count": len(prepared),
        "passed_count": passed_count,
        "failed_count": len(prepared) - passed_count,
        "sandbox_calls": sandbox_calls,
        "categories": sorted({
            case["category"]
            for case in prepared
        }),
        "results": results,
        "elapsed_seconds": round(
            perf_counter() - started,
            6,
        ),
        "all_tests_passed": all_passed,
        "business_meaning_verified": False,
        "production_security_approved": False,
    }
