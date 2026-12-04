"""Regressionstests for AI-baseret specifikationsplanlaegning.

Ansvar:
    Kontrollere AI-svarets struktur og faglige referencer.
    Kontrollere afgraensning af AI-konteksten.
    Bevare undersoegte datakilder og resultatkontrakter.
    Kontrollere afklaring, integritet og manglende fallback.

Alle AI-svar simuleres.
Ingen eksterne AI-kald, databaseadgang eller sandbox.
"""

import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_method_review as ai_review,
)

from projektstyring.backend.roerbot_analysis_specification import (
    create_analysis_specification,
    AnalysisSpecificationError,
    SPECIFICATION_VERSION,
)

from projektstyring.backend.roerbot_analysis_parameter_contract import (
    AnalysisParameterContractError,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.tests import (
    test_roerbot_analysis_specification as specification_tests,
)


# ============================================================
# FAELLES TESTGRUNDLAG
# ============================================================

class SpecificationPlanningTests(unittest.TestCase):

    def setUp(self):

        fixture = specification_tests.AnalysisSpecificationTests()
        fixture.setUp()

        self.question = fixture.question

        self.binding_plan = deepcopy(
            fixture.binding_plan
        )

        self.prepared_dataset = deepcopy(
            fixture.prepared_dataset
        )

        self.response = {
            "parameter_contract": deepcopy(
                fixture.parameter_contract
            ),
            "parameters": deepcopy(
                fixture.parameters
            ),
            "criteria": deepcopy(
                fixture.criteria
            ),
            "data_rules": deepcopy(
                fixture.data_rules
            ),
            "assumptions": [],
            "unresolved": [],
        }

        self.metadata = {
            "ai_model": "synthetic-test-model",
            "ai_calls": 1,
            "ai_seconds": 0.125,
            "prompt_tokens": 1000,
            "completion_tokens": 400,
        }


    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    def arguments(self):

        return {
            "question": self.question,
            "binding_plan": self.binding_plan,
            "prepared_dataset": self.prepared_dataset,
        }

    def create(self, **overrides):

        arguments = self.arguments()

        arguments.update(overrides)

        with patch.object(
            ai_review,
            "_request_json",
            return_value=(
                deepcopy(self.response),
                deepcopy(self.metadata),
            ),
        ) as request:

            result = create_analysis_specification(
                **arguments
            )

        self.request = request

        return result


    # ========================================================
    # GYLDIG SPECIFIKATIONSPLANLAEGNING
    # ========================================================

    def test_valid_ai_response_is_prepared(self):

        result = self.create()

        self.assertEqual(
            result["status"],
            "prepared",
        )

        self.assertTrue(
            result["specification_generated"]
        )

        self.assertTrue(
            result["structure_validated"]
        )

        self.request.assert_called_once()

    def test_ai_parameters_are_normalized(self):

        self.response["parameters"]["threshold"] = "1.000"

        result = self.create()

        self.assertEqual(
            result["parameters"],
            {"threshold": "1"},
        )

    def test_ai_criteria_are_preserved(self):

        result = self.create()

        self.assertEqual(
            result["specification"]["criteria"],
            self.response["criteria"],
        )

    def test_ai_data_rules_are_preserved(self):

        result = self.create()

        self.assertEqual(
            result["specification"]["data_rules"],
            self.response["data_rules"],
        )

    def test_ai_assumptions_are_preserved(self):

        self.response["assumptions"] = [
            "Begge laengder er angivet i meter.",
        ]

        result = self.create()

        self.assertEqual(
            result["specification"]["assumptions"],
            self.response["assumptions"],
        )

    def test_empty_parameter_contract_is_supported(self):

        self.response["parameter_contract"] = {
            "version": 1,
            "parameters": [],
        }

        self.response["parameters"] = {}

        for criterion in self.response["criteria"]:

            criterion["parameters"] = []

        result = self.create()

        self.assertEqual(
            result["status"],
            "prepared",
        )

        self.assertEqual(
            result["parameters"],
            {},
        )


    # ========================================================
    # FAGLIG AFKLARING
    # ========================================================

    def test_ai_unresolved_requires_clarification(self):

        self.response["unresolved"] = [
            "Maaleenheden skal afklares.",
        ]

        result = self.create()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertIn(
            "Maaleenheden skal afklares.",
            result["unresolved"],
        )

    def test_source_unresolved_is_preserved(self):

        self.binding_plan["unresolved"] = [
            "Feltbetydningen er usikker.",
        ]

        result = self.create()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertIn(
            "Feltbetydningen er usikker.",
            result["unresolved"],
        )

    def test_missing_data_rule_requires_clarification(self):

        self.response["data_rules"].pop()

        result = self.create()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            result["data_issues"]
        )

    def test_unresolved_data_rule_requires_clarification(self):

        self.response["data_rules"][0][
            "null_handling"
        ] = "unresolved"

        result = self.create()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

    def test_documented_zero_rule_conflict_detected(self):

        self.prepared_dataset["dataset_schema"][
            "MEASUREMENTS"
        ]["ORIGINAL_LENGTH"]["zero_is_missing"] = True

        self.response["data_rules"][0][
            "zero_is_missing"
        ] = False

        result = self.create()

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


    # ========================================================
    # BLOKERING INDEN AI-KALD
    # ========================================================

    def test_unresolved_dataset_blocks_ai_call(self):

        self.prepared_dataset["unresolved"] = [
            "Alternativ feltbinding er ikke afklaret.",
        ]

        result = self.create()

        self.request.assert_not_called()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertFalse(
            result["specification_generated"]
        )

        self.assertIsNone(
            result["specification"]
        )

        self.assertEqual(
            result["ai_calls"],
            0,
        )

    def test_missing_dataset_schema_blocks_ai_call(self):

        self.prepared_dataset["dataset_schema"] = {}

        result = self.create()

        self.request.assert_not_called()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertIsNone(
            result["specification"]
        )

    def test_mismatching_question_blocks_ai_call(self):

        with patch.object(
            ai_review,
            "_request_json",
        ) as request:

            with self.assertRaises(
                AnalysisSpecificationError
            ):

                create_analysis_specification(
                    question="Et andet spoergsmaal.",
                    binding_plan=self.binding_plan,
                    prepared_dataset=self.prepared_dataset,
                )

        request.assert_not_called()

    def test_mismatching_project_blocks_ai_call(self):

        self.prepared_dataset["project_id"] = "VOTHER"

        with patch.object(
            ai_review,
            "_request_json",
        ) as request:

            with self.assertRaises(
                AnalysisSpecificationError
            ):

                create_analysis_specification(
                    **self.arguments()
                )

        request.assert_not_called()

    def test_invalid_contract_fingerprint_blocks_ai_call(self):

        self.binding_plan[
            "result_contract_fingerprint"
        ] = "invalid"

        with patch.object(
            ai_review,
            "_request_json",
        ) as request:

            with self.assertRaises(
                AnalysisSpecificationError
            ):

                create_analysis_specification(
                    **self.arguments()
                )

        request.assert_not_called()


    # ========================================================
    # BESKYTTELSE MOD UGYLDIGE AI-SVAR
    # ========================================================

    def test_missing_response_key_is_rejected(self):

        del self.response["criteria"]

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

    def test_ai_contract_modification_is_rejected(self):

        self.response["result_contract"] = deepcopy(
            self.binding_plan["result_contract"]
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

    def test_ai_dataset_modification_is_rejected(self):

        self.response["dataset_schema"] = deepcopy(
            self.prepared_dataset["dataset_schema"]
        )

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

    def test_ai_approval_flag_is_rejected(self):

        self.response["business_meaning_verified"] = True

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

    def test_ai_generated_code_is_rejected(self):

        self.response["code"] = "result = []"

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

    def test_unknown_source_field_is_rejected(self):

        self.response["criteria"][0][
            "source_fields"
        ].append("MEASUREMENTS.UNKNOWN")

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

    def test_unknown_parameter_reference_is_rejected(self):

        self.response["criteria"][0][
            "parameters"
        ].append("unknown")

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

    def test_invalid_parameter_value_is_rejected(self):

        self.response["parameters"]["threshold"] = "-1"

        with self.assertRaises(
            AnalysisParameterContractError
        ):

            self.create()

    def test_missing_parameter_value_is_rejected(self):

        self.response["parameters"] = {}

        with self.assertRaises(
            AnalysisParameterContractError
        ):

            self.create()

    def test_invalid_null_handling_is_rejected(self):

        self.response["data_rules"][0][
            "null_handling"
        ] = "replace_with_zero"

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()


    # ========================================================
    # AFGRAENSNING AF AI-KONTEKST
    # ========================================================

    def test_only_allowed_context_fields_are_sent(self):

        result = self.create()

        payload = self.request.call_args.kwargs[
            "payload"
        ]

        self.assertEqual(
            set(payload),
            {
                "question",
                "goal",
                "source_operations",
                "dataset_schema",
                "evidence",
                "result_contract",
                "caveats",
                "source_unresolved",
            },
        )

        self.assertEqual(
            result["planning_context_fingerprint"],
            fingerprint(payload),
        )

    def test_unrelated_binding_plan_fields_not_sent(self):

        self.binding_plan["unrelated_data"] = {
            "code": "result = []",
            "actual_result": ["NOT_FOR_AI"],
            "previous_expectations": ["NOT_FOR_AI"],
        }

        self.create()

        payload = self.request.call_args.kwargs[
            "payload"
        ]

        self.assertNotIn(
            "unrelated_data",
            payload,
        )

        self.assertNotIn(
            "code",
            payload,
        )

        self.assertNotIn(
            "actual_result",
            payload,
        )

    def test_production_rows_not_sent(self):

        self.prepared_dataset["data"] = {
            "MEASUREMENTS": [
                {
                    "ROWNUMBER": "PRIVATE_TEST_ROW",
                    "IDENTIFIER": "NOT_FOR_AI",
                },
            ],
        }

        self.create()

        payload = self.request.call_args.kwargs[
            "payload"
        ]

        self.assertNotIn(
            "data",
            payload,
        )

    def test_result_contract_sent_unchanged(self):

        self.create()

        payload = self.request.call_args.kwargs[
            "payload"
        ]

        self.assertEqual(
            payload["result_contract"],
            self.binding_plan["result_contract"],
        )

    def test_schema_sent_unchanged(self):

        self.create()

        payload = self.request.call_args.kwargs[
            "payload"
        ]

        self.assertEqual(
            payload["dataset_schema"],
            self.prepared_dataset["dataset_schema"],
        )


    # ========================================================
    # INTEGRITET OG SPORBARHED
    # ========================================================

    def test_original_inputs_remain_unchanged(self):

        before = fingerprint(
            self.arguments()
        )

        self.create()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_ai_response_remains_unchanged(self):

        before = fingerprint(self.response)

        self.create()

        self.assertEqual(
            before,
            fingerprint(self.response),
        )

    def test_specification_fingerprint_is_consistent(self):

        result = self.create()

        self.assertEqual(
            result["specification_fingerprint"],
            fingerprint(result["specification"]),
        )

    def test_original_input_fingerprint_is_consistent(self):

        result = self.create()

        self.assertEqual(
            result["original_input_fingerprint"],
            fingerprint(self.arguments()),
        )

    def test_ai_response_fingerprint_is_consistent(self):

        result = self.create()

        self.assertEqual(
            result["ai_response_fingerprint"],
            fingerprint(self.response),
        )

    def test_ai_metadata_is_preserved(self):

        result = self.create()

        self.assertEqual(
            result["planning_metadata"],
            self.metadata,
        )

        self.assertEqual(
            result["ai_seconds"],
            0.125,
        )

        self.assertEqual(
            result["ai_calls"],
            1,
        )

    def test_contract_fingerprint_is_preserved(self):

        result = self.create()

        self.assertEqual(
            result["result_contract_fingerprint"],
            self.binding_plan[
                "result_contract_fingerprint"
            ],
        )

    def test_specification_version_is_reported(self):

        result = self.create()

        self.assertEqual(
            result["specification_version"],
            SPECIFICATION_VERSION,
        )

    def test_automatic_approval_is_blocked(self):

        result = self.create()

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


    # ========================================================
    # FEJLHAANDTERING OG MANGLENDE FALLBACK
    # ========================================================

    def test_ai_request_failure_propagates(self):

        with patch.object(
            ai_review,
            "_request_json",
            side_effect=RuntimeError(
                "Simuleret AI-kommunikationsfejl."
            ),
        ) as request:

            with self.assertRaisesRegex(
                RuntimeError,
                "Simuleret AI-kommunikationsfejl",
            ):

                create_analysis_specification(
                    **self.arguments()
                )

        request.assert_called_once()

    def test_invalid_ai_response_has_no_retry(self):

        broken_response = deepcopy(self.response)

        del broken_response["data_rules"]

        with patch.object(
            ai_review,
            "_request_json",
            return_value=(
                broken_response,
                self.metadata,
            ),
        ) as request:

            with self.assertRaises(
                AnalysisSpecificationError
            ):

                create_analysis_specification(
                    **self.arguments()
                )

        request.assert_called_once()

    def test_failed_validation_preserves_original_input(self):

        before = fingerprint(
            self.arguments()
        )

        self.response["criteria"][0][
            "source_fields"
        ] = ["MEASUREMENTS.UNKNOWN"]

        with self.assertRaises(
            AnalysisSpecificationError
        ):

            self.create()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )


if __name__ == "__main__":

    unittest.main()
