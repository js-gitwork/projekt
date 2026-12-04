"""Regressionstests for deklarative kontrolkandidater.

Ansvar:
    Kontrollere adskillelse mellem strukturvalidering,
    gennemfoerlighed og streng eksekveringsvalidering.

    Kontrollere kandidattilstand, strukturel revision
    og integration med AnalysisSpecification.

Ingen eksterne AI-kald eller databaseadgang.
"""

import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_control_planner as planner,
)

from projektstyring.backend.roerbot_analysis_specification import (
    prepare_analysis_specification,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.backend.roerbot_analysis_result_contract import (
    result_contract_fingerprint,
)

from projektstyring.backend.roerbot_analysis_parameter_contract import (
    analysis_parameters_fingerprint,
)

from projektstyring.tests import (
    test_roerbot_analysis_specification as specification_tests,
)


class ControlCandidateTests(unittest.TestCase):

    # ========================================================
    # FAELLES TESTGRUNDLAG
    # ========================================================

    def setUp(self):

        fixture = specification_tests.AnalysisSpecificationTests()
        fixture.setUp()

        self.specification_arguments = deepcopy(
            fixture.arguments()
        )

        self.specification = prepare_analysis_specification(
            **self.specification_arguments
        )

        specification = self.specification["specification"]

        self.question = specification["question"]

        self.schema = deepcopy(
            specification["dataset_schema"]
        )

        self.result_contract = deepcopy(
            specification["result_contract"]
        )

        self.parameter_contract = deepcopy(
            specification["parameter_contract"]
        )

        self.parameters = {
            "threshold": "1",
        }

        self.evidence = []

        difference = {
            "operator": "absolute",
            "operand": {
                "operator": "subtract",
                "left": {
                    "operator": "field",
                    "name": "ORIGINAL_LENGTH",
                },
                "right": {
                    "operator": "field",
                    "name": "MEASURED_LENGTH",
                },
            },
        }

        self.candidate = {
            "version": 1,
            "status": "ready",
            "table": "MEASUREMENTS",
            "predicate": {
                "operator": "and",
                "operands": [
                    self.non_null("ORIGINAL_LENGTH"),
                    self.non_null("MEASURED_LENGTH"),
                    {
                        "operator": "gt",
                        "comparison_type": "decimal",
                        "left": deepcopy(difference),
                        "right": {
                            "operator": "parameter",
                            "name": "threshold",
                        },
                    },
                ],
            },
            "projection": {
                "identifier": {
                    "operator": "field",
                    "name": "IDENTIFIER",
                },
                "difference": deepcopy(difference),
            },
            "assumptions": [],
            "unresolved": [],
        }

        self.metadata = {
            "ai_calls": 1,
            "ai_seconds": 0.125,
            "ai_model": "synthetic-test-model",
        }

    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    @staticmethod
    def non_null(field):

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

    def contracts(self):

        return {
            "dataset_schema": self.schema,
            "result_contract": self.result_contract,
            "parameter_contract": self.parameter_contract,
        }

    def require_identifier(self):

        for field in self.result_contract["fields"]:

            if field["name"] == "identifier":

                field["nullable"] = False

    def assess(self):

        return planner.assess_control_candidate(
            control_candidate=self.candidate,
            **self.contracts(),
        )

    def create(self, **overrides):

        arguments = {
            "question": self.question,
            "evidence": self.evidence,
            "candidate_mode": True,
            **self.contracts(),
        }

        arguments.update(overrides)

        with patch.object(
            planner,
            "_request_json",
            return_value=(
                deepcopy(self.candidate),
                deepcopy(self.metadata),
            ),
        ) as request:

            result = planner.create_control_plan(
                **arguments
            )

        self.request = request

        return result

    # ========================================================
    # STRUKTUR OG STRENG VALIDERING
    # ========================================================

    def test_valid_structure_is_accepted(self):

        result = planner.validate_control_plan_structure(
            self.candidate,
            **self.contracts(),
        )

        self.assertEqual(
            result,
            self.candidate,
        )

    def test_structure_allows_nullability_conflict(self):

        self.require_identifier()

        result = planner.validate_control_plan_structure(
            self.candidate,
            **self.contracts(),
        )

        self.assertEqual(
            result,
            self.candidate,
        )

    def test_strict_validator_rejects_nullability_conflict(self):

        self.require_identifier()

        with self.assertRaises(
            planner.AnalysisControlPlanningError
        ):

            planner.validate_control_plan(
                self.candidate,
                **self.contracts(),
            )

    def test_unknown_field_is_rejected_structurally(self):

        self.candidate["projection"]["identifier"][
            "name"
        ] = "UNKNOWN"

        with self.assertRaises(
            planner.AnalysisControlPlanningError
        ):

            planner.validate_control_plan_structure(
                self.candidate,
                **self.contracts(),
            )

    def test_unknown_comparison_type_is_rejected(self):

        self.candidate["predicate"]["operands"][2][
            "comparison_type"
        ] = "integer"

        with self.assertRaises(
            planner.AnalysisControlPlanningError
        ):

            planner.validate_control_plan_structure(
                self.candidate,
                **self.contracts(),
            )

    def test_missing_projection_is_rejected(self):

        del self.candidate["projection"]["identifier"]

        with self.assertRaises(
            planner.AnalysisControlPlanningError
        ):

            planner.validate_control_plan_structure(
                self.candidate,
                **self.contracts(),
            )

    # ========================================================
    # GENNEMFOERLIGHED
    # ========================================================

    def test_feasible_candidate_passes_strict_validation(self):

        result = self.assess()

        self.assertEqual(
            result["status"],
            "technically_feasible",
        )

        self.assertTrue(
            result["strict_validation_passed"]
        )

        self.assertEqual(
            result["feasibility"]["issues"],
            [],
        )

    def test_nullability_conflict_is_reported(self):

        self.require_identifier()

        result = self.assess()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertFalse(
            result["strict_validation_passed"]
        )

        self.assertTrue(
            any(
                issue["code"] == "NULLABILITY_CONFLICT"
                and issue["field"] == "identifier"
                for issue in result["feasibility"]["issues"]
            )
        )

    def test_unguarded_predicate_is_reported(self):

        self.candidate["predicate"] = deepcopy(
            self.candidate["predicate"]["operands"][2]
        )

        result = self.assess()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertFalse(
            result["feasibility"]["predicate_valid"]
        )

        self.assertTrue(
            any(
                issue["code"] == "INVALID_PREDICATE"
                for issue in result["feasibility"]["issues"]
            )
        )

    def test_non_null_guarantees_are_preserved(self):

        result = self.assess()

        self.assertEqual(
            set(
                result["feasibility"][
                    "guaranteed_non_null_fields"
                ]
            ),
            {
                "ORIGINAL_LENGTH",
                "MEASURED_LENGTH",
            },
        )

    def test_insufficient_evidence_is_not_assessed(self):

        self.candidate.update({
            "status": "insufficient_evidence",
            "table": None,
            "predicate": None,
            "projection": {},
            "unresolved": [
                "Faglig afklaring mangler.",
            ],
        })

        result = self.assess()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertIsNone(
            result["feasibility"]
        )

        self.assertFalse(
            result["feasibility_assessed"]
        )

    def test_unsupported_candidate_is_not_assessed(self):

        self.candidate.update({
            "status": "unsupported",
            "table": None,
            "predicate": None,
            "projection": {},
            "unresolved": [
                "Beregningen kraever aggregering.",
            ],
        })

        result = self.assess()

        self.assertEqual(
            result["status"],
            "unsupported",
        )

        self.assertIsNone(
            result["feasibility"]
        )

    # ========================================================
    # KANDIDATTILSTAND
    # ========================================================

    def test_candidate_mode_returns_candidate_not_plan(self):

        result = self.create()

        self.assertIn(
            "control_candidate",
            result,
        )

        self.assertNotIn(
            "control_plan",
            result,
        )

        self.assertTrue(
            result["candidate_mode"]
        )

    def test_default_mode_returns_control_plan(self):

        result = self.create(
            candidate_mode=False
        )

        self.assertIn(
            "control_plan",
            result,
        )

        self.assertEqual(
            result["status"],
            "ready",
        )

    def test_invalid_candidate_mode_is_rejected(self):

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            with self.assertRaises(
                planner.AnalysisControlPlanningError
            ):

                planner.create_control_plan(
                    question=self.question,
                    evidence=self.evidence,
                    candidate_mode="true",
                    **self.contracts(),
                )

        request.assert_not_called()

    def test_valid_candidate_requires_one_ai_call(self):

        result = self.create()

        self.request.assert_called_once()

        self.assertEqual(
            result["ai_calls"],
            1,
        )

        self.assertFalse(
            result["revision_attempted"]
        )

        self.assertEqual(
            result["validation_errors"],
            [],
        )

    def test_contract_conflict_does_not_trigger_revision(self):

        self.require_identifier()

        result = self.create()

        self.request.assert_called_once()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertFalse(
            result["revision_attempted"]
        )

    def test_invalid_predicate_does_not_trigger_revision(self):

        self.candidate["predicate"] = deepcopy(
            self.candidate["predicate"]["operands"][2]
        )

        result = self.create()

        self.request.assert_called_once()

        self.assertFalse(
            result["feasibility"]["predicate_valid"]
        )

        self.assertFalse(
            result["revision_attempted"]
        )

    # ========================================================
    # STRUKTUREL REVISION
    # ========================================================

    def test_structural_error_triggers_one_revision(self):

        invalid = deepcopy(self.candidate)

        invalid["predicate"]["operands"][2][
            "comparison_type"
        ] = "integer"

        with patch.object(
            planner,
            "_request_json",
            side_effect=[
                (
                    invalid,
                    deepcopy(self.metadata),
                ),
                (
                    deepcopy(self.candidate),
                    deepcopy(self.metadata),
                ),
            ],
        ) as request:

            result = planner.create_control_plan(
                question=self.question,
                evidence=self.evidence,
                candidate_mode=True,
                **self.contracts(),
            )

        self.assertEqual(
            request.call_count,
            2,
        )

        self.assertTrue(
            result["revision_attempted"]
        )

        self.assertEqual(
            result["ai_calls"],
            2,
        )

        self.assertEqual(
            result["revision_scope"],
            "structure_only",
        )

        self.assertEqual(
            len(result["validation_errors"]),
            1,
        )

        self.assertEqual(
            result["status"],
            "technically_feasible",
        )

    def test_revision_context_contains_rejected_candidate(self):

        invalid = deepcopy(self.candidate)

        invalid["predicate"]["operands"][2][
            "comparison_type"
        ] = "integer"

        with patch.object(
            planner,
            "_request_json",
            side_effect=[
                (
                    invalid,
                    deepcopy(self.metadata),
                ),
                (
                    deepcopy(self.candidate),
                    deepcopy(self.metadata),
                ),
            ],
        ) as request:

            planner.create_control_plan(
                question=self.question,
                evidence=self.evidence,
                candidate_mode=True,
                **self.contracts(),
            )

        payload = request.call_args_list[1].kwargs[
            "payload"
        ]

        self.assertEqual(
            set(payload),
            {
                "original_context",
                "rejected_control_candidate",
                "structural_validation_error",
            },
        )

        self.assertEqual(
            payload["rejected_control_candidate"],
            invalid,
        )

        self.assertIn(
            "integer",
            payload["structural_validation_error"],
        )

    def test_second_structural_error_stops_planning(self):

        invalid = deepcopy(self.candidate)

        invalid["predicate"]["operands"][2][
            "comparison_type"
        ] = "integer"

        with patch.object(
            planner,
            "_request_json",
            return_value=(
                invalid,
                self.metadata,
            ),
        ) as request:

            with self.assertRaises(
                planner.AnalysisControlPlanningError
            ):

                planner.create_control_plan(
                    question=self.question,
                    evidence=self.evidence,
                    candidate_mode=True,
                    **self.contracts(),
                )

        self.assertEqual(
            request.call_count,
            2,
        )

    def test_revision_does_not_remove_contract_conflict(self):

        self.require_identifier()

        invalid = deepcopy(self.candidate)

        invalid["predicate"]["operands"][2][
            "comparison_type"
        ] = "integer"

        with patch.object(
            planner,
            "_request_json",
            side_effect=[
                (
                    invalid,
                    deepcopy(self.metadata),
                ),
                (
                    deepcopy(self.candidate),
                    deepcopy(self.metadata),
                ),
            ],
        ) as request:

            result = planner.create_control_plan(
                question=self.question,
                evidence=self.evidence,
                candidate_mode=True,
                **self.contracts(),
            )

        self.assertEqual(
            request.call_count,
            2,
        )

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            result["revision_attempted"]
        )

        self.assertFalse(
            result["strict_validation_passed"]
        )

    # ========================================================
    # INTEGRATION MED ANALYSESPECIFIKATION
    # ========================================================

    def create_from_specification(self):

        with patch.object(
            planner,
            "_request_json",
            return_value=(
                deepcopy(self.candidate),
                deepcopy(self.metadata),
            ),
        ) as request:

            result = planner.create_control_plan_from_specification(
                specification_result=self.specification
            )

        self.request = request

        return result

    def test_specification_is_revalidated(self):

        result = self.create_from_specification()

        self.assertTrue(
            result["specification_revalidated"]
        )

        self.assertTrue(
            result["specification_used"]
        )

    def test_specification_data_rules_are_forwarded(self):

        result = self.create_from_specification()

        payload = self.request.call_args.kwargs[
            "payload"
        ]

        specification_evidence = [
            entry
            for entry in payload["evidence"]
            if entry.get("classification")
            == "analysis_specification"
        ]

        self.assertEqual(
            len(specification_evidence),
            1,
        )

        self.assertEqual(
            specification_evidence[0]["data_rules"],
            self.specification[
                "specification"
            ]["data_rules"],
        )

        self.assertTrue(
            result["data_rules_forwarded"]
        )

    def test_parameter_values_object_is_not_forwarded(self):

        result = self.create_from_specification()

        payload = self.request.call_args.kwargs[
            "payload"
        ]

        self.assertNotIn(
            "parameters",
            payload,
        )

        self.assertFalse(
            result["parameter_values_object_forwarded"]
        )

    def test_unresolved_specification_blocks_ai(self):

        self.specification["status"] = (
            "needs_clarification"
        )

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            with self.assertRaises(
                planner.AnalysisControlPlanningError
            ):

                planner.create_control_plan_from_specification(
                    specification_result=self.specification
                )

        request.assert_not_called()

    def test_changed_specification_fingerprint_blocks_ai(self):

        self.specification["specification"][
            "goal"
        ] = "Aendret formaal."

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            with self.assertRaises(
                planner.AnalysisControlPlanningError
            ):

                planner.create_control_plan_from_specification(
                    specification_result=self.specification
                )

        request.assert_not_called()

    def test_changed_parameter_fingerprint_blocks_ai(self):

        self.specification["parameters"][
            "threshold"
        ] = "2"

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            with self.assertRaises(
                planner.AnalysisControlPlanningError
            ):

                planner.create_control_plan_from_specification(
                    specification_result=self.specification
                )

        request.assert_not_called()

    def test_invalid_data_rule_with_new_hash_blocks_ai(self):

        specification = self.specification[
            "specification"
        ]

        specification["data_rules"].pop()

        self.specification[
            "specification_fingerprint"
        ] = fingerprint(specification)

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            with self.assertRaises(
                planner.AnalysisControlPlanningError
            ):

                planner.create_control_plan_from_specification(
                    specification_result=self.specification
                )

        request.assert_not_called()

    def test_specification_input_remains_unchanged(self):

        before = fingerprint(
            self.specification
        )

        self.create_from_specification()

        self.assertEqual(
            fingerprint(self.specification),
            before,
        )

    def test_specification_contract_conflict_is_reported(self):

        arguments = deepcopy(
            self.specification_arguments
        )

        contract = arguments[
            "binding_plan"
        ]["result_contract"]

        for field in contract["fields"]:

            if field["name"] == "identifier":

                field["nullable"] = False

        arguments["binding_plan"][
            "result_contract_fingerprint"
        ] = result_contract_fingerprint(contract)

        self.specification = prepare_analysis_specification(
            **arguments
        )

        result = self.create_from_specification()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            any(
                issue["code"] == "NULLABILITY_CONFLICT"
                for issue in result["feasibility"]["issues"]
            )
        )

    # ========================================================
    # INTEGRITET OG EKSEKVERINGSBESKYTTELSE
    # ========================================================

    def test_conflicting_candidate_cannot_be_executed(self):

        self.require_identifier()

        with self.assertRaises(
            planner.AnalysisControlPlanningError
        ):

            planner.evaluate_control_plan(
                control_plan=self.candidate,
                data={"MEASUREMENTS": []},
                parameters=self.parameters,
                **self.contracts(),
            )

    def test_assessment_does_not_modify_candidate(self):

        before = fingerprint(
            self.candidate
        )

        self.assess()

        self.assertEqual(
            fingerprint(self.candidate),
            before,
        )

    def test_assessment_does_not_modify_contracts(self):

        before = fingerprint(
            self.contracts()
        )

        self.assess()

        self.assertEqual(
            fingerprint(self.contracts()),
            before,
        )

    def test_candidate_fingerprint_matches_content(self):

        result = self.assess()

        self.assertEqual(
            result["control_candidate_fingerprint"],
            fingerprint(
                result["control_candidate"]
            ),
        )

    def test_assessment_has_no_ai_or_sandbox_calls(self):

        result = self.assess()

        self.assertEqual(
            result["ai_calls"],
            0,
        )

        self.assertEqual(
            result["sandbox_calls"],
            0,
        )

    def test_candidate_does_not_authorize_execution(self):

        result = self.create_from_specification()

        for key in (
            "execution_authorized",
            "control_plan_executed",
            "business_meaning_verified",
            "data_rule_compliance_verified",
            "specification_semantics_verified",
            "method_memory_allowed",
            "production_security_approved",
        ):

            with self.subTest(flag=key):

                self.assertIs(
                    result[key],
                    False,
                )

    # ========================================================
    # INTEGRERET DATA RULE COMPILER
    # ========================================================

    def prepare_scoped_specification(self):

        arguments = deepcopy(
            self.specification_arguments
        )

        for rule in arguments["data_rules"]:

            rule["scope"] = "all_rows"

        self.specification = prepare_analysis_specification(
            **arguments
        )

        self.assertEqual(
            self.specification["status"],
            "prepared",
        )

    def remove_candidate_guards(self):

        self.candidate["predicate"] = deepcopy(
            self.candidate["predicate"]["operands"][2]
        )

    def test_integrated_compiler_repairs_predicate(self):

        self.prepare_scoped_specification()

        self.remove_candidate_guards()

        result = self.create_from_specification()

        self.assertTrue(
            result["data_rule_compiler_applied"]
        )

        self.assertEqual(
            result["data_rule_transformation_count"],
            2,
        )

        self.assertFalse(
            result["original_ai_assessment"][
                "predicate_valid"
            ]
        )

        self.assertTrue(
            result["feasibility"]["predicate_valid"]
        )

        self.assertTrue(
            result["strict_validation_passed"]
        )

    def test_integrated_compiler_preserves_ai_candidate(self):

        self.prepare_scoped_specification()

        self.remove_candidate_guards()

        original = deepcopy(
            self.candidate
        )

        result = self.create_from_specification()

        self.assertEqual(
            result["original_ai_control_candidate"],
            original,
        )

        self.assertNotEqual(
            result["control_candidate"],
            original,
        )

        self.assertEqual(
            result["original_ai_control_candidate_fingerprint"],
            fingerprint(original),
        )

    def test_integrated_compiler_uses_no_extra_ai(self):

        self.prepare_scoped_specification()

        self.remove_candidate_guards()

        result = self.create_from_specification()

        self.request.assert_called_once()

        self.assertEqual(
            result["ai_calls"],
            1,
        )

        self.assertEqual(
            result["data_rule_compiler_ai_calls"],
            0,
        )

        self.assertEqual(
            result["sandbox_calls"],
            0,
        )

    def test_integrated_compiler_exposes_contract_conflict(self):

        arguments = deepcopy(
            self.specification_arguments
        )

        for rule in arguments["data_rules"]:

            rule["scope"] = "all_rows"

        contract = arguments[
            "binding_plan"
        ]["result_contract"]

        for field in contract["fields"]:

            if field["name"] == "identifier":

                field["nullable"] = False

        arguments["binding_plan"][
            "result_contract_fingerprint"
        ] = result_contract_fingerprint(
            contract
        )

        self.specification = prepare_analysis_specification(
            **arguments
        )

        self.remove_candidate_guards()

        result = self.create_from_specification()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            result["feasibility"]["predicate_valid"]
        )

        self.assertTrue(
            any(
                issue["code"] == "NULLABILITY_CONFLICT"
                and issue["field"] == "identifier"
                for issue in result[
                    "feasibility"
                ]["issues"]
            )
        )

        self.assertFalse(
            result["contract_modified"]
        )

        self.assertFalse(
            result["strict_validation_passed"]
        )

    def test_integrated_compiler_preserves_valid_candidate(self):

        self.prepare_scoped_specification()

        result = self.create_from_specification()

        self.assertEqual(
            result["data_rule_transformation_count"],
            0,
        )

        self.assertFalse(
            result["derived_candidate_changed"]
        )

        self.assertEqual(
            result["original_ai_control_candidate"],
            result["control_candidate"],
        )

    def test_integrated_compiler_respects_legacy_scope(self):

        self.remove_candidate_guards()

        result = self.create_from_specification()

        self.assertEqual(
            result["data_rule_transformation_count"],
            0,
        )

        self.assertFalse(
            result["feasibility"]["predicate_valid"]
        )

    def test_integrated_compiler_preserves_specification(self):

        self.prepare_scoped_specification()

        self.remove_candidate_guards()

        before = fingerprint(
            self.specification
        )

        result = self.create_from_specification()

        self.assertEqual(
            fingerprint(self.specification),
            before,
        )

        self.assertEqual(
            result["specification_fingerprint"],
            self.specification[
                "specification_fingerprint"
            ],
        )

        self.assertEqual(
            result["result_contract_fingerprint"],
            self.specification[
                "result_contract_fingerprint"
            ],
        )

    def test_integrated_compiler_preserves_blocked_candidate(self):

        self.prepare_scoped_specification()

        self.candidate.update({
            "status": "insufficient_evidence",
            "table": None,
            "predicate": None,
            "projection": {},
            "unresolved": [
                "Faglig afklaring mangler.",
            ],
        })

        result = self.create_from_specification()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertEqual(
            result["data_rule_transformation_count"],
            0,
        )

        self.assertIsNone(
            result["feasibility"]
        )

        self.assertFalse(
            result["execution_authorized"]
        )

if __name__ == "__main__":

    unittest.main()
