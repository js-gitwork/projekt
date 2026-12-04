"""Deterministisk implementering af faglige datakvalitetsregler.

Ansvar:
    Omsaette eksplicitte, ubetingede null-regler
    til deklarative kontroludtryk.

    Bevare den oprindelige kontrolkandidat.

    Dokumentere alle transformationer.

    Genbruge eksisterende strukturvalidering,
    typevalidering og gennemfoerlighedskontrol.

Begraensninger:
    Ingen faglige beslutninger.
    Ingen AI-kald.
    Ingen databaseadgang.
    Ingen aendring af resultatkontrakter.
    Ingen eksekvering.
"""

from copy import deepcopy
from time import perf_counter
from typing import Any

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.backend.roerbot_analysis_specification import (
    _validate_data_rules,
)

from projektstyring.backend.roerbot_expression_type_validation import (
    guaranteed_non_null_fields,
)


DATA_RULE_COMPILER_VERSION = "1.0-development"


class DataRuleCompilationError(ValueError):
    """Datakvalitetsregler kunne ikke implementeres."""


# ============================================================
# DEKLARATIVE NULL-UDTRYK
# ============================================================

def _create_non_null_guard(
    field: str,
) -> dict[str, Any]:
    """Opret en deklarativ non-null-kontrol."""

    return {
        "operator": "not",
        "operand": {
            "operator": "is_null",
            "operand": {
                "operator": "field",
                "name": field,
            },
        },
    }


def _leading_non_null_guards(
    predicate: dict[str, Any],
) -> set[str]:
    """Find eksplicitte, indledende null-kontroller.

    Kun direkte null-kontroller inden andre
    operationer accepteres som indledende garantier.

    Funktionen foretager ingen omskrivning.
    """

    if predicate["operator"] == "and":

        operands = predicate["operands"]

    else:

        operands = [predicate]

    fields = set()

    for operand in operands:

        if operand["operator"] != "not":

            break

        inner = operand["operand"]

        if inner["operator"] != "is_null":

            break

        field = inner["operand"]

        if field["operator"] != "field":

            break

        fields.add(field["name"])

    return fields


# ============================================================
# DETERMINISTISK KOMPILERING
# ============================================================

