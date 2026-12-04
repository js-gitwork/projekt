"""Regressionstests for deklarativ kontrolplanlaegning.

Ansvar:
    Kontrollere strukturvalidering, statisk typekontrol,
    deterministisk beregning og kontrolleret AI-revision.

Alle datasæt er syntetiske.
AI-svar simuleres med unittest.mock.

Ingen eksterne AI-kald eller databaseadgang.
"""

import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_control_planner as planner,
)

from projektstyring.backend.roerbot_analysis_control_planner import (
    AnalysisControlPlanningError,
    validate_control_plan,
    create_control_plan,
    evaluate_control_plan,
)


# ============================================================
# GENERISKE UDTRYK
# ============================================================

def field(name):

    return {
        "operator": "field",
        "name": name,
    }


def constant(value):

    return {
        "operator": "constant",
        "value": value,
    }


def parameter(name):

    return {
        "operator": "parameter",
        "name": name,
    }


def non_null(name):

    return {
        "operator": "not",
        "operand": {
            "operator": "is_null",
            "operand": field(name),
        },
    }


def compare(operator, left, right):

    return {
        "operator": operator,
        "comparison_type": "decimal",
        "left": left,
        "right": right,
    }


# ============================================================
# FAELLES TESTGRUNDLAG
# ============================================================

