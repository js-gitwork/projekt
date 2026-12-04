"""Regressionstests for deterministisk metoderevision.

Ansvar:
    Kontrollere sammenhaengen mellem oprindeligt
    testdesign og deterministiske testfacit.

    Kontrollere integriteten af revisionsgrundlaget.

    Tillade AI-baseret fejldiagnose, men blokere
    AI-baseret genberegning af deterministiske facit.

Ingen eksterne AI-kald eller databaseadgang.
Sandbox-eksekveringer simuleres.
"""

import hashlib
import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_method_revision as revision,
)

from projektstyring.backend import (
    roerbot_analysis_method_validation as validation,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.backend.roerbot_analysis_result_contract import (
    result_contract_fingerprint,
)

from projektstyring.backend.roerbot_analysis_parameter_contract import (
    parameter_contract_fingerprint,
)

from projektstyring.tests import (
    test_roerbot_control_integration as integration,
)


# ============================================================
# FAELLES TESTGRUNDLAG
# ============================================================

class ControlRevisionTests(unittest.TestCase):

    def setUp(self):

        # Genbrug det eksisterende syntetiske testgrundlag.
        # Undgaa arv af testklassen, da det ville medfoere
        # gentagen eksekvering af integrationstestene.

        fixture = integration.ControlIntegrationTests(
            methodName="test_integrated_validation_passes"
        )

        fixture.setUp()

        self.fixture = fixture
        self.schema = deepcopy(fixture.schema)
        self.control = deepcopy(fixture.control)
        self.cases = deepcopy(fixture.cases)

        self.result_contract = deepcopy(
            fixture.result_contract
        )

        self.parameter_contract = deepcopy(
            fixture.parameter_contract
        )

        self.question = (
            "Hvilke maengder overstiger graensevaerdien?"
        )

        self.evidence = []

        code = "result = []"

        code_hash = hashlib.sha256(
            code.encode("utf-8")
        ).hexdigest()

        result_hash = result_contract_fingerprint(
            self.result_contract
        )

        parameter_hash = parameter_contract_fingerprint(
            self.parameter_contract
        )

        self.program = {
            "status": "ready",
            "question": self.question,
            "code": code,
            "code_fingerprint": code_hash,
            "method": "Find maengder over graensen.",
            "assumptions": [],
            "required_fields": {
                "MEASUREMENTS": [
                    "ROWNUMBER",
                    "AMOUNT",
                ],
            },
            "result_contract": deepcopy(
                self.result_contract
            ),
            "parameter_contract": deepcopy(
                self.parameter_contract
            ),
            "result_contract_fingerprint": result_hash,
            "parameter_contract_fingerprint": parameter_hash,
        }

        def incorrect_execution(**kwargs):

            result = fixture.successful_execution(
                **kwargs
            )

            # Simuler et program, som altid returnerer
            # en tom liste.

            result["result"] = []

            return result

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=incorrect_execution,
        ):

            self.validation = (
                validation.validate_analysis_method(
                    code=code,
                    test_cases=self.cases,
                    control_plan=self.control,
                    dataset_schema=self.schema,
                    result_contract=self.result_contract,
                    parameter_contract=self.parameter_contract,
                )
            )

        self.review = {
            "status": "method_validation_failed",
            "code_fingerprint": code_hash,
            "result_contract_fingerprint": result_hash,
            "parameter_contract_fingerprint": parameter_hash,
            "test_design": {
                "status": "ready",
                "test_cases": deepcopy(self.cases),
                "test_suite_fingerprint": fingerprint(
                    self.cases
                ),
                "result_contract_fingerprint": result_hash,
                "parameter_contract_fingerprint": parameter_hash,
            },
            "validation": deepcopy(self.validation),
        }

        self.assertEqual(
            self.validation["failed_count"],
            2,
        )


    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    def arguments(self):

        return {
            "question": self.question,
            "dataset_schema": self.schema,
            "evidence": self.evidence,
            "program": self.program,
            "review": self.review,
        }

    def prepare(self):

        return revision.prepare_revision_context(
            **self.arguments()
        )

    def control_expectations(self):

        return self.review[
            "validation"
        ]["control_expectations"]

    def diagnosis_response(self):

        return {
            "diagnoses": [
                {
                    "test_name": name,
                    "classification": "program_error",
                    "reason": (
                        "Programmet returnerer altid "
                        "en tom liste."
                    ),
                    "recommended_action": (
                        "Ret programmets filtrering."
                    ),
                }
                for name in (
                    "normal_case",
                    "boundary_case",
                )
            ],
            "additional_program_issues": [],
            "overall_recommendation": (
                "Ret analyseprogrammet. "
                "Bevar kontrolfacit."
            ),
        }


    # ========================================================
    # REVISIONENS TESTGRUNDLAG
    # ========================================================

    def test_deterministic_revision_context_accepted(self):

        context = self.prepare()

        self.assertTrue(
            context["deterministic_control_applied"]
        )

        self.assertEqual(
            context["expectation_source"],
            "deterministic_control_plan",
        )

    def test_failed_tests_identified(self):

        context = self.prepare()

        self.assertEqual(
            [
                case["name"]
                for case in context["failed_test_cases"]
            ],
            [
                "normal_case",
                "boundary_case",
            ],
        )

    def test_effective_expectations_used(self):

        context = self.prepare()

        boundary = context["failed_test_cases"][1]

        self.assertEqual(
            boundary["expected_result"],
            [{"amount": "2"}],
        )

        self.assertEqual(
            self.cases[1]["expected_result"],
            [
                {"amount": "1"},
                {"amount": "2"},
            ],
        )

    def test_original_and_effective_fingerprints_preserved(self):

        context = self.prepare()

        self.assertEqual(
            context["original_test_suite_fingerprint"],
            fingerprint(self.cases),
        )

        self.assertEqual(
            context["effective_test_suite_fingerprint"],
            self.validation["test_suite_fingerprint"],
        )

        self.assertNotEqual(
            context["original_test_suite_fingerprint"],
            context["effective_test_suite_fingerprint"],
        )

    def test_expectation_conflicts_preserved(self):

        context = self.prepare()

        self.assertEqual(
            context["expectation_conflict_count"],
            1,
        )

    def test_revision_inputs_are_unchanged(self):

        before = fingerprint(
            self.arguments()
        )

        self.prepare()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_revision_context_is_independent_copy(self):

        before = fingerprint(
            self.arguments()
        )

        context = self.prepare()

        context["failed_test_cases"][0][
            "expected_result"
        ] = []

        context["program"]["code"] = (
            "result = None"
        )

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_context_preparation_calls_neither_ai_nor_sandbox(self):

        with (
            patch.object(
                revision,
                "_request_json",
            ) as request,
            patch.object(
                validation,
                "execute_analysis",
            ) as execute,
        ):

            self.prepare()

        request.assert_not_called()
        execute.assert_not_called()


    # ========================================================
    # INTEGRITETSKONTROL
    # ========================================================

    def test_original_fingerprint_mismatch_rejected(self):

        self.review["test_design"][
            "test_suite_fingerprint"
        ] = "invalid"

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_effective_fingerprint_mismatch_rejected(self):

        self.review["validation"][
            "test_suite_fingerprint"
        ] = "invalid"

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_control_plan_fingerprint_mismatch_rejected(self):

        self.review["validation"][
            "control_plan_fingerprint"
        ] = "invalid"

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_schema_fingerprint_mismatch_rejected(self):

        self.control_expectations()[
            "dataset_schema_fingerprint"
        ] = "invalid"

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_result_contract_fingerprint_mismatch_rejected(self):

        self.control_expectations()[
            "result_contract_fingerprint"
        ] = "invalid"

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_parameter_contract_fingerprint_mismatch_rejected(self):

        self.control_expectations()[
            "parameter_contract_fingerprint"
        ] = "invalid"

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_effective_test_data_change_rejected(self):

        control = self.control_expectations()

        control["test_cases"][0]["data"][
            "MEASUREMENTS"
        ][0]["AMOUNT"] = "999"

        # Genberegn fingerprints for at sikre, at testen
        # kontrollerer andet end en simpel hashfejl.

        changed_hash = fingerprint(
            control["test_cases"]
        )

        control[
            "effective_test_suite_fingerprint"
        ] = changed_hash

        self.review["validation"][
            "test_suite_fingerprint"
        ] = changed_hash

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_effective_parameter_change_rejected(self):

        control = self.control_expectations()

        control["test_cases"][0]["parameters"][
            "threshold"
        ] = "100"

        changed_hash = fingerprint(
            control["test_cases"]
        )

        control[
            "effective_test_suite_fingerprint"
        ] = changed_hash

        self.review["validation"][
            "test_suite_fingerprint"
        ] = changed_hash

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_modified_comparison_rejected(self):

        self.control_expectations()[
            "comparisons"
        ][1][
            "deterministic_expected_result"
        ] = []

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_modified_conflict_count_rejected(self):

        self.review["validation"][
            "expectation_conflict_count"
        ] = 99

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_missing_comparison_rejected(self):

        self.control_expectations()[
            "comparisons"
        ].pop()

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_modified_validation_expectation_rejected(self):

        self.review["validation"][
            "results"
        ][0]["expected_result"] = []

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_modified_validation_input_fingerprint_rejected(self):

        self.review["validation"][
            "results"
        ][0]["input_fingerprint"] = "invalid"

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_incomplete_control_metadata_rejected(self):

        del self.review["validation"][
            "control_expectations"
        ]

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()

    def test_disabled_control_flag_rejected(self):

        self.review["validation"][
            "deterministic_control_applied"
        ] = False

        with self.assertRaises(
            revision.AnalysisMethodRevisionError
        ):

            self.prepare()


    # ========================================================
    # AI-FEJLDIAGNOSE OG BESKYTTELSE AF FACIT
    # ========================================================

    def test_ai_diagnosis_is_allowed(self):

        with patch.object(
            revision,
            "_request_json",
            return_value=(
                self.diagnosis_response(),
                {"ai_calls": 1},
            ),
        ) as request:

            result = (
                revision.diagnose_analysis_method_failure(
                    **self.arguments()
                )
            )

        request.assert_called_once()

        self.assertEqual(
            result["status"],
            "diagnosis_completed",
        )

        self.assertEqual(
            result["failed_test_count"],
            2,
        )

        self.assertEqual(
            result["classification_counts"],
            {"program_error": 2},
        )

    def test_ai_diagnosis_receives_deterministic_expectations(self):

        with patch.object(
            revision,
            "_request_json",
            return_value=(
                self.diagnosis_response(),
                {"ai_calls": 1},
            ),
        ) as request:

            revision.diagnose_analysis_method_failure(
                **self.arguments()
            )

        payload = request.call_args.kwargs[
            "payload"
        ]

        self.assertTrue(
            payload["deterministic_control_applied"]
        )

        self.assertEqual(
            payload["expectation_source"],
            "deterministic_control_plan",
        )

        self.assertEqual(
            payload["failed_test_cases"][1][
                "expected_result"
            ],
            [{"amount": "2"}],
        )

    def test_ai_diagnosis_cannot_modify_candidate(self):

        before = fingerprint(
            self.arguments()
        )

        with patch.object(
            revision,
            "_request_json",
            return_value=(
                self.diagnosis_response(),
                {"ai_calls": 1},
            ),
        ):

            result = (
                revision.diagnose_analysis_method_failure(
                    **self.arguments()
                )
            )

        self.assertFalse(
            result["candidate_modified"]
        )

        self.assertFalse(
            result["automatic_revision_allowed"]
        )

        self.assertFalse(
            result["method_memory_allowed"]
        )

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_ai_recalculation_is_blocked(self):

        with patch.object(
            revision,
            "_request_json",
        ) as request:

            with self.assertRaisesRegex(
                revision.AnalysisMethodRevisionError,
                "AI-baseret genberegning",
            ):

                revision.recalculate_test_expectations(
                    **self.arguments(),
                    test_names=["boundary_case"],
                )

        request.assert_not_called()

    def test_blocked_recalculation_preserves_inputs(self):

        before = fingerprint(
            self.arguments()
        )

        with patch.object(
            revision,
            "_request_json",
        ) as request:

            with self.assertRaises(
                revision.AnalysisMethodRevisionError
            ):

                revision.recalculate_test_expectations(
                    **self.arguments(),
                    test_names=[
                        "normal_case",
                        "boundary_case",
                    ],
                )

        request.assert_not_called()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_invalid_revision_basis_blocks_ai_diagnosis(self):

        self.review["validation"][
            "test_suite_fingerprint"
        ] = "invalid"

        with patch.object(
            revision,
            "_request_json",
        ) as request:

            with self.assertRaises(
                revision.AnalysisMethodRevisionError
            ):

                revision.diagnose_analysis_method_failure(
                    **self.arguments()
                )

        request.assert_not_called()

    def test_diagnosis_identifies_effective_test_basis(self):

        with patch.object(
            revision,
            "_request_json",
            return_value=(
                self.diagnosis_response(),
                {"ai_calls": 1},
            ),
        ):

            result = (
                revision.diagnose_analysis_method_failure(
                    **self.arguments()
                )
            )

        self.assertTrue(
            result["deterministic_control_applied"]
        )

        self.assertEqual(
            result["expectation_source"],
            "deterministic_control_plan",
        )

        self.assertEqual(
            result["test_suite_fingerprint"],
            self.validation["test_suite_fingerprint"],
        )

        self.assertEqual(
            result["effective_test_suite_fingerprint"],
            self.validation["test_suite_fingerprint"],
        )

        self.assertEqual(
            result["original_test_suite_fingerprint"],
            fingerprint(self.cases),
        )

        self.assertEqual(
            result["control_plan_fingerprint"],
            fingerprint(self.control),
        )

        self.assertEqual(
            result["expectation_conflict_count"],
            1,
        )

        self.assertNotEqual(
            result["original_test_suite_fingerprint"],
            result["effective_test_suite_fingerprint"],
        )

    # ========================================================
    # BAGUDKOMPATIBILITET
    # ========================================================

    def test_legacy_revision_context_is_supported(self):

        cases = deepcopy(self.cases)

        # Korrekt parameterdaekning for den gamle
        # valideringsvej uden kontrolplan.

        cases[1]["expected_result"] = [
            {"amount": "2"},
        ]

        def incorrect_execution(**kwargs):

            result = (
                self.fixture.successful_execution(
                    **kwargs
                )
            )

            result["result"] = []

            return result

        with patch.object(
            validation,
            "execute_analysis",
            side_effect=incorrect_execution,
        ):

            legacy_validation = (
                validation.validate_analysis_method(
                    code=self.program["code"],
                    test_cases=cases,
                    result_contract=self.result_contract,
                    parameter_contract=self.parameter_contract,
                )
            )

        self.review["test_design"][
            "test_cases"
        ] = cases

        self.review["test_design"][
            "test_suite_fingerprint"
        ] = fingerprint(cases)

        self.review[
            "validation"
        ] = legacy_validation

        context = self.prepare()

        self.assertNotIn(
            "deterministic_control_applied",
            context,
        )

        self.assertEqual(
            len(context["failed_test_cases"]),
            2,
        )


if __name__ == "__main__":

    unittest.main()