def compile_data_rules(
    *,
    control_candidate: dict[str, Any],
    dataset_schema: dict[str, Any],
    result_contract: dict[str, Any],
    parameter_contract: dict[str, Any],
    data_rules: list[dict[str, Any]],
) -> dict[str, Any]:
    """Implementer eksplicitte, ubetingede null-regler.

    Kun regler med:

        null_handling == exclude_with_reason
        scope == all_rows

    kan medfoere automatisk tilfoejelse af filtre.

    Resultatet er en separat, afledt kontrolkandidat.

    Funktionen beviser ikke, at samtlige faglige
    datakvalitetsregler er overholdt.
    """

    # Lokale imports forebygger cirkulaere imports,
    # naar ControlPlanner senere anvender compileren.

    from projektstyring.backend.roerbot_analysis_control_planner import (
        assess_control_candidate,
        validate_control_plan_structure,
    )

    started = perf_counter()

    # --------------------------------------------------------
    # FASTLAEG OPRINDELIGT GRUNDLAG
    # --------------------------------------------------------

    input_basis = {
        "control_candidate": control_candidate,
        "dataset_schema": dataset_schema,
        "result_contract": result_contract,
        "parameter_contract": parameter_contract,
        "data_rules": data_rules,
    }

    input_hash = fingerprint(input_basis)

    contracts = {
        "dataset_schema": dataset_schema,
        "result_contract": result_contract,
        "parameter_contract": parameter_contract,
    }

    original = validate_control_plan_structure(
        control_candidate,
        **contracts,
    )

    original_hash = fingerprint(original)

    rules = _validate_data_rules(
        data_rules,
        dataset_schema=dataset_schema,
    )

    original_assessment = assess_control_candidate(
        control_candidate=original,
        **contracts,
    )

    derived = deepcopy(original)

    transformations = []

    rule_assessments = []

    # --------------------------------------------------------
    # IMPLEMENTER KUN KOMPLETTE KANDIDATER
    # --------------------------------------------------------

    if original["status"] == "ready":

        table = original["table"]

        predicate = original["predicate"]

        leading_guards = _leading_non_null_guards(
            predicate
        )

        existing_guarantees = set()

        original_feasibility = original_assessment[
            "feasibility"
        ]

        if (
            original_feasibility is not None
            and original_feasibility["predicate_valid"]
            is True
        ):

            existing_guarantees = set(
                guaranteed_non_null_fields(
                    predicate,
                    truth=True,
                )
            )

        guards = []

        # ----------------------------------------------------
        # VURDER HVER DATAKVALITETSREGEL
        # ----------------------------------------------------

        for rule in rules:

            source_field = rule["source_field"]

            source_table, field = source_field.split(
                ".",
                1,
            )

            handling = rule["null_handling"]

            scope = rule.get("scope")

            assessment = {
                "source_field": source_field,
                "null_handling": handling,
                "scope": scope,
                "reason": rule["reason"],
                "zero_is_missing": rule["zero_is_missing"],
                "zero_handling_implemented": False,
            }

            # Regler for andre tabeller maa ikke
            # omsaettes til filtre paa denne tabel.

            if source_table != table:

                assessment["status"] = (
                    "outside_candidate_table"
                )

            # Andre null-regler maa ikke medfoere
            # automatisk udelukkelse.

            elif handling != "exclude_with_reason":

                assessment["status"] = (
                    "not_compiled"
                )

            # Ingen skjult antagelse om scope.

            elif scope != "all_rows":

                assessment["status"] = (
                    "scope_not_supported"
                )

            # En indledende null-kontrol er
            # allerede placeret sikkert.

            elif field in leading_guards:

                assessment["status"] = (
                    "already_guarded"
                )

            # Eksisterende garantier accepteres
            # kun fra et teknisk gyldigt filter.

            elif field in existing_guarantees:

                assessment["status"] = (
                    "already_guarded"
                )

            else:

                guard = _create_non_null_guard(
                    field
                )

                guards.append(guard)

                transformations.append({
                    "operation": (
                        "prepend_non_null_guard"
                    ),
                    "source_field": source_field,
                    "scope": scope,
                    "null_handling": handling,
                    "reason": rule["reason"],
                    "expression": deepcopy(guard),
                })

                assessment["status"] = (
                    "guard_added"
                )

            rule_assessments.append(assessment)

        # ----------------------------------------------------
        # OPBYG SEPARAT AFLEDT KANDIDAT
        # ----------------------------------------------------
        #
        # Det oprindelige filter bevares som
        # et selvstaendigt deludtryk.
        #
        # De nye ubetingede null-kontroller
        # evalueres foer det oprindelige filter.

        if guards:

            derived["predicate"] = {
                "operator": "and",
                "operands": [
                    *deepcopy(guards),
                    deepcopy(predicate),
                ],
            }

    else:

        for rule in rules:

            rule_assessments.append({
                "source_field": rule["source_field"],
                "null_handling": rule["null_handling"],
                "scope": rule.get("scope"),
                "reason": rule["reason"],
                "zero_is_missing": rule["zero_is_missing"],
                "zero_handling_implemented": False,
                "status": "candidate_not_ready",
            })

    # --------------------------------------------------------
    # VALIDÉR DEN AFLEDTE KANDIDAT
    # --------------------------------------------------------

    derived = validate_control_plan_structure(
        derived,
        **contracts,
    )

    derived_assessment = assess_control_candidate(
        control_candidate=derived,
        **contracts,
    )

    derived_hash = fingerprint(derived)

    # --------------------------------------------------------
    # KONTROLLÉR TRANSFORMATIONENS AFGRÆNSNING
    # --------------------------------------------------------

    if (
        fingerprint(input_basis)
        != input_hash
    ):

        raise DataRuleCompilationError(
            "Det oprindelige grundlag blev aendret."
        )

    if fingerprint(original) != original_hash:

        raise DataRuleCompilationError(
            "Den oprindelige kandidat blev aendret."
        )

    for key in original:

        if key == "predicate":

            continue

        if derived[key] != original[key]:

            raise DataRuleCompilationError(
                "Compileren aendrede et felt uden "
                "for filterudtrykket: "
                + key
            )

    if transformations:

        if (
            derived["predicate"]["operands"][-1]
            != original["predicate"]
        ):

            raise DataRuleCompilationError(
                "Det oprindelige filter blev "
                "ikke bevaret."
            )

    elif derived_hash != original_hash:

        raise DataRuleCompilationError(
            "Kandidaten blev aendret uden "
            "registrerede transformationer."
        )

    # --------------------------------------------------------
    # RESULTAT OG SPORBARHED
    # --------------------------------------------------------

    return {
        "data_rule_compiler_version": (
            DATA_RULE_COMPILER_VERSION
        ),
        "status": derived_assessment["status"],
        "input_fingerprint": input_hash,
        "original_control_candidate": deepcopy(
            original
        ),
        "original_control_candidate_fingerprint": (
            original_hash
        ),
        "derived_control_candidate": deepcopy(
            derived
        ),
        "derived_control_candidate_fingerprint": (
            derived_hash
        ),
        "original_assessment": deepcopy(
            original_assessment
        ),
        "derived_assessment": deepcopy(
            derived_assessment
        ),
        "data_rules_fingerprint": fingerprint(
            rules
        ),
        "rule_assessments": rule_assessments,
        "transformations": transformations,
        "transformation_count": len(
            transformations
        ),
        "derived_candidate_changed": (
            derived_hash != original_hash
        ),
        "original_candidate_preserved": True,
        "original_predicate_preserved": True,
        "projection_modified": False,
        "contract_modified": False,
        "data_rules_modified": False,
        "data_rule_compliance_verified": False,
        "specification_semantics_verified": False,
        "business_meaning_verified": False,
        "control_plan_executed": False,
        "execution_authorized": False,
        "method_memory_allowed": False,
        "production_security_approved": False,
        "ai_calls": 0,
        "sandbox_calls": 0,
        "elapsed_seconds": round(
            perf_counter() - started,
            6,
        ),
    }