class AnalysisControlPlannerTests(unittest.TestCase):

    def setUp(self):

        self.schema = {
            "MEASUREMENTS": {
                "ROWNUMBER": {
                    "type": "string",
                },
                "IDENTIFIER": {
                    "type": "string_or_null",
                },
                "AMOUNT": {
                    "type": "decimal_string_or_null",
                },
            },
        }

        self.result_contract = {
            "version": 1,
            "kind": "records",
            "description": (
                "Registreringer over en angivet graense."
            ),
            "fields": [
                {
                    "name": "identifier",
                    "description": "Identifikation",
                    "type": "string",
                    "nullable": True,
                    "unit": None,
                },
                {
                    "name": "amount",
                    "description": "Registreret maengde",
                    "type": "decimal",
                    "nullable": False,
                    "unit": None,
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
                    "description": "Graense",
                    "type": "decimal",
                    "unit": None,
                    "minimum": "0",
                    "maximum": None,
                    "allowed_values": [],
                },
            ],
        }

        self.control = {
            "version": 1,
            "status": "ready",
            "table": "MEASUREMENTS",
            "predicate": {
                "operator": "and",
                "operands": [
                    non_null("AMOUNT"),
                    compare(
                        "gt",
                        field("AMOUNT"),
                        parameter("threshold"),
                    ),
                ],
            },
            "projection": {
                "identifier": field("IDENTIFIER"),
                "amount": field("AMOUNT"),
            },
            "assumptions": [],
            "unresolved": [],
        }

        self.metadata = {
            "ai_calls": 1,
            "ai_seconds": 0.1,
        }

    def validate(self, control=None):

        return validate_control_plan(
            self.control if control is None else control,
            dataset_schema=self.schema,
            result_contract=self.result_contract,
            parameter_contract=self.parameter_contract,
        )

    def create(self):

        return create_control_plan(
            question="Find registreringer over graensen.",
            dataset_schema=self.schema,
            evidence=[],
            result_contract=self.result_contract,
            parameter_contract=self.parameter_contract,
        )

    def evaluate(
        self,
        rows,
        threshold="1",
        control=None,
    ):

        return evaluate_control_plan(
            control_plan=(
                self.control if control is None else control
            ),
            dataset_schema=self.schema,
            result_contract=self.result_contract,
            parameter_contract=self.parameter_contract,
            data={
                "MEASUREMENTS": rows,
            },
            parameters={
                "threshold": threshold,
            },
        )

    def row(self, number, identifier, amount):

        return {
            "ROWNUMBER": number,
            "IDENTIFIER": identifier,
            "AMOUNT": amount,
        }

    def invalid_null_control(self):

        control = deepcopy(self.control)

        control["predicate"] = compare(
            "gt",
            field("AMOUNT"),
            parameter("threshold"),
        )

        return control

    def blocked_control(self, status):

        return {
            "version": 1,
            "status": status,
            "table": None,
            "predicate": None,
            "projection": {},
            "assumptions": [],
            "unresolved": [
                "Kontrolgrundlaget er ikke tilstraekkeligt.",
            ],
        }


    # ========================================================
    # STRUKTURVALIDERING
    # ========================================================

    def test_valid_control_plan(self):

        result = self.validate()

        self.assertEqual(
            result,
            self.control,
        )

        self.assertIsNot(
            result,
            self.control,
        )

    def test_unknown_version_rejected(self):

        control = deepcopy(self.control)
        control["version"] = 2

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_unknown_status_rejected(self):

        control = deepcopy(self.control)
        control["status"] = "unknown"

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_extra_key_rejected(self):

        control = deepcopy(self.control)
        control["unexpected"] = True

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_unknown_table_rejected(self):

        control = deepcopy(self.control)
        control["table"] = "UNKNOWN"

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_unknown_field_rejected(self):

        control = deepcopy(self.control)

        control["projection"]["amount"] = field(
            "UNKNOWN"
        )

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_missing_projection_rejected(self):

        control = deepcopy(self.control)

        del control["projection"]["amount"]

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_extra_projection_rejected(self):

        control = deepcopy(self.control)

        control["projection"]["extra"] = constant(
            True
        )

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_unused_parameter_rejected(self):

        control = deepcopy(self.control)

        control["predicate"] = {
            "operator": "and",
            "operands": [
                non_null("AMOUNT"),
                compare(
                    "gt",
                    field("AMOUNT"),
                    constant("1"),
                ),
            ],
        }

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_ready_with_unresolved_rejected(self):

        control = deepcopy(self.control)

        control["unresolved"] = [
            "Ukendt feltbetydning.",
        ]

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)


    # ========================================================
    # STATISK TYPE- OG NULL-VALIDERING
    # ========================================================

    def test_unguarded_nullable_field_rejected(self):

        with self.assertRaises(
            AnalysisControlPlanningError
        ) as captured:

            self.validate(
                self.invalid_null_control()
            )

        self.assertIn(
            "UNGUARDED_NULLABLE_VALUE",
            str(captured.exception),
        )

    def test_non_boolean_predicate_rejected(self):

        control = deepcopy(self.control)

        control["predicate"] = parameter(
            "threshold"
        )

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)

    def test_nullable_required_projection_rejected(self):

        self.result_contract["fields"][0][
            "nullable"
        ] = False

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate()

    def test_wrong_projection_type_rejected(self):

        control = deepcopy(self.control)

        control["projection"]["amount"] = (
            constant(True)
        )

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.validate(control)


    # ========================================================
    # DETERMINISTISK BEREGNING
    # ========================================================

    def test_normal_result(self):

        result = self.evaluate([
            self.row("1", "001", "2"),
            self.row("2", "002", "0.5"),
        ])

        self.assertEqual(
            result["result"],
            [
                {
                    "identifier": "001",
                    "amount": "2",
                },
            ],
        )

        self.assertEqual(
            result["included_rows"],
            1,
        )

        self.assertEqual(
            result["excluded_rows"],
            1,
        )

    def test_exact_threshold_excluded(self):

        result = self.evaluate([
            self.row("1", "001", "1.0"),
        ])

        self.assertEqual(
            result["result"],
            [],
        )

    def test_null_amount_excluded(self):

        result = self.evaluate([
            self.row("1", "001", None),
        ])

        self.assertEqual(
            result["result"],
            [],
        )

    def test_null_identifier_preserved(self):

        result = self.evaluate([
            self.row("1", None, "2"),
        ])

        self.assertEqual(
            result["result"],
            [
                {
                    "identifier": None,
                    "amount": "2",
                },
            ],
        )

    def test_empty_dataset(self):

        result = self.evaluate([])

        self.assertEqual(
            result["result"],
            [],
        )

        self.assertEqual(
            result["evaluated_rows"],
            0,
        )

    def test_duplicates_preserved(self):

        result = self.evaluate([
            self.row("1", "001", "2"),
            self.row("2", "001", "2"),
        ])

        self.assertEqual(
            len(result["result"]),
            2,
        )

        self.assertEqual(
            result["result"][0],
            result["result"][1],
        )

    def test_parameter_changes_result(self):

        rows = [
            self.row("1", "001", "1.5"),
        ]

        first = self.evaluate(
            rows,
            threshold="1",
        )

        second = self.evaluate(
            rows,
            threshold="2",
        )

        self.assertEqual(
            len(first["result"]),
            1,
        )

        self.assertEqual(
            second["result"],
            [],
        )

        self.assertNotEqual(
            first["parameter_fingerprint"],
            second["parameter_fingerprint"],
        )

    def test_reproducible_result(self):

        rows = [
            self.row("1", "001", "2"),
        ]

        first = self.evaluate(rows)
        second = self.evaluate(rows)

        self.assertEqual(
            first["result"],
            second["result"],
        )

        self.assertEqual(
            first["result_fingerprint"],
            second["result_fingerprint"],
        )

    def test_evaluation_does_not_call_ai(self):

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            result = self.evaluate([
                self.row("1", "001", "2"),
            ])

        request.assert_not_called()

        self.assertEqual(
            result["ai_calls"],
            0,
        )

    def test_evaluation_preserves_inputs(self):

        rows = [
            self.row("1", "001", "2"),
        ]

        original_rows = deepcopy(rows)
        original_control = deepcopy(self.control)

        self.evaluate(rows)

        self.assertEqual(
            rows,
            original_rows,
        )

        self.assertEqual(
            self.control,
            original_control,
        )


    # ========================================================
    # BLOKEREDE KONTROLPLANER
    # ========================================================

    def test_unsupported_plan_accepted(self):

        control = self.blocked_control(
            "unsupported"
        )

        self.assertEqual(
            self.validate(control)["status"],
            "unsupported",
        )

    def test_insufficient_evidence_accepted(self):

        control = self.blocked_control(
            "insufficient_evidence"
        )

        self.assertEqual(
            self.validate(control)["status"],
            "insufficient_evidence",
        )

    def test_blocked_plan_cannot_execute(self):

        control = self.blocked_control(
            "unsupported"
        )

        with self.assertRaises(
            AnalysisControlPlanningError
        ):

            self.evaluate(
                [],
                control=control,
            )


    # ========================================================
    # SIMULERET AI-KOMMUNIKATION
    # ========================================================

    def test_ai_plan_accepted_first_attempt(self):

        with patch.object(
            planner,
            "_request_json",
            return_value=(
                deepcopy(self.control),
                deepcopy(self.metadata),
            ),
        ) as request:

            result = self.create()

        self.assertEqual(
            request.call_count,
            1,
        )

        self.assertEqual(
            result["status"],
            "ready",
        )

        self.assertFalse(
            result["revision_attempted"]
        )

        self.assertTrue(
            result["static_type_validation_passed"]
        )

    def test_ai_receives_only_independent_context(self):

        with patch.object(
            planner,
            "_request_json",
            return_value=(
                deepcopy(self.control),
                deepcopy(self.metadata),
            ),
        ) as request:

            self.create()

        payload = request.call_args.kwargs[
            "payload"
        ]

        self.assertEqual(
            set(payload),
            {
                "question",
                "dataset_schema",
                "evidence",
                "result_contract",
                "parameter_contract",
            },
        )

    def test_invalid_ai_plan_can_be_revised(self):

        invalid = self.invalid_null_control()

        with patch.object(
            planner,
            "_request_json",
            side_effect=[
                (
                    invalid,
                    deepcopy(self.metadata),
                ),
                (
                    deepcopy(self.control),
                    deepcopy(self.metadata),
                ),
            ],
        ) as request:

            result = self.create()

        self.assertEqual(
            request.call_count,
            2,
        )

        self.assertEqual(
            result["ai_calls"],
            2,
        )

        self.assertTrue(
            result["revision_attempted"]
        )

        self.assertEqual(
            result["status"],
            "ready",
        )

        self.assertEqual(
            len(result["validation_errors"]),
            1,
        )

        revision_payload = (
            request.call_args_list[1].kwargs[
                "payload"
            ]
        )

        self.assertEqual(
            set(revision_payload),
            {
                "original_context",
                "rejected_control_plan",
                "validation_error",
            },
        )

        self.assertEqual(
            revision_payload["rejected_control_plan"],
            invalid,
        )

        self.assertIn(
            "AMOUNT",
            revision_payload["validation_error"],
        )

    def test_invalid_revision_rejected(self):

        invalid = self.invalid_null_control()

        with patch.object(
            planner,
            "_request_json",
            side_effect=[
                (
                    deepcopy(invalid),
                    deepcopy(self.metadata),
                ),
                (
                    deepcopy(invalid),
                    deepcopy(self.metadata),
                ),
            ],
        ) as request:

            with self.assertRaises(
                AnalysisControlPlanningError
            ):

                self.create()

        self.assertEqual(
            request.call_count,
            2,
        )

    def test_unsupported_schema_skips_ai(self):

        self.schema["SECOND_TABLE"] = {
            "ROWNUMBER": {
                "type": "string",
            },
        }

        with patch.object(
            planner,
            "_request_json",
        ) as request:

            result = self.create()

        request.assert_not_called()

        self.assertEqual(
            result["status"],
            "unsupported",
        )

        self.assertEqual(
            result["ai_calls"],
            0,
        )


if __name__ == "__main__":

    unittest.main()
