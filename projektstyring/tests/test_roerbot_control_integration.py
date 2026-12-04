"""Regressionstests for deterministisk metodevalidering.

Ansvar:
    Kontrollere integrationen mellem ControlPlanner
    og MethodValidation.

    Kontrollere bevarelse af oprindelige testfacit,
    integritet, parameterdaekning og blokering af
    programeksekvering ved ugyldige kontrolberegninger.

Ingen eksterne AI-kald eller databaseadgang.
Sandbox-eksekveringer simuleres.
"""

import hashlib
import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_method_validation as validation,
)

from projektstyring.backend import (
    roerbot_analysis_control_planner as planner,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    prepare_control_expectations,
    validate_analysis_method,
    fingerprint,
    AnalysisMethodValidationError,
)


# ============================================================
# FAELLES TESTGRUNDLAG
# ============================================================

class ControlIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.schema = {
            "MEASUREMENTS": {
                "ROWNUMBER": {
                    "type": "string",
                },
                "AMOUNT": {
                    "type": "decimal_string_or_null",
                },
            },
        }

        self.result_contract = {
            "version": 1,
            "kind": "records",
            "description": "Maengder over en graense.",
            "fields": [
                {
                    "name": "amount",
                    "description": "Registreret maengde",
                    "type": "decimal",
                    "nullable": False,
                    "unit": None,
                },
            ],
            "identity_fields": [],
            "group_by": [],
            "ordering": {
                "mode": "unordered",
                "keys": [],
            },
        }

        self.parameter_contract = {
            "version": 1,
            "parameters": [
                {
                    "name": "threshold",
                    "description": "Graense",
                    "type": "decimal",
                    "unit": None,
                    "minimum": "0",
                    "maximum": None,
                    "allowed_values": [],
                },
            ],
        }

        amount = {
            "operator": "field",
            "name": "AMOUNT",
        }

        self.control = {
            "version": 1,
            "status": "ready",
            "table": "MEASUREMENTS",
            "predicate": {
                "operator": "and",
                "operands": [
                    {
                        "operator": "not",
                        "operand": {
                            "operator": "is_null",
                            "operand": deepcopy(amount),
                        },
                    },
                    {
                        "operator": "gt",
                        "comparison_type": "decimal",
                        "left": deepcopy(amount),
                        "right": {
                            "operator": "parameter",
                            "name": "threshold",
                        },
                    },
                ],
            },
            "projection": {
                "amount": deepcopy(amount),
            },
            "assumptions": [],
            "unresolved": [],
        }

        rows = [
            {
                "ROWNUMBER": "1",
                "AMOUNT": "1",
            },
            {
                "ROWNUMBER": "2",
                "AMOUNT": "2",
            },
            {
                "ROWNUMBER": "3",
                "AMOUNT": None,
            },
        ]

        self.cases = [
            {
                "name": "normal_case",
                "category": "normal",
                "description": "Maengder over graensen.",
                "data": {
                    "MEASUREMENTS": deepcopy(rows),
                },
                "parameters": {
                    "threshold": "0",
                },
                "expected_result": [
                    {"amount": "1"},
                    {"amount": "2"},
                ],
            },
            {
                "name": "boundary_case",
                "category": "boundary",
                "description": "Eksakt graensevaerdi.",
                "data": {
                    "MEASUREMENTS": deepcopy(rows),
                },
                "parameters": {
                    "threshold": "1",
                },

                # Bevidst forkert AI-facit.
                "expected_result": [
                    {"amount": "1"},
                    {"amount": "2"},
                ],
            },
            {
                "name": "empty_case",
                "category": "empty",
                "description": "Tomt datagrundlag.",
                "data": {
                    "MEASUREMENTS": [],
                },
                "parameters": {
                    "threshold": "1",
                },
                "expected_result": [],
            },
        ]

        self.code = "result = []"

    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    def prepare(self):

        return prepare_control_expectations(
            test_cases=self.cases,
            control_plan=self.control,
            dataset_schema=self.schema,
            result_contract=self.result_contract,
            parameter_contract=self.parameter_contract,
        )

    def validate(self, **overrides):

        arguments = {
            "code": self.code,
            "test_cases": self.cases,
            "control_plan": self.control,
            "dataset_schema": self.schema,
            "result_contract": self.result_contract,
            "parameter_contract": self.parameter_contract,
        }

        arguments.update(overrides)

        return validate_analysis_method(
            **arguments
        )

    def successful_execution(
        self,
        *,
        code,
        data,
        parameters,
    ):
        """Simulerede sandbox-resultater.

        Returnerer faste testfacit for de kendte
        syntetiske scenarier.

        Udfører ikke ControlPlanners beregninger.
        """

        if not data["MEASUREMENTS"]:

            result = []

        elif parameters["threshold"] == "0":

            result = [
                {"amount": "1"},
                {"amount": "2"},
            ]

        elif parameters["threshold"] == "1":

            result = [
                {"amount": "2"},
            ]

        else:

            raise AssertionError(
                "Ukendt syntetisk testscenarie."
            )

        return {
            "execution_status": "completed",
            "result": result,
            "code_fingerprint": hashlib.sha256(
                code.encode("utf-8")
            ).hexdigest(),
            "input_fingerprint": fingerprint(data),
            "parameter_fingerprint": fingerprint(
                parameters
            ),
            "execution_fingerprint": fingerprint({
                "code": code,
                "data": data,
                "parameters": parameters,
            }),
        }


    # ========================================================
    # DETERMINISTISKE TESTFACIT
    # ========================================================

    def test_expectations_are_calculated(self):

        result = self.prepare()

        self.assertEqual(
            result["status"],
            "control_expectations_prepared",
        )

        self.assertEqual(
            result["test_count"],
            3,
        )

        self.assertEqual(
            result["matching_count"],
            2,
        )

        self.assertEqual(
            result["different_count"],
            1,
        )

        self.assertEqual(
            result["test_cases"][1]["expected_result"],
            [{"amount": "2"}],
        )

    def test_original_expectations_are_preserved(self):

        original = deepcopy(self.cases)

        result = self.prepare()

        self.assertEqual(
            self.cases,
            original,
        )

        comparison = result["comparisons"][1]

        self.assertEqual(
            comparison["original_expected_result"],
            [
                {"amount": "1"},
                {"amount": "2"},
            ],
        )

        self.assertEqual(
            comparison["deterministic_expected_result"],
            [{"amount": "2"}],
        )

        self.assertFalse(
            comparison["matches_original_expectation"]
        )

    def test_only_expectations_are_changed(self):

        result = self.prepare()

        original = deepcopy(self.cases)

        effective = deepcopy(
            result["test_cases"]
        )

        for cases in (original, effective):

            for case in cases:

                del case["expected_result"]

        self.assertEqual(
            original,
            effective,
        )

    def test_distinct_test_suite_fingerprints(self):

        result = self.prepare()

        self.assertNotEqual(
            result["original_test_suite_fingerprint"],
            result["effective_test_suite_fingerprint"],
        )

        self.assertEqual(
            result["original_test_suite_fingerprint"],
            fingerprint(self.cases),
        )

        self.assertEqual(
            result["effective_test_suite_fingerprint"],
            fingerprint(result["test_cases"]),
        )

    def test_matching_expectations_preserve_fingerprint(self):

        self.cases[1]["expected_result"] = [
            {"amount": "2"},
        ]

        result = self.prepare()

        self.assertEqual(
            result["different_count"],
            0,
        )

        self.assertEqual(
            result["original_test_suite_fingerprint"],
            result["effective_test_suite_fingerprint"],
        )

    def test_control_plan_is_not_modified(self):

        original = deepcopy(self.control)

        self.prepare()

        self.assertEqual(
            original,
            self.control,
        )

    def test_expectation_calculation_does_not_call_ai(self):

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            result = self.prepare()

        request.assert_not_called()

        self.assertEqual(
            result["ai_calls"],
            0,
        )


    # ========================================================
    # INTEGRERET METODEVALIDERING
    # ========================================================

    def test_integrated_validation_passes(self):

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=self.successful_execution,
        ) as execute:

            result = self.validate()

        self.assertTrue(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["passed_count"],
            3,
        )

        self.assertEqual(
            result["failed_count"],
            0,
        )

        self.assertEqual(
            execute.call_count,
            6,
        )

        self.assertEqual(
            result["sandbox_calls"],
            6,
        )

    def test_integrated_conflicts_are_documented(self):

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=self.successful_execution,
        ):

            result = self.validate()

        self.assertEqual(
            result["expectation_source"],
            "deterministic_control_plan",
        )

        self.assertTrue(
            result["deterministic_control_applied"]
        )

        self.assertTrue(
            result["expectation_conflicts_present"]
        )

        self.assertEqual(
            result["expectation_conflict_count"],
            1,
        )

        self.assertFalse(
            result["method_memory_allowed"]
        )

    def test_effective_fingerprint_is_used(self):

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=self.successful_execution,
        ):

            result = self.validate()

        expectations = result["control_expectations"]

        self.assertEqual(
            result["test_suite_fingerprint"],
            expectations["effective_test_suite_fingerprint"],
        )

        self.assertEqual(
            result["original_test_suite_fingerprint"],
            expectations["original_test_suite_fingerprint"],
        )

    def test_program_mismatch_is_rejected(self):

        def wrong_execution(**kwargs):

            result = self.successful_execution(
                **kwargs
            )

            if kwargs["data"]["MEASUREMENTS"]:

                result["result"] = []

            return result

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=wrong_execution,
        ):

            result = self.validate()

        self.assertFalse(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["failed_count"],
            2,
        )

        self.assertIn(
            "unexpected_result",
            result["results"][0]["issues"],
        )

    def test_original_cases_unchanged_after_validation(self):

        original = deepcopy(self.cases)

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=self.successful_execution,
        ):

            self.validate()

        self.assertEqual(
            self.cases,
            original,
        )


    # ========================================================
    # BLOKERING OG MANGLENDE FALLBACK
    # ========================================================

    def test_failed_control_calculation_blocks_sandbox(self):

        with (
            patch.object(
                planner,
                "evaluate_control_plan",
                side_effect=ValueError(
                    "Simuleret kontrolfejl."
                ),
            ),
            patch.object(
                validation,
                "execute_analysis",
            ) as execute,
        ):

            with self.assertRaises(
                AnalysisMethodValidationError
            ):

                self.validate()

        execute.assert_not_called()

    def test_missing_contract_blocks_sandbox(self):

        with patch.object(
            validation,
            "execute_analysis",
        ) as execute:

            with self.assertRaises(
                AnalysisMethodValidationError
            ):

                self.validate(
                    result_contract=None
                )

        execute.assert_not_called()

    def test_missing_schema_blocks_sandbox(self):

        with patch.object(
            validation,
            "execute_analysis",
        ) as execute:

            with self.assertRaises(
                AnalysisMethodValidationError
            ):

                self.validate(
                    dataset_schema=None
                )

        execute.assert_not_called()

    def test_schema_without_control_blocks_sandbox(self):

        with patch.object(
            validation,
            "execute_analysis",
        ) as execute:

            with self.assertRaises(
                AnalysisMethodValidationError
            ):

                self.validate(
                    control_plan=None
                )

        execute.assert_not_called()


    # ========================================================
    # INTEGRITETSKONTROL
    # ========================================================

    def test_control_integrity_mismatches_block_execution(self):

        real_evaluate = planner.evaluate_control_plan

        fields = [
            "control_plan_fingerprint",
            "dataset_schema_fingerprint",
            "data_fingerprint",
            "parameter_fingerprint",
            "result_contract_fingerprint",
            "parameter_contract_fingerprint",
            "result_fingerprint",
        ]

        for field in fields:

            with self.subTest(field=field):

                def tampered_evaluation(**kwargs):

                    result = real_evaluate(
                        **kwargs
                    )

                    result[field] = "invalid_fingerprint"

                    return result

                with (
                    patch.object(
                        planner,
                        "evaluate_control_plan",
                        side_effect=tampered_evaluation,
                    ),
                    patch.object(
                        validation,
                        "execute_analysis",
                    ) as execute,
                ):

                    with self.assertRaises(
                        AnalysisMethodValidationError
                    ):

                        self.validate()

                execute.assert_not_called()

    def test_parameter_coverage_uses_deterministic_results(self):

        # De oprindelige AI-facit er ens ved begge
        # graensevaerdier, men kontrolberegningen
        # dokumenterer den reelle forskel.

        self.assertEqual(
            self.cases[0]["expected_result"],
            self.cases[1]["expected_result"],
        )

        result = self.prepare()

        self.assertIn(
            "threshold",
            result["parameter_coverage"],
        )

        self.assertNotEqual(
            result["test_cases"][0]["expected_result"],
            result["test_cases"][1]["expected_result"],
        )

    def test_all_controls_complete_before_sandbox(self):

        events = []

        real_evaluate = planner.evaluate_control_plan

        def record_control(**kwargs):

            events.append("control")

            return real_evaluate(
                **kwargs
            )

        def record_execution(**kwargs):

            events.append("sandbox")

            return self.successful_execution(
                **kwargs
            )

        with (
            patch.object(
                planner,
                "evaluate_control_plan",
                side_effect=record_control,
            ),
            patch.object(
                validation,
                "execute_analysis",
                side_effect=record_execution,
            ),
        ):

            result = self.validate()

        self.assertTrue(
            result["all_tests_passed"]
        )

        self.assertEqual(
            events,
            ["control"] * 3 + ["sandbox"] * 6,
        )


if __name__ == "__main__":

    unittest.main()
