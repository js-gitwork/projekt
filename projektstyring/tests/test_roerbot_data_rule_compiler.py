"""Regressionstests for deterministisk datakvalitetskompilering.

Ingen eksterne AI-kald eller databaseadgang.
"""

import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_control_planner as planner,
)

from projektstyring.backend.roerbot_data_rule_compiler import (
    compile_data_rules,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.tests import (
    test_roerbot_control_candidate as candidate_tests,
)


class DataRuleCompilerTests(unittest.TestCase):

    # ========================================================
    # FAELLES TESTGRUNDLAG
    # ========================================================

    def setUp(self):

        fixture = candidate_tests.ControlCandidateTests()

        fixture.setUp()

        self.schema = deepcopy(fixture.schema)

        self.result_contract = deepcopy(
            fixture.result_contract
        )

        self.parameter_contract = deepcopy(
            fixture.parameter_contract
        )

        self.candidate = deepcopy(
            fixture.candidate
        )

        self.guarded_candidate = deepcopy(
            fixture.candidate
        )

        # Fjern de eksisterende null-kontroller.

        self.candidate["predicate"] = deepcopy(
            self.candidate["predicate"]["operands"][2]
        )

        self.rules = [
            self.make_rule(
                "ORIGINAL_LENGTH",
                "exclude_with_reason",
            ),
            self.make_rule(
                "MEASURED_LENGTH",
                "exclude_with_reason",
            ),
            self.make_rule(
                "IDENTIFIER",
                "preserve_null",
            ),
        ]

    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    @staticmethod
    def make_rule(
        field,
        handling,
        scope="all_rows",
    ):

        return {
            "source_field": (
                "MEASUREMENTS." + field
            ),
            "null_handling": handling,
            "scope": scope,
            "zero_is_missing": None,
            "reason": "Syntetisk faglig testregel.",
        }

    def arguments(self):

        return {
            "control_candidate": self.candidate,
            "dataset_schema": self.schema,
            "result_contract": self.result_contract,
            "parameter_contract": self.parameter_contract,
            "data_rules": self.rules,
        }

    def compile(self):

        return compile_data_rules(
            **self.arguments()
        )

    def require_identifier(self):

        for field in self.result_contract["fields"]:

            if field["name"] == "identifier":

                field["nullable"] = False

    # ========================================================
    # IMPLEMENTERING AF NULL-REGLER
    # ========================================================

    def test_global_exclusion_rules_create_guards(self):

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            2,
        )

        self.assertEqual(
            {
                item["source_field"]
                for item in result["transformations"]
            },
            {
                "MEASUREMENTS.ORIGINAL_LENGTH",
                "MEASUREMENTS.MEASURED_LENGTH",
            },
        )

    def test_preserve_null_does_not_create_guard(self):

        result = self.compile()

        self.assertNotIn(
            "MEASUREMENTS.IDENTIFIER",
            {
                item["source_field"]
                for item in result["transformations"]
            },
        )

    def test_conditional_rule_is_not_compiled(self):

        self.rules[0]["scope"] = "conditional"

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            1,
        )

        self.assertEqual(
            result["rule_assessments"][0]["status"],
            "scope_not_supported",
        )

    def test_unresolved_scope_is_not_compiled(self):

        self.rules[0]["scope"] = "unresolved"

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            1,
        )

    def test_legacy_rule_is_not_compiled(self):

        del self.rules[0]["scope"]

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            1,
        )

    def test_block_analysis_rule_is_not_compiled(self):

        self.rules[0]["null_handling"] = (
            "block_analysis"
        )

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            1,
        )

        self.assertEqual(
            result["rule_assessments"][0]["status"],
            "not_compiled",
        )

    def test_not_applicable_rule_is_not_compiled(self):

        self.rules[0]["null_handling"] = (
            "not_applicable"
        )

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            1,
        )

    def test_zero_handling_is_not_claimed(self):

        self.rules[0]["zero_is_missing"] = True

        result = self.compile()

        self.assertFalse(
            result["rule_assessments"][0][
                "zero_handling_implemented"
            ]
        )

    def test_empty_rules_leave_candidate_unchanged(self):

        self.rules = []

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            0,
        )

        self.assertFalse(
            result["derived_candidate_changed"]
        )

    def test_multiple_table_schema_is_rejected(self):

        self.schema["OTHER_TABLE"] = deepcopy(
            self.schema["MEASUREMENTS"]
        )

        rule = self.make_rule(
            "ORIGINAL_LENGTH",
            "exclude_with_reason",
        )

        rule["source_field"] = (
            "OTHER_TABLE.ORIGINAL_LENGTH"
        )

        self.rules.append(rule)

        before = fingerprint(
            self.arguments()
        )

        with self.assertRaises(
            planner.AnalysisControlPlanningError
        ):

            self.compile()

        self.assertEqual(
            fingerprint(self.arguments()),
            before,
        )

    # ========================================================
    # EKSISTERENDE NULL-KONTROLLER
    # ========================================================

    def test_existing_guards_are_not_duplicated(self):

        self.candidate = deepcopy(
            self.guarded_candidate
        )

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            0,
        )

        self.assertFalse(
            result["derived_candidate_changed"]
        )

    def test_existing_leading_guard_is_preserved(self):

        self.candidate["predicate"] = {
            "operator": "and",
            "operands": [
                deepcopy(
                    self.guarded_candidate[
                        "predicate"
                    ]["operands"][0]
                ),
                deepcopy(
                    self.candidate["predicate"]
                ),
            ],
        }

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            1,
        )

        self.assertEqual(
            result["rule_assessments"][0]["status"],
            "already_guarded",
        )

    def test_repeated_compilation_is_idempotent(self):

        first = self.compile()

        self.candidate = deepcopy(
            first["derived_control_candidate"]
        )

        second = self.compile()

        self.assertEqual(
            second["transformation_count"],
            0,
        )

        self.assertEqual(
            first["derived_control_candidate_fingerprint"],
            second["derived_control_candidate_fingerprint"],
        )

    # ========================================================
    # GENNEMFOERLIGHED
    # ========================================================

    def test_original_invalid_predicate_is_reported(self):

        result = self.compile()

        self.assertFalse(
            result["original_assessment"][
                "feasibility"
            ]["predicate_valid"]
        )

    def test_derived_predicate_is_valid(self):

        result = self.compile()

        self.assertTrue(
            result["derived_assessment"][
                "feasibility"
            ]["predicate_valid"]
        )

    def test_nullable_identifier_remains_possible(self):

        result = self.compile()

        guarantees = result[
            "derived_assessment"
        ]["feasibility"][
            "guaranteed_non_null_fields"
        ]

        self.assertNotIn(
            "IDENTIFIER",
            guarantees,
        )

    def test_contract_conflict_is_exposed(self):

        self.require_identifier()

        result = self.compile()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertTrue(
            any(
                issue["code"] == "NULLABILITY_CONFLICT"
                and issue["field"] == "identifier"
                for issue in result[
                    "derived_assessment"
                ]["feasibility"]["issues"]
            )
        )

    def test_compatible_contract_passes(self):

        result = self.compile()

        self.assertEqual(
            result["status"],
            "technically_feasible",
        )

        self.assertTrue(
            result["derived_assessment"][
                "strict_validation_passed"
            ]
        )

    def test_missing_rule_leaves_invalid_predicate(self):

        self.rules.pop(0)

        result = self.compile()

        self.assertFalse(
            result["derived_assessment"][
                "feasibility"
            ]["predicate_valid"]
        )

    def test_blocked_candidate_is_not_modified(self):

        self.candidate.update({
            "status": "insufficient_evidence",
            "table": None,
            "predicate": None,
            "projection": {},
            "unresolved": [
                "Faglig afklaring mangler.",
            ],
        })

        result = self.compile()

        self.assertEqual(
            result["transformation_count"],
            0,
        )

        self.assertIsNone(
            result["derived_assessment"]["feasibility"]
        )

    # ========================================================
    # INTEGRITET
    # ========================================================

    def test_input_remains_unchanged(self):

        before = fingerprint(
            self.arguments()
        )

        self.compile()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_original_candidate_is_preserved(self):

        result = self.compile()

        self.assertEqual(
            result["original_control_candidate"],
            self.candidate,
        )

    def test_original_predicate_is_preserved(self):

        result = self.compile()

        self.assertEqual(
            result["derived_control_candidate"][
                "predicate"
            ]["operands"][-1],
            self.candidate["predicate"],
        )

    def test_projection_is_not_modified(self):

        result = self.compile()

        self.assertEqual(
            result["derived_control_candidate"][
                "projection"
            ],
            self.candidate["projection"],
        )

    def test_candidate_fingerprints_are_correct(self):

        result = self.compile()

        for prefix in ("original", "derived"):

            with self.subTest(candidate=prefix):

                self.assertEqual(
                    result[
                        prefix
                        + "_control_candidate_fingerprint"
                    ],
                    fingerprint(
                        result[
                            prefix
                            + "_control_candidate"
                        ]
                    ),
                )

    def test_no_ai_or_execution_calls(self):

        with patch.object(
            planner,
            "_request_json",
            side_effect=AssertionError(
                "AI maa ikke anvendes."
            ),
        ) as request:

            with patch.object(
                planner,
                "evaluate_control_plan",
                side_effect=AssertionError(
                    "Kontrolplanen maa ikke eksekveres."
                ),
            ) as execute:

                result = self.compile()

        request.assert_not_called()

        execute.assert_not_called()

        self.assertEqual(
            result["ai_calls"],
            0,
        )

        self.assertEqual(
            result["sandbox_calls"],
            0,
        )

    def test_no_automatic_approval(self):

        result = self.compile()

        for key in (
            "projection_modified",
            "contract_modified",
            "data_rules_modified",
            "data_rule_compliance_verified",
            "specification_semantics_verified",
            "business_meaning_verified",
            "control_plan_executed",
            "execution_authorized",
            "method_memory_allowed",
            "production_security_approved",
        ):

            with self.subTest(flag=key):

                self.assertIs(
                    result[key],
                    False,
                )


if __name__ == "__main__":

    unittest.main()
