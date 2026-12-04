"""Regressionstests for AnalysisSpecification.

Ansvar:
    Kontrollere faelles fagligt analysegrundlag,
    kildefelter, kriterier og parameterkontrakter.

    Kontrollere datakvalitetsregler, sporbarhed
    og bevarelse af uafklarede forhold.

Ingen AI-kald, databaseadgang eller sandbox.
"""

import unittest

from copy import deepcopy

from projektstyring.backend.roerbot_analysis_specification import (
    prepare_analysis_specification,
    AnalysisSpecificationError,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.backend.roerbot_analysis_result_contract import (
    result_contract_fingerprint,
)

from projektstyring.backend.roerbot_analysis_parameter_contract import (
    parameter_contract_fingerprint,
    AnalysisParameterContractError,
)

from projektstyring.tests import (
    test_roerbot_result_contract_feasibility as feasibility,
)


# ============================================================
# FAELLES TESTGRUNDLAG
# ============================================================

class AnalysisSpecificationTests(unittest.TestCase):

    def setUp(self):

        fixture = feasibility.ResultContractFeasibilityTests()
        fixture.setUp()
        fixture.allow_nullable_identifier()

        self.question = (
            "Hvilke registreringer har en absolut "
            "laengdeafvigelse paa mere end 1 meter?"
        )

        self.binding_plan = {
            "project_id": "VTEST",
            "question": self.question,
            "goal": "Identificer laengdeafvigelser.",
            "operations": [
                "Beregn den absolutte forskel.",
                "Medtag forskelle over graensevaerdien.",
            ],
            "unresolved": [],
            "result_contract": deepcopy(
                fixture.result_contract
            ),
            "result_contract_fingerprint": (
                result_contract_fingerprint(
                    fixture.result_contract
                )
            ),
        }

        self.prepared_dataset = {
            "project_id": "VTEST",
            "dataset_schema": deepcopy(fixture.schema),
            "evidence": [],
            "caveats": [],
            "unresolved": [],
        }

        self.parameter_contract = deepcopy(
            fixture.parameter_contract
        )

        self.parameters = {
            "threshold": "1",
        }

        self.criteria = [
            {
                "name": "length_difference",
                "description": (
                    "Den absolutte forskel skal "
                    "overstige graensevaerdien."
                ),
                "source_fields": [
                    "MEASUREMENTS.ORIGINAL_LENGTH",
                    "MEASUREMENTS.MEASURED_LENGTH",
                ],
                "parameters": [
                    "threshold",
                ],
            },
            {
                "name": "identification",
                "description": (
                    "Bevar identifikationen, ogsaa "
                    "naar den mangler."
                ),
                "source_fields": [
                    "MEASUREMENTS.IDENTIFIER",
                ],
                "parameters": [],
            },
        ]

        self.data_rules = [
            {
                "source_field": (
                    "MEASUREMENTS.ORIGINAL_LENGTH"
                ),
                "null_handling": "exclude_with_reason",
                "zero_is_missing": None,
                "reason": (
                    "Beregningen kraever oprindelig laengde."
                ),
            },
            {
                "source_field": (
                    "MEASUREMENTS.MEASURED_LENGTH"
                ),
                "null_handling": "exclude_with_reason",
                "zero_is_missing": None,
                "reason": (
                    "Beregningen kraever maalt laengde."
                ),
            },
            {
                "source_field": (
                    "MEASUREMENTS.IDENTIFIER"
                ),
                "null_handling": "preserve_null",
                "zero_is_missing": None,
                "reason": (
                    "Manglende identifikation maa ikke "
                    "skjule en relevant registrering."
                ),
            },
        ]

        self.assumptions = []
        self.unresolved = []


    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    def arguments(self):

        return {
            "question": self.question,
            "binding_plan": self.binding_plan,
            "prepared_dataset": self.prepared_dataset,
            "parameter_contract": self.parameter_contract,
            "parameters": self.parameters,
            "criteria": self.criteria,
            "data_rules": self.data_rules,
            "assumptions": self.assumptions,
            "unresolved": self.unresolved,
        }

    def prepare(self, **overrides):

        arguments = self.arguments()

        arguments.update(overrides)

        return prepare_analysis_specification(
            **arguments
        )


    # ========================================================
    # GRUNDLAEGGENDE SPECIFIKATION
    # ========================================================

    def test_complete_specification_is_prepared(self):

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "prepared",
        )

        self.assertTrue(
            result["structure_validated"]
        )

        self.assertEqual(
            result["unresolved"],
            [],
        )

    def test_source_operations_are_preserved(self):

        result = self.prepare()

        self.assertEqual(
            result["specification"]["source_operations"],
            self.binding_plan["operations"],
        )

    def test_goal_and_question_are_preserved(self):

        result = self.prepare()

        specification = result["specification"]

        self.assertEqual(
            specification["goal"],
            self.binding_plan["goal"],
        )

        self.assertEqual(
            specification["question"],
            self.question,
        )

    def test_criteria_and_data_rules_are_preserved(self):

        result = self.prepare()

        self.assertEqual(
            result["specification"]["criteria"],
            self.criteria,
        )

        self.assertEqual(
            result["specification"]["data_rules"],
            self.data_rules,
        )

        self.assertEqual(
            result["criterion_count"],
            2,
        )

        self.assertEqual(
            result["data_rule_count"],
            3,
        )

    def test_evidence_and_caveats_are_preserved(self):

        self.prepared_dataset["evidence"] = [
            {
                "knowledge_key": "test:evidence",
                "business_meaning_verified": False,
            },
        ]

        self.prepared_dataset["caveats"] = [
            "Feltbetydningen er endnu ikke fagligt verificeret.",
        ]

        result = self.prepare()

        self.assertEqual(
            result["specification"]["evidence"],
            self.prepared_dataset["evidence"],
        )

        self.assertEqual(
            result["specification"]["caveats"],
            self.prepared_dataset["caveats"],
        )

        self.assertFalse(
            result["business_meaning_verified"]
        )

    def test_assumptions_are_preserved(self):

        self.assumptions = [
            "Begge laengder anvender samme enhed.",
        ]

        result = self.prepare()

        self.assertEqual(
            result["specification"]["assumptions"],
            self.assumptions,
        )


    # ========================================================
    # PARAMETERKONTRAKT OG VAERDIER
    # ========================================================

    def test_parameter_values_are_separate(self):

        result = self.prepare()

        self.assertNotIn(
            "parameters",
            result["specification"],
        )

        self.assertEqual(
            result["parameters"],
            {"threshold": "1"},
        )

        self.assertEqual(
            result["specification"]["parameter_contract"],
            self.parameter_contract,
        )

    def test_changed_parameter_preserves_specification(self):

        first = self.prepare()

        self.parameters["threshold"] = "2"

        second = self.prepare()

        self.assertEqual(
            first["specification_fingerprint"],
            second["specification_fingerprint"],
        )

        self.assertNotEqual(
            first["parameters_fingerprint"],
            second["parameters_fingerprint"],
        )

    def test_parameter_values_are_normalized(self):

        self.parameters["threshold"] = "1.000"

        result = self.prepare()

        self.assertEqual(
            result["parameters"]["threshold"],
            "1",
        )

    def test_missing_parameter_is_rejected(self):

        with self.assertRaises(
            AnalysisParameterContractError
        ):

            self.prepare(
                parameters={}
            )

    def test_unknown_parameter_value_is_rejected(self):

        self.parameters["unknown"] = "5"

        with self.assertRaises(
            AnalysisParameterContractError
        ):

            self.prepare()

    def test_parameter_outside_bounds_is_rejected(self):

        self.parameters["threshold"] = "-1"

        with self.assertRaises(
            AnalysisParameterContractError
        ):

            self.prepare()

    def test_empty_parameter_contract_is_supported(self):

        self.parameter_contract["parameters"] = []

        self.parameters = {}

        self.criteria[0]["parameters"] = []

        self.criteria[0]["description"] = (
            "Anvend en fast faglig graensevaerdi."
        )

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "prepared",
        )

        self.assertEqual(
            result["parameters"],
            {},
        )


    # ========================================================
    # FAGLIGE KRITERIER
    # ========================================================

    def test_unknown_source_field_is_rejected(self):

        self.criteria[0]["source_fields"].append(
            "MEASUREMENTS.UNKNOWN"
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_unknown_criterion_parameter_is_rejected(self):

        self.criteria[0]["parameters"].append(
            "unknown"
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_unused_parameter_is_rejected(self):

        self.criteria[0]["parameters"] = []

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_duplicate_criterion_is_rejected(self):

        self.criteria.append(
            deepcopy(self.criteria[0])
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_missing_criteria_are_rejected(self):

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare(
                criteria=[]
            )

    def test_undeclared_criterion_key_is_rejected(self):

        self.criteria[0]["code"] = "result = []"

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()


    # ========================================================
    # DATAKVALITET OG NULL-HAANDTERING
    # ========================================================

    def test_missing_nullable_rule_requires_clarification(self):

        self.data_rules.pop()

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            any(
                "MEASUREMENTS.IDENTIFIER" in issue
                for issue in result["data_issues"]
            )
        )

    def test_not_applicable_rule_does_not_resolve_nullable(self):

        self.data_rules[2]["null_handling"] = (
            "not_applicable"
        )

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

    def test_unresolved_data_rule_blocks_preparation(self):

        self.data_rules[2]["null_handling"] = (
            "unresolved"
        )

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

    def test_documented_zero_rule_conflict_detected(self):

        self.prepared_dataset["dataset_schema"][
            "MEASUREMENTS"
        ]["ORIGINAL_LENGTH"]["zero_is_missing"] = True

        self.data_rules[0]["zero_is_missing"] = False

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            any(
                "nulregel" in issue
                for issue in result["data_issues"]
            )
        )

    def test_matching_documented_zero_rule_accepted(self):

        self.prepared_dataset["dataset_schema"][
            "MEASUREMENTS"
        ]["ORIGINAL_LENGTH"]["zero_is_missing"] = True

        self.data_rules[0]["zero_is_missing"] = True

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "prepared",
        )

    def test_unknown_data_rule_field_rejected(self):

        self.data_rules[0]["source_field"] = (
            "MEASUREMENTS.UNKNOWN"
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_duplicate_data_rule_rejected(self):

        self.data_rules.append(
            deepcopy(self.data_rules[0])
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_invalid_null_handling_rejected(self):

        self.data_rules[0]["null_handling"] = (
            "replace_with_zero"
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_invalid_zero_rule_type_rejected(self):

        self.data_rules[0]["zero_is_missing"] = 1

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_data_rule_requires_reason(self):

        self.data_rules[0]["reason"] = ""

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_data_rule_without_criterion_is_validated(self):

        # Fjern identifikationens faglige kriterium,
        # men bevar dens datakvalitetsregel.

        self.criteria = [
            criterion
            for criterion in self.criteria
            if criterion["name"] != "identification"
        ]

        self.data_rules[2]["null_handling"] = (
            "unresolved"
        )

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            any(
                "MEASUREMENTS.IDENTIFIER" in issue
                for issue in result["data_issues"]
            )
        )

    def test_zero_conflict_without_criterion_is_detected(self):

        self.criteria = [
            criterion
            for criterion in self.criteria
            if criterion["name"] != "identification"
        ]

        self.prepared_dataset["dataset_schema"][
            "MEASUREMENTS"
        ]["IDENTIFIER"]["zero_is_missing"] = True

        self.data_rules[2]["zero_is_missing"] = False

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            any(
                "nulregel" in issue
                and "MEASUREMENTS.IDENTIFIER" in issue
                for issue in result["data_issues"]
            )
        )

    def test_all_rows_scope_is_preserved(self):

        self.data_rules[0]["scope"] = "all_rows"

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "prepared",
        )

        self.assertEqual(
            result["specification"]["data_rules"][0]["scope"],
            "all_rows",
        )

    def test_conditional_scope_is_preserved(self):

        self.data_rules[0]["scope"] = "conditional"

        result = self.prepare()

        self.assertEqual(
            result["specification"]["data_rules"][0]["scope"],
            "conditional",
        )

    def test_unresolved_scope_requires_clarification(self):

        self.data_rules[0]["scope"] = "unresolved"

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            any(
                "anvendelsesomraade" in issue
                for issue in result["data_issues"]
            )
        )

    def test_invalid_scope_is_rejected(self):

        self.data_rules[0]["scope"] = "automatic"

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_legacy_rule_has_no_implicit_scope(self):

        result = self.prepare()

        for rule in result["specification"]["data_rules"]:

            self.assertNotIn(
                "scope",
                rule,
            )

    def test_changed_scope_changes_fingerprint(self):

        self.data_rules[0]["scope"] = "all_rows"

        first = self.prepare()

        self.data_rules[0]["scope"] = "conditional"

        second = self.prepare()

        self.assertNotEqual(
            first["specification_fingerprint"],
            second["specification_fingerprint"],
        )

    # ========================================================
    # UAFLKLAREDE FAGLIGE FORHOLD
    # ========================================================

    def test_source_unresolved_is_preserved(self):

        self.binding_plan["unresolved"] = [
            "Feltbetydningen er uafklaret.",
        ]

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertIn(
            "Feltbetydningen er uafklaret.",
            result["unresolved"],
        )

    def test_dataset_unresolved_is_preserved(self):

        self.prepared_dataset["unresolved"] = [
            "Alternativ feltbinding kraever undersoegelse.",
        ]

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertEqual(
            result["unresolved"],
            self.prepared_dataset["unresolved"],
        )

    def test_specification_unresolved_is_preserved(self):

        self.unresolved = [
            "Enheden skal afklares.",
        ]

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertIn(
            "Enheden skal afklares.",
            result["unresolved"],
        )

    def test_unresolved_items_are_combined(self):

        self.binding_plan["unresolved"] = [
            "Problem A",
        ]

        self.prepared_dataset["unresolved"] = [
            "Problem B",
        ]

        self.unresolved = [
            "Problem A",
            "Problem C",
        ]

        result = self.prepare()

        self.assertEqual(
            result["unresolved"],
            [
                "Problem A",
                "Problem B",
                "Problem C",
            ],
        )


    # ========================================================
    # IDENTITET OG INTEGRITET
    # ========================================================

    def test_mismatching_question_rejected(self):

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare(
                question="Et andet spoergsmaal."
            )

    def test_mismatching_project_rejected(self):

        self.prepared_dataset["project_id"] = (
            "VOTHER"
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_result_contract_fingerprint_mismatch_rejected(self):

        self.binding_plan[
            "result_contract_fingerprint"
        ] = "invalid"

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.prepare()

    def test_original_inputs_remain_unchanged(self):

        before = fingerprint(
            self.arguments()
        )

        self.prepare()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_specification_is_independent_copy(self):

        before = fingerprint(
            self.arguments()
        )

        result = self.prepare()

        result["specification"]["criteria"].clear()

        result["parameters"]["threshold"] = "99"

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_fingerprints_are_consistent(self):

        result = self.prepare()

        self.assertEqual(
            result["specification_fingerprint"],
            fingerprint(result["specification"]),
        )

        self.assertEqual(
            result["dataset_schema_fingerprint"],
            fingerprint(
                self.prepared_dataset["dataset_schema"]
            ),
        )

        self.assertEqual(
            result["result_contract_fingerprint"],
            self.binding_plan[
                "result_contract_fingerprint"
            ],
        )

        self.assertEqual(
            result["parameter_contract_fingerprint"],
            parameter_contract_fingerprint(
                self.parameter_contract
            ),
        )

    def test_changed_criterion_changes_fingerprint(self):

        first = self.prepare()

        self.criteria[0]["description"] = (
            "En anden faglig beregningsregel."
        )

        second = self.prepare()

        self.assertNotEqual(
            first["specification_fingerprint"],
            second["specification_fingerprint"],
        )

    def test_repeated_preparation_is_consistent(self):

        first = self.prepare()
        second = self.prepare()

        del first["elapsed_seconds"]
        del second["elapsed_seconds"]

        self.assertEqual(
            first,
            second,
        )

    def test_no_automatic_approval_or_execution(self):

        result = self.prepare()

        for key in (
            "contract_feasibility_assessed",
            "parameter_behavior_validated",
            "business_meaning_verified",
            "program_generated",
            "control_plan_generated",
            "method_memory_allowed",
            "production_security_approved",
        ):

            with self.subTest(flag=key):

                self.assertIs(
                    result[key],
                    False,
                )

        self.assertEqual(
            result["ai_calls"],
            0,
        )


if __name__ == "__main__":

    unittest.main()
