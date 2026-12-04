"""Regressionstests for deterministisk revision af testfacit.

Ansvar:
    Kontrollere revision af tidligere AI-genererede facit.
    Kontrollere baade tidligere bestaaede og fejlede tests.
    Kontrollere integritet og parameterdaekning.
    Bevare oprindelige kandidater og faglige kontrakter.

Ingen eksterne AI-kald eller databaseadgang.
Sandbox-eksekveringer simuleres.
"""

import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_method_revision as revision,
    roerbot_analysis_method_validation as validation,
    roerbot_analysis_control_planner as planner,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.tests import (
    test_roerbot_control_revision as revision_tests,
)


# ============================================================
# FAELLES TESTGRUNDLAG
# ============================================================

class ExpectationRevisionTests(unittest.TestCase):

    def setUp(self):

        fixture = revision_tests.ControlRevisionTests(
            methodName="test_deterministic_revision_context_accepted"
        )

        fixture.setUp()

        self.fixture = fixture
        self.schema = deepcopy(fixture.schema)
        self.control = deepcopy(fixture.control)
        self.program = deepcopy(fixture.program)
        self.review = deepcopy(fixture.review)
        self.cases = deepcopy(fixture.cases)
        self.question = fixture.question

        self.result_contract = deepcopy(
            fixture.result_contract
        )

        self.parameter_contract = deepcopy(
            fixture.parameter_contract
        )

        # Opret en tidligere AI-genereret testpakke
        # med gyldig parameterdaekning, men to
        # fagligt forkerte testfacit.
        #
        # normal_case:
        #   AI-facit: 1
        #   Program: 1
        #   Kontrol: 1 og 2
        #
        # boundary_case:
        #   AI-facit: 1 og 2
        #   Program: 2
        #   Kontrol: 2
        #
        # empty_case:
        #   Alle returnerer tom liste.

        self.cases[0]["expected_result"] = [
            {"amount": "1"},
        ]

        self.cases[1]["expected_result"] = [
            {"amount": "1"},
            {"amount": "2"},
        ]

        self.build_legacy_validation()


    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    def legacy_execution(self, **kwargs):

        result = (
            self.fixture.fixture.successful_execution(
                **kwargs
            )
        )

        # Programmet returnerer et forkert resultat
        # ved threshold 0, men dette svarer til
        # det oprindelige AI-genererede testfacit.

        if (
            kwargs["data"]["MEASUREMENTS"]
            and kwargs["parameters"]["threshold"] == "0"
        ):

            result["result"] = [
                {"amount": "1"},
            ]

        return result

    def build_legacy_validation(self):

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=self.legacy_execution,
        ):

            report = validation.validate_analysis_method(
                code=self.program["code"],
                test_cases=self.cases,
                result_contract=self.result_contract,
                parameter_contract=self.parameter_contract,
            )

        self.review["status"] = (
            "method_validation_failed"
        )

        self.review["validation"] = report

        self.review["test_design"][
            "test_cases"
        ] = deepcopy(self.cases)

        self.review["test_design"][
            "test_suite_fingerprint"
        ] = fingerprint(self.cases)

        self.assertFalse(
            report["all_tests_passed"]
        )

    def arguments(self):

        return {
            "question": self.question,
            "dataset_schema": self.schema,
            "evidence": [],
            "program": self.program,
            "review": self.review,
            "control_plan": self.control,
        }

    def propose(self, **overrides):

        arguments = self.arguments()

        arguments.update(overrides)

        return (
            revision.recalculate_test_expectations_deterministically(
                **arguments
            )
        )


    # ========================================================
    # DETERMINISTISK REVISION
    # ========================================================

    def test_original_validation_has_two_passes(self):

        report = self.review["validation"]

        self.assertEqual(
            report["passed_count"],
            2,
        )

        self.assertEqual(
            report["failed_count"],
            1,
        )

        self.assertTrue(
            report["results"][0]["passed"]
        )

        self.assertFalse(
            report["results"][1]["passed"]
        )

    def test_revision_proposal_is_created(self):

        result = self.propose()

        self.assertEqual(
            result["status"],
            "revision_proposed",
        )

        self.assertEqual(
            result["expectation_source"],
            "deterministic_control_plan",
        )

        self.assertEqual(
            result["test_count"],
            3,
        )

        self.assertEqual(
            result["changed_test_count"],
            2,
        )

    def test_all_tests_are_recalculated(self):

        result = self.propose()

        self.assertEqual(
            result["selected_test_names"],
            [
                "normal_case",
                "boundary_case",
                "empty_case",
            ],
        )

        self.assertEqual(
            result["previously_failed_test_names"],
            ["boundary_case"],
        )

    def test_previously_failed_expectation_corrected(self):

        result = self.propose()

        changes = {
            item["test_name"]: item
            for item in result["changes"]
        }

        boundary = changes["boundary_case"]

        self.assertTrue(
            boundary["previously_failed"]
        )

        self.assertEqual(
            boundary["proposed_expected_result"],
            [{"amount": "2"}],
        )

        self.assertEqual(
            result["changed_previously_failed_count"],
            1,
        )

    def test_previously_passed_wrong_expectation_detected(self):

        result = self.propose()

        changes = {
            item["test_name"]: item
            for item in result["changes"]
        }

        normal = changes["normal_case"]

        self.assertFalse(
            normal["previously_failed"]
        )

        self.assertEqual(
            normal["previous_expected_result"],
            [{"amount": "1"}],
        )

        self.assertEqual(
            normal["proposed_expected_result"],
            [
                {"amount": "1"},
                {"amount": "2"},
            ],
        )

        self.assertEqual(
            result["changed_previously_passed_count"],
            1,
        )

    def test_unchanged_expectation_is_preserved(self):

        result = self.propose()

        self.assertEqual(
            result["proposed_test_cases"][2],
            self.cases[2],
        )

        self.assertNotIn(
            "empty_case",
            [
                item["test_name"]
                for item in result["changes"]
            ],
        )

    def test_no_progress_when_expectations_are_correct(self):

        self.cases[0]["expected_result"] = [
            {"amount": "1"},
            {"amount": "2"},
        ]

        self.cases[1]["expected_result"] = [
            {"amount": "2"},
        ]

        # Programmet fejler stadig normal_case,
        # men begge testfacit er nu korrekte.

        self.build_legacy_validation()

        result = self.propose()

        self.assertEqual(
            result["status"],
            "recalculation_no_progress",
        )

        self.assertEqual(
            result["changed_test_count"],
            0,
        )

        self.assertEqual(
            result["original_test_suite_fingerprint"],
            result["proposed_test_suite_fingerprint"],
        )


    # ========================================================
    # BEVARELSE AF OPRINDELIGT GRUNDLAG
    # ========================================================

    def test_revision_inputs_are_unchanged(self):

        before = fingerprint(
            self.arguments()
        )

        self.propose()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_only_expected_results_can_change(self):

        result = self.propose()

        original = deepcopy(self.cases)

        proposed = deepcopy(
            result["proposed_test_cases"]
        )

        for cases in (original, proposed):

            for case in cases:

                del case["expected_result"]

        self.assertEqual(
            original,
            proposed,
        )

    def test_proposal_is_independent_copy(self):

        before = fingerprint(
            self.arguments()
        )

        result = self.propose()

        result["proposed_test_cases"][0][
            "expected_result"
        ] = []

        result["changes"][0][
            "previous_expected_result"
        ] = []

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_parameter_coverage_preserved(self):

        result = self.propose()

        self.assertIn(
            "threshold",
            result["parameter_coverage"],
        )

        self.assertNotEqual(
            result["proposed_test_cases"][0][
                "expected_result"
            ],
            result["proposed_test_cases"][1][
                "expected_result"
            ],
        )

    def test_proposal_fingerprints_are_consistent(self):

        result = self.propose()

        self.assertEqual(
            result["original_test_suite_fingerprint"],
            fingerprint(self.cases),
        )

        self.assertEqual(
            result["proposed_test_suite_fingerprint"],
            fingerprint(
                result["proposed_test_cases"]
            ),
        )

        self.assertEqual(
            result["control_plan_fingerprint"],
            fingerprint(self.control),
        )

        self.assertEqual(
            result["original_input_fingerprint"],
            fingerprint(self.arguments()),
        )

        self.assertEqual(
            result["result_contract_fingerprint"],
            self.program["result_contract_fingerprint"],
        )

        self.assertEqual(
            result["parameter_contract_fingerprint"],
            self.program["parameter_contract_fingerprint"],
        )

    def test_individual_change_fingerprints_are_consistent(self):

        result = self.propose()

        for change in result["changes"]:

            with self.subTest(
                name=change["test_name"]
            ):

                self.assertEqual(
                    change["previous_fingerprint"],
                    fingerprint(
                        change["previous_expected_result"]
                    ),
                )

                self.assertEqual(
                    change["proposed_fingerprint"],
                    fingerprint(
                        change["proposed_expected_result"]
                    ),
                )


    # ========================================================
    # UAFHAENGIGHED OG BESKYTTELSE
    # ========================================================

    def test_revision_calls_neither_ai_nor_sandbox(self):

        with (
            patch.object(
                revision,
                "_request_json",
            ) as revision_ai,
            patch.object(
                planner,
                "_request_json",
            ) as planner_ai,
            patch.object(
                validation,
                "execute_analysis",
            ) as sandbox,
        ):

            result = self.propose()

        revision_ai.assert_not_called()
        planner_ai.assert_not_called()
        sandbox.assert_not_called()

        self.assertEqual(
            result["ai_calls"],
            0,
        )

        self.assertEqual(
            result["sandbox_calls"],
            0,
        )

    def test_control_evaluator_does_not_receive_program(self):

        real_evaluate = planner.evaluate_control_plan

        with patch.object(
            planner,
            "evaluate_control_plan",
            wraps=real_evaluate,
        ) as evaluate:

            self.propose()

        self.assertEqual(
            evaluate.call_count,
            3,
        )

        for call in evaluate.call_args_list:

            self.assertEqual(
                set(call.kwargs),
                {
                    "control_plan",
                    "dataset_schema",
                    "result_contract",
                    "parameter_contract",
                    "data",
                    "parameters",
                },
            )

    def test_automatic_revision_and_memory_are_blocked(self):

        result = self.propose()

        for key in (
            "revision_verified",
            "candidate_modified",
            "automatic_revision_allowed",
            "method_memory_allowed",
            "business_meaning_verified",
            "production_security_approved",
        ):

            with self.subTest(flag=key):

                self.assertIs(
                    result[key],
                    False,
                )

    def test_already_deterministic_candidate_rejected(self):

        deterministic_review = deepcopy(
            self.fixture.review
        )

        with patch.object(
            planner,
            "evaluate_control_plan",
        ) as evaluate:

            with self.assertRaisesRegex(
                revision.AnalysisMethodRevisionError,
                "allerede valideret",
            ):

                self.propose(
                    review=deterministic_review
                )

        evaluate.assert_not_called()


    # ========================================================
    # FEJLHAANDTERING OG INTEGRITET
    # ========================================================

    def test_invalid_original_fingerprint_is_rejected(self):

        self.review["test_design"][
            "test_suite_fingerprint"
        ] = "invalid"

        with patch.object(
            planner,
            "evaluate_control_plan",
        ) as evaluate:

            with self.assertRaises(
                revision.AnalysisMethodRevisionError
            ):

                self.propose()

        evaluate.assert_not_called()

    def test_invalid_control_plan_is_rejected(self):

        broken = deepcopy(self.control)

        broken["predicate"] = {
            "operator": "unknown_operator",
        }

        with (
            patch.object(
                revision,
                "_request_json",
            ) as request,
            patch.object(
                validation,
                "execute_analysis",
            ) as sandbox,
        ):

            with self.assertRaises(
                revision.AnalysisMethodRevisionError
            ):

                self.propose(
                    control_plan=broken
                )

        request.assert_not_called()
        sandbox.assert_not_called()

    def test_failed_control_calculation_has_no_fallback(self):

        with (
            patch.object(
                planner,
                "evaluate_control_plan",
                side_effect=ValueError(
                    "Simuleret kontrolfejl."
                ),
            ),
            patch.object(
                revision,
                "_request_json",
            ) as request,
            patch.object(
                validation,
                "execute_analysis",
            ) as sandbox,
        ):

            with self.assertRaises(
                revision.AnalysisMethodRevisionError
            ):

                self.propose()

        request.assert_not_called()
        sandbox.assert_not_called()

    def test_tampered_control_metadata_is_rejected(self):

        real_prepare = (
            validation.prepare_control_expectations
        )

        fields = (
            "control_plan_fingerprint",
            "original_test_suite_fingerprint",
            "effective_test_suite_fingerprint",
            "dataset_schema_fingerprint",
            "result_contract_fingerprint",
            "parameter_contract_fingerprint",
        )

        for field in fields:

            with self.subTest(field=field):

                def tampered(**kwargs):

                    result = real_prepare(
                        **kwargs
                    )

                    result[field] = "invalid"

                    return result

                with patch.object(
                    validation,
                    "prepare_control_expectations",
                    side_effect=tampered,
                ):

                    with self.assertRaises(
                        revision.AnalysisMethodRevisionError
                    ):

                        self.propose()

    def test_tampered_comparison_is_rejected(self):

        real_prepare = (
            validation.prepare_control_expectations
        )

        def tampered(**kwargs):

            result = real_prepare(
                **kwargs
            )

            result["comparisons"][0][
                "deterministic_expected_result"
            ] = []

            return result

        with patch.object(
            validation,
            "prepare_control_expectations",
            side_effect=tampered,
        ):

            with self.assertRaises(
                revision.AnalysisMethodRevisionError
            ):

                self.propose()


    # ========================================================
    # EFTERFOELGENDE METODEVALIDERING
    # ========================================================

    def test_revision_exposes_previously_hidden_program_error(self):

        proposal = self.propose()

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=self.legacy_execution,
        ):

            result = validation.validate_analysis_method(
                code=self.program["code"],
                test_cases=self.cases,
                result_contract=self.result_contract,
                parameter_contract=self.parameter_contract,
                control_plan=self.control,
                dataset_schema=self.schema,
            )

        # Tidligere bestod normal_case og boundary_case
        # fejlede. Efter deterministisk kontrol er
        # situationen omvendt.

        self.assertTrue(
            self.review["validation"]["results"][0]["passed"]
        )

        self.assertFalse(
            self.review["validation"]["results"][1]["passed"]
        )

        self.assertFalse(
            result["results"][0]["passed"]
        )

        self.assertTrue(
            result["results"][1]["passed"]
        )

        self.assertFalse(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["test_suite_fingerprint"],
            proposal["proposed_test_suite_fingerprint"],
        )

    def test_corrected_program_passes_revised_expectations(self):

        proposal = self.propose()

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=(
                self.fixture.fixture.successful_execution
            ),
        ):

            result = validation.validate_analysis_method(
                code=self.program["code"],
                test_cases=self.cases,
                result_contract=self.result_contract,
                parameter_contract=self.parameter_contract,
                control_plan=self.control,
                dataset_schema=self.schema,
            )

        self.assertTrue(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["passed_count"],
            3,
        )

        self.assertEqual(
            result["test_suite_fingerprint"],
            proposal["proposed_test_suite_fingerprint"],
        )

        self.assertFalse(
            result["method_memory_allowed"]
        )


if __name__ == "__main__":

    unittest.main()
