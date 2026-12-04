"""Regressionstests for resultatkontraktens gennemfoerlighed.

Ansvar:
    Kontrollere sammenhaeng mellem kildedatatyper,
    filterregler, projektioner og resultatkontrakter.

    Identificere samtidige konflikter.

    Sikre at gennemfoerlighedskontrollen ikke aendrer
    kontrakter eller faglige beregningsregler.

Ingen AI-kald, databaseadgang eller sandbox-eksekvering.
"""

import unittest

from copy import deepcopy

from projektstyring.backend.roerbot_result_contract_feasibility import (
    assess_result_contract_feasibility,
    ResultContractFeasibilityError,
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


# ============================================================
# FAELLES TESTGRUNDLAG
# ============================================================

class ResultContractFeasibilityTests(unittest.TestCase):

    def setUp(self):

        self.schema = {
            "MEASUREMENTS": {
                "ROWNUMBER": {
                    "type": "string",
                },
                "IDENTIFIER": {
                    "type": "string_or_null",
                },
                "ORIGINAL_LENGTH": {
                    "type": "decimal_string_or_null",
                },
                "MEASURED_LENGTH": {
                    "type": "decimal_string_or_null",
                },
                "CATEGORY": {
                    "type": "integer_or_null",
                },
            },
        }

        self.result_contract = {
            "version": 1,
            "kind": "records",
            "description": (
                "Identifikation og absolut laengdeafvigelse."
            ),
            "fields": [
                {
                    "name": "identifier",
                    "description": "Identifikation",
                    "type": "string",
                    "nullable": False,
                    "unit": None,
                },
                {
                    "name": "difference",
                    "description": "Absolut laengdeafvigelse",
                    "type": "decimal",
                    "nullable": False,
                    "unit": "m",
                },
            ],
            "identity_fields": [
                "identifier",
            ],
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
                    "description": "Afvigelsesgraense",
                    "type": "decimal",
                    "unit": "m",
                    "minimum": "0",
                    "maximum": None,
                    "allowed_values": [],
                },
            ],
        }

        self.difference = {
            "operator": "absolute",
            "operand": {
                "operator": "subtract",
                "left": self.field("ORIGINAL_LENGTH"),
                "right": self.field("MEASURED_LENGTH"),
            },
        }

        self.predicate = {
            "operator": "and",
            "operands": [
                self.non_null("ORIGINAL_LENGTH"),
                self.non_null("MEASURED_LENGTH"),
                {
                    "operator": "gt",
                    "comparison_type": "decimal",
                    "left": deepcopy(self.difference),
                    "right": {
                        "operator": "parameter",
                        "name": "threshold",
                    },
                },
            ],
        }

        self.projection = {
            "identifier": self.field("IDENTIFIER"),
            "difference": deepcopy(self.difference),
        }


    # ========================================================
    # HJAELPEFUNKTIONER
    # ========================================================

    @staticmethod
    def field(name):

        return {
            "operator": "field",
            "name": name,
        }

    @staticmethod
    def constant(value):

        return {
            "operator": "constant",
            "value": value,
        }

    def non_null(self, name):

        return {
            "operator": "not",
            "operand": {
                "operator": "is_null",
                "operand": self.field(name),
            },
        }

    def allow_nullable_identifier(self):

        self.result_contract["fields"][0][
            "nullable"
        ] = True

    def arguments(self):

        return {
            "dataset_schema": self.schema,
            "result_contract": self.result_contract,
            "parameter_contract": self.parameter_contract,
            "table": "MEASUREMENTS",
            "predicate": self.predicate,
            "projection": self.projection,
        }

    def assess(self, **overrides):

        arguments = self.arguments()

        arguments.update(overrides)

        return assess_result_contract_feasibility(
            **arguments
        )

    @staticmethod
    def issue_codes(result):

        return {
            (issue["code"], issue["field"])
            for issue in result["issues"]
        }

    @staticmethod
    def assessment(result, name):

        return next(
            item
            for item in result["field_assessments"]
            if item["field"] == name
        )


    # ========================================================
    # NULLABILITY OG DATAGARANTIER
    # ========================================================

    def test_nullable_source_conflicts_with_required_field(self):

        result = self.assess()

        self.assertEqual(
            result["status"],
            "needs_clarification",
        )

        self.assertIn(
            ("NULLABILITY_CONFLICT", "identifier"),
            self.issue_codes(result),
        )

        self.assertFalse(
            result["technically_feasible"]
        )

    def test_nullable_result_field_is_feasible(self):

        self.allow_nullable_identifier()

        result = self.assess()

        self.assertEqual(
            result["status"],
            "technically_feasible",
        )

        self.assertEqual(
            result["issue_count"],
            0,
        )

    def test_non_nullable_source_is_feasible(self):

        self.schema["MEASUREMENTS"][
            "IDENTIFIER"
        ]["type"] = "string"

        result = self.assess()

        self.assertTrue(
            result["technically_feasible"]
        )

    def test_explicit_non_null_filter_is_feasible(self):

        self.predicate["operands"].insert(
            0,
            self.non_null("IDENTIFIER"),
        )

        result = self.assess()

        self.assertTrue(
            result["technically_feasible"]
        )

        self.assertIn(
            "IDENTIFIER",
            result["guaranteed_non_null_fields"],
        )

    def test_filter_does_not_establish_business_approval(self):

        self.predicate["operands"].insert(
            0,
            self.non_null("IDENTIFIER"),
        )

        result = self.assess()

        self.assertTrue(
            result["technically_feasible"]
        )

        self.assertFalse(
            result["business_meaning_verified"]
        )

    def test_length_guarantees_are_propagated(self):

        result = self.assess()

        self.assertIn(
            "ORIGINAL_LENGTH",
            result["guaranteed_non_null_fields"],
        )

        self.assertIn(
            "MEASURED_LENGTH",
            result["guaranteed_non_null_fields"],
        )

        difference = self.assessment(
            result,
            "difference",
        )

        self.assertEqual(
            difference["status"],
            "technically_feasible",
        )

        self.assertFalse(
            difference["inferred_nullable"]
        )

    def test_nullable_identifier_is_reported(self):

        self.allow_nullable_identifier()

        result = self.assess()

        identifier = self.assessment(
            result,
            "identifier",
        )

        self.assertTrue(
            identifier["inferred_nullable"]
        )

        self.assertEqual(
            identifier["inferred_type"],
            "string",
        )

    def test_null_constant_rejected_for_required_field(self):

        self.projection["identifier"] = (
            self.constant(None)
        )

        result = self.assess()

        self.assertIn(
            ("NULLABILITY_CONFLICT", "identifier"),
            self.issue_codes(result),
        )

    def test_null_constant_allowed_for_nullable_field(self):

        self.allow_nullable_identifier()

        self.projection["identifier"] = (
            self.constant(None)
        )

        result = self.assess()

        self.assertTrue(
            result["technically_feasible"]
        )

    def test_or_filter_does_not_create_false_guarantee(self):

        self.predicate = {
            "operator": "and",
            "operands": [
                deepcopy(self.predicate),
                {
                    "operator": "or",
                    "operands": [
                        self.non_null("IDENTIFIER"),
                        self.constant(True),
                    ],
                },
            ],
        }

        result = self.assess()

        self.assertNotIn(
            "IDENTIFIER",
            result["guaranteed_non_null_fields"],
        )

        self.assertIn(
            ("NULLABILITY_CONFLICT", "identifier"),
            self.issue_codes(result),
        )


    # ========================================================
    # DATATYPER OG PROJEKTIONER
    # ========================================================

    def test_incompatible_result_type_detected(self):

        self.allow_nullable_identifier()

        self.projection["difference"] = (
            self.constant("not_a_number")
        )

        result = self.assess()

        self.assertIn(
            ("RESULT_TYPE_CONFLICT", "difference"),
            self.issue_codes(result),
        )

    def test_boolean_cannot_be_projected_as_decimal(self):

        self.projection["difference"] = (
            self.constant(True)
        )

        result = self.assess()

        self.assertIn(
            ("RESULT_TYPE_CONFLICT", "difference"),
            self.issue_codes(result),
        )

    def test_computed_decimal_is_feasible(self):

        self.allow_nullable_identifier()

        result = self.assess()

        difference = self.assessment(
            result,
            "difference",
        )

        self.assertEqual(
            difference["inferred_type"],
            "decimal",
        )

        self.assertEqual(
            difference["status"],
            "technically_feasible",
        )

    def test_unknown_projection_field_is_rejected(self):

        self.projection["identifier"] = (
            self.field("UNKNOWN_FIELD")
        )

        result = self.assess()

        self.assertIn(
            (
                "INVALID_PROJECTION_EXPRESSION",
                "identifier",
            ),
            self.issue_codes(result),
        )

    def test_missing_projection_field_detected(self):

        del self.projection["difference"]

        result = self.assess()

        self.assertIn(
            ("MISSING_PROJECTION_FIELD", "difference"),
            self.issue_codes(result),
        )

    def test_undeclared_projection_field_detected(self):

        self.projection["extra"] = (
            self.constant("extra")
        )

        result = self.assess()

        self.assertIn(
            ("UNDECLARED_PROJECTION_FIELD", "extra"),
            self.issue_codes(result),
        )

    def test_multiple_field_conflicts_reported(self):

        self.projection["difference"] = (
            self.constant("invalid_decimal")
        )

        result = self.assess()

        codes = self.issue_codes(result)

        self.assertIn(
            ("NULLABILITY_CONFLICT", "identifier"),
            codes,
        )

        self.assertIn(
            ("RESULT_TYPE_CONFLICT", "difference"),
            codes,
        )

        self.assertGreaterEqual(
            result["issue_count"],
            2,
        )

    def test_nullable_and_type_conflict_reported_together(self):

        self.projection["difference"] = (
            self.field("IDENTIFIER")
        )

        result = self.assess()

        codes = self.issue_codes(result)

        self.assertIn(
            ("NULLABILITY_CONFLICT", "difference"),
            codes,
        )

        self.assertIn(
            ("RESULT_TYPE_CONFLICT", "difference"),
            codes,
        )

    def test_field_assessments_preserve_contract_order(self):

        result = self.assess()

        self.assertEqual(
            [
                item["field"]
                for item in result["field_assessments"]
            ],
            [
                "identifier",
                "difference",
            ],
        )


    # ========================================================
    # FILTERVALIDERING
    # ========================================================

    def test_non_boolean_predicate_rejected(self):

        result = self.assess(
            predicate=self.constant(42)
        )

        self.assertIn(
            ("INVALID_PREDICATE_TYPE", None),
            self.issue_codes(result),
        )

        self.assertFalse(
            result["predicate_valid"]
        )

    def test_nullable_predicate_rejected(self):

        result = self.assess(
            predicate=self.constant(None)
        )

        self.assertIn(
            ("INVALID_PREDICATE_TYPE", None),
            self.issue_codes(result),
        )

    def test_unknown_predicate_field_rejected(self):

        result = self.assess(
            predicate=self.non_null("UNKNOWN_FIELD")
        )

        self.assertIn(
            ("INVALID_PREDICATE", None),
            self.issue_codes(result),
        )

    def test_unguarded_nullable_arithmetic_rejected(self):

        predicate = {
            "operator": "gt",
            "comparison_type": "decimal",
            "left": deepcopy(self.difference),
            "right": {
                "operator": "parameter",
                "name": "threshold",
            },
        }

        result = self.assess(
            predicate=predicate
        )

        self.assertIn(
            ("INVALID_PREDICATE", None),
            self.issue_codes(result),
        )

        self.assertFalse(
            result["technically_feasible"]
        )

    def test_invalid_predicate_prevents_projection_approval(self):

        result = self.assess(
            predicate=self.constant("not_boolean")
        )

        self.assertFalse(
            result["predicate_valid"]
        )

        for item in result["field_assessments"]:

            self.assertEqual(
                item["status"],
                "not_assessed",
            )


    # ========================================================
    # UNDERSTOETTE RESULTATTYPER
    # ========================================================

    def test_grouped_result_is_unsupported(self):

        self.result_contract["kind"] = "grouped"

        self.result_contract["group_by"] = [
            "identifier",
        ]

        result = self.assess()

        self.assertEqual(
            result["status"],
            "unsupported",
        )

        self.assertIn(
            ("UNSUPPORTED_RESULT_KIND", None),
            self.issue_codes(result),
        )

    def test_record_result_is_unsupported(self):

        self.result_contract["kind"] = "record"

        self.result_contract["ordering"] = {
            "mode": "preserve",
            "keys": [],
        }

        result = self.assess()

        self.assertEqual(
            result["status"],
            "unsupported",
        )

        self.assertFalse(
            result["technically_feasible"]
        )

    def test_scalar_result_is_unsupported(self):

        self.result_contract["kind"] = "scalar"

        self.result_contract["fields"] = [
            deepcopy(
                self.result_contract["fields"][1]
            ),
        ]

        self.result_contract["identity_fields"] = []

        self.result_contract["ordering"] = {
            "mode": "preserve",
            "keys": [],
        }

        result = self.assess()

        self.assertEqual(
            result["status"],
            "unsupported",
        )


    # ========================================================
    # UGYLDIGT INPUTGRUNDLAG
    # ========================================================

    def test_missing_dataset_schema_rejected(self):

        with self.assertRaises(
            ResultContractFeasibilityError
        ):

            self.assess(
                dataset_schema={}
            )

    def test_unknown_table_rejected(self):

        with self.assertRaises(
            ResultContractFeasibilityError
        ):

            self.assess(
                table="UNKNOWN_TABLE"
            )

    def test_missing_field_schema_rejected(self):

        with self.assertRaises(
            ResultContractFeasibilityError
        ):

            self.assess(
                dataset_schema={
                    "MEASUREMENTS": {},
                }
            )

    def test_invalid_projection_container_rejected(self):

        with self.assertRaises(
            ResultContractFeasibilityError
        ):

            self.assess(
                projection=[]
            )


    # ========================================================
    # INTEGRITET OG UAFHAENGIGHED
    # ========================================================

    def test_original_inputs_remain_unchanged(self):

        before = fingerprint(
            self.arguments()
        )

        self.assess()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_successful_assessment_preserves_inputs(self):

        self.allow_nullable_identifier()

        before = fingerprint(
            self.arguments()
        )

        result = self.assess()

        self.assertTrue(
            result["technically_feasible"]
        )

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )

    def test_fingerprints_are_consistent(self):

        result = self.assess()

        self.assertEqual(
            result["input_fingerprint"],
            fingerprint(self.arguments()),
        )

        self.assertEqual(
            result["dataset_schema_fingerprint"],
            fingerprint(self.schema),
        )

        self.assertEqual(
            result["result_contract_fingerprint"],
            result_contract_fingerprint(
                self.result_contract
            ),
        )

        self.assertEqual(
            result["parameter_contract_fingerprint"],
            parameter_contract_fingerprint(
                self.parameter_contract
            ),
        )

        self.assertEqual(
            result["predicate_fingerprint"],
            fingerprint(self.predicate),
        )

        self.assertEqual(
            result["projection_fingerprint"],
            fingerprint(self.projection),
        )

    def test_no_automatic_modification_or_approval(self):

        self.allow_nullable_identifier()

        result = self.assess()

        self.assertTrue(
            result["technically_feasible"]
        )

        for key in (
            "contract_modified",
            "filter_modified",
            "projection_modified",
            "business_meaning_verified",
            "method_memory_allowed",
            "production_security_approved",
        ):

            with self.subTest(flag=key):

                self.assertIs(
                    result[key],
                    False,
                )

    def test_no_ai_or_sandbox_calls_reported(self):

        result = self.assess()

        self.assertEqual(
            result["ai_calls"],
            0,
        )

        self.assertEqual(
            result["sandbox_calls"],
            0,
        )

    def test_repeated_assessments_are_consistent(self):

        first = self.assess()
        second = self.assess()

        # Eksekveringstid er ikke en del af den
        # deterministiske faglige vurdering.

        del first["elapsed_seconds"]
        del second["elapsed_seconds"]

        self.assertEqual(
            first,
            second,
        )

    def test_issue_count_matches_report(self):

        result = self.assess()

        self.assertEqual(
            result["issue_count"],
            len(result["issues"]),
        )

    def test_assessment_is_independent_of_original_input(self):

        before = fingerprint(
            self.arguments()
        )

        result = self.assess()

        result["field_assessments"][0][
            "required_nullable"
        ] = True

        result["issues"].clear()

        self.assertEqual(
            before,
            fingerprint(self.arguments()),
        )


if __name__ == "__main__":

    unittest.main()
