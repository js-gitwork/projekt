"""Teknisk gennemfoerlighedskontrol af resultatkontrakter.

Ansvar:
    Undersoeg om deklarerede resultatfelter kan
    produceres fra et konkret datasetskema.

    Genbrug eksisterende udtryks- og typevalidering.

    Identificer konflikter mellem resultatkontrakt,
    kildedatatyper og nullable felter.

Begraensninger:
    Ingen AI-kald.
    Ingen databaseadgang.
    Ingen programeksekvering.
    Ingen automatisk kontraktaendring.
    Ingen automatisk faglig godkendelse.
"""

from copy import deepcopy
from time import perf_counter
from typing import Any

from projektstyring.backend.roerbot_analysis_result_contract import (
    validate_result_contract,
    result_contract_fingerprint,
)

from projektstyring.backend.roerbot_analysis_parameter_contract import (
    validate_parameter_contract,
    parameter_contract_fingerprint,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.backend.roerbot_expression_type_validation import (
    ExpressionTypeValidationError,
    validate_expression_types,
    validate_projection_type,
    guaranteed_non_null_fields,
)


FEASIBILITY_VERSION = "1.0-development"


class ResultContractFeasibilityError(ValueError):
    """Ugyldigt grundlag for gennemfoerlighedskontrol."""


# ============================================================
# GENNEMFOERLIGHEDSKONTROL
# ============================================================

def assess_result_contract_feasibility(
    *,
    dataset_schema: dict[str, Any],
    result_contract: dict[str, Any],
    parameter_contract: dict[str, Any],
    table: str,
    predicate: dict[str, Any],
    projection: dict[str, Any],
) -> dict[str, Any]:
    """Undersoeg teknisk gennemfoerlighed.

    Funktionen modtager deklarative beregningsregler,
    ikke analyseprogrammets kode.

    Predicate beskriver hvilke raekker der medtages.

    Projection beskriver hvordan hvert resultatfelt
    udledes fra kildedata og parametre.

    Ingen aendringer foretages i inputgrundlaget.
    """

    started = perf_counter()

    result_contract = validate_result_contract(
        result_contract
    )

    parameter_contract = validate_parameter_contract(
        parameter_contract
    )

    if (
        not isinstance(dataset_schema, dict)
        or not dataset_schema
    ):

        raise ResultContractFeasibilityError(
            "Datasetskema mangler."
        )

    if (
        not isinstance(table, str)
        or table not in dataset_schema
    ):

        raise ResultContractFeasibilityError(
            "Ukendt kildetabel."
        )

    field_schema = dataset_schema[table]

    if (
        not isinstance(field_schema, dict)
        or not field_schema
    ):

        raise ResultContractFeasibilityError(
            "Kildetabellens feltdefinitioner mangler."
        )

    if not isinstance(projection, dict):

        raise ResultContractFeasibilityError(
            "Ugyldig resultatprojektion."
        )

    input_basis = {
        "dataset_schema": dataset_schema,
        "result_contract": result_contract,
        "parameter_contract": parameter_contract,
        "table": table,
        "predicate": predicate,
        "projection": projection,
    }

    input_hash = fingerprint(input_basis)

    issues = []
    field_assessments = []
    non_null_fields = frozenset()

    predicate_valid = False

    # --------------------------------------------------------
    # KONTROLLÉR UNDERSTOETTET ANALYSETYPE
    # --------------------------------------------------------

    supported = (
        result_contract["kind"] == "records"
        and not result_contract["group_by"]
    )

    if not supported:

        issues.append({
            "code": "UNSUPPORTED_RESULT_KIND",
            "field": None,
            "message": (
                "Denne version understøtter kun "
                "raekkeorienterede records-resultater "
                "uden gruppering."
            ),
        })

    # --------------------------------------------------------
    # KONTROLLÉR FILTERREGLER
    # --------------------------------------------------------

    if supported:

        try:

            predicate_type = validate_expression_types(
                predicate,
                field_schema=field_schema,
                parameter_contract=parameter_contract,
            )

            if (
                predicate_type.kind != "boolean"
                or predicate_type.nullable
            ):

                issues.append({
                    "code": "INVALID_PREDICATE_TYPE",
                    "field": None,
                    "message": (
                        "Filterudtrykket skal returnere "
                        "en ikke-null boolesk vaerdi."
                    ),
                })

            else:

                predicate_valid = True

                non_null_fields = (
                    guaranteed_non_null_fields(
                        predicate,
                        truth=True,
                    )
                )

        except ValueError as error:

            issues.append({
                "code": "INVALID_PREDICATE",
                "field": None,
                "message": str(error),
            })

    # --------------------------------------------------------
    # KONTROLLÉR PROJEKTIONENS FULDSTAENDIGHED
    # --------------------------------------------------------

    expected_fields = {
        field["name"]
        for field in result_contract["fields"]
    }

    supplied_fields = set(projection)

    if supported:

        for name in sorted(
            supplied_fields - expected_fields
        ):

            issues.append({
                "code": "UNDECLARED_PROJECTION_FIELD",
                "field": name,
                "message": (
                    "Projektionen indeholder et felt, "
                    "som ikke findes i resultatkontrakten."
                ),
            })

    # --------------------------------------------------------
    # VURDÉR HVERT RESULTATFELT
    # --------------------------------------------------------

    if supported:

        for result_field in result_contract["fields"]:

            name = result_field["name"]

            assessment = {
                "field": name,
                "required_type": result_field["type"],
                "required_nullable": (
                    result_field["nullable"]
                ),
                "inferred_type": None,
                "inferred_nullable": None,
                "status": "not_assessed",
                "issues": [],
            }

            def add_field_issue(code, message):

                issue = {
                    "code": code,
                    "field": name,
                    "message": message,
                }

                assessment["issues"].append(
                    deepcopy(issue)
                )

                issues.append(issue)

            if name not in projection:

                assessment["status"] = "blocked"

                add_field_issue(
                    "MISSING_PROJECTION_FIELD",
                    "Resultatfeltets beregning mangler.",
                )

                field_assessments.append(assessment)

                continue

            if not predicate_valid:

                assessment["status"] = "not_assessed"

                field_assessments.append(assessment)

                continue

            # ------------------------------------------------
            # STATISK TYPEKONTROL
            # ------------------------------------------------

            try:

                expression_type = validate_expression_types(
                    projection[name],
                    field_schema=field_schema,
                    parameter_contract=parameter_contract,
                    known_non_null=frozenset(
                        non_null_fields
                    ),
                )

            except ValueError as error:

                assessment["status"] = "blocked"

                add_field_issue(
                    "INVALID_PROJECTION_EXPRESSION",
                    str(error),
                )

                field_assessments.append(assessment)

                continue

            assessment["inferred_type"] = (
                expression_type.kind
            )

            assessment["inferred_nullable"] = (
                expression_type.nullable
            )

            # ------------------------------------------------
            # KONTROL AF NULLABLE-KONFLIKT
            # ------------------------------------------------

            if (
                expression_type.nullable
                and not result_field["nullable"]
            ):

                add_field_issue(
                    "NULLABILITY_CONFLICT",
                    (
                        "Resultatfeltet kraever en vaerdi, "
                        "men beregningsgrundlaget kan "
                        "returnere null. "
                        "Den faglige haandtering skal "
                        "afklares."
                    ),
                )

            # ------------------------------------------------
            # KONTROL AF RESULTATDATATYPE
            # ------------------------------------------------
            #
            # Undersoeg datatype separat fra nullability.
            # En midlertidig feltkopi anvendes alene
            # til typekontrol.
            #
            # Den oprindelige kontrakt aendres ikke.

            type_check_field = deepcopy(result_field)

            type_check_field["nullable"] = True

            try:

                validate_projection_type(
                    expression_type,
                    result_field=type_check_field,
                )

            except ExpressionTypeValidationError as error:

                add_field_issue(
                    "RESULT_TYPE_CONFLICT",
                    str(error),
                )

            assessment["status"] = (
                "blocked"
                if assessment["issues"]
                else "technically_feasible"
            )

            field_assessments.append(assessment)

    # --------------------------------------------------------
    # KONTROLLÉR OPRINDELIGT GRUNDLAG
    # --------------------------------------------------------

    if fingerprint(input_basis) != input_hash:

        raise ResultContractFeasibilityError(
            "Gennemfoerlighedskontrollen aendrede input."
        )

    # --------------------------------------------------------
    # SAMLET STATUS
    # --------------------------------------------------------

    if not supported:

        status = "unsupported"

    elif issues:

        status = "needs_clarification"

    else:

        status = "technically_feasible"

    return {
        "feasibility_version": FEASIBILITY_VERSION,
        "status": status,
        "table": table,
        "input_fingerprint": input_hash,
        "dataset_schema_fingerprint": fingerprint(
            dataset_schema
        ),
        "result_contract_fingerprint": (
            result_contract_fingerprint(result_contract)
        ),
        "parameter_contract_fingerprint": (
            parameter_contract_fingerprint(
                parameter_contract
            )
        ),
        "predicate_fingerprint": fingerprint(predicate),
        "projection_fingerprint": fingerprint(projection),
        "predicate_valid": predicate_valid,
        "guaranteed_non_null_fields": sorted(
            non_null_fields
        ),
        "field_assessments": field_assessments,
        "issues": issues,
        "issue_count": len(issues),
        "technically_feasible": (
            status == "technically_feasible"
        ),
        "ai_calls": 0,
        "sandbox_calls": 0,
        "elapsed_seconds": round(
            perf_counter() - started,
            6,
        ),
        "contract_modified": False,
        "filter_modified": False,
        "projection_modified": False,
        "business_meaning_verified": False,
        "method_memory_allowed": False,
        "production_security_approved": False,
    }
