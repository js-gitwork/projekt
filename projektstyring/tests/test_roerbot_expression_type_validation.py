"""Regressionstests for statisk type- og null-validering.

Testene anvender syntetiske data og deklarative udtryk.

Ingen AI-kald, databaseadgang eller projektspecifik
forretningslogik.
"""

import unittest

from projektstyring.backend.roerbot_expression_type_validation import (
    ExpressionType,
    ExpressionTypeValidationError,
    validate_expression_types,
    guaranteed_non_null_fields,
    validate_projection_type,
)


# ============================================================
# GENERISKE TESTBYGGESTEN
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


def unary(operator, operand):

    return {
        "operator": operator,
        "operand": operand,
    }


def binary(operator, left, right):

    return {
        "operator": operator,
        "left": left,
        "right": right,
    }


def compare(operator, left, right, comparison_type="decimal"):

    return {
        "operator": operator,
        "comparison_type": comparison_type,
        "left": left,
        "right": right,
    }


def logical(operator, *operands):

    return {
        "operator": operator,
        "operands": list(operands),
    }


def non_null(name):

    return unary(
        "not",
        unary(
            "is_null",
            field(name),
        ),
    )


# ============================================================
# TESTGRUNDLAG
# ============================================================

class ExpressionTypeValidationTests(unittest.TestCase):

    def setUp(self):

        self.schema = {
            "amount": {
                "type": "decimal_string_or_null",
            },
            "measured": {
                "type": "decimal_string_or_null",
            },
            "category": {
                "type": "integer_or_null",
            },
            "identifier": {
                "type": "string_or_null",
            },
            "row_id": {
                "type": "string",
            },
        }

        self.parameter_contract = {
            "version": 1,
            "parameters": [
                {
                    "name": "threshold",
                    "description": "Afvigelsesgraense",
                    "type": "decimal",
                    "unit": None,
                    "minimum": "0",
                    "maximum": None,
                    "allowed_values": [],
                },
            ],
        }

    def validate(
        self,
        expression,
        known_non_null=frozenset(),
    ):

        return validate_expression_types(
            expression,
            field_schema=self.schema,
            parameter_contract=self.parameter_contract,
            known_non_null=known_non_null,
        )

    def amount_positive(self):

        return compare(
            "gt",
            field("amount"),
            constant("0"),
        )


    # ========================================================
    # GRUNDLAEGGENDE TYPER
    # ========================================================

    def test_integer_constant(self):

        self.assertEqual(
            self.validate(constant(10)),
            ExpressionType("integer"),
        )

    def test_boolean_constant(self):

        self.assertEqual(
            self.validate(constant(True)),
            ExpressionType("boolean"),
        )

    def test_string_constant(self):

        self.assertEqual(
            self.validate(constant("ABC")),
            ExpressionType("string"),
        )

    def test_decimal_string_constant(self):

        self.assertEqual(
            self.validate(constant("1.25")),
            ExpressionType("numeric_literal"),
        )

    def test_null_constant(self):

        self.assertEqual(
            self.validate(constant(None)),
            ExpressionType("null", True),
        )

    def test_non_nullable_field(self):

        self.assertEqual(
            self.validate(field("row_id")),
            ExpressionType("string"),
        )

    def test_nullable_field(self):

        self.assertEqual(
            self.validate(field("amount")),
            ExpressionType("decimal_string", True),
        )

    def test_decimal_parameter(self):

        self.assertEqual(
            self.validate(parameter("threshold")),
            ExpressionType("decimal_string"),
        )


    # ========================================================
    # REFERENCER OG STRUKTUR
    # ========================================================

    def test_unknown_field_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(field("unknown"))

    def test_unknown_parameter_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(parameter("unknown"))

    def test_unknown_null_guarantee_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                field("amount"),
                frozenset({"unknown"}),
            )

    def test_unknown_operator_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate({
                "operator": "unsupported",
            })

    def test_unsupported_schema_type_rejected(self):

        self.schema["unsupported"] = {
            "type": "unknown_type",
        }

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(constant(True))


    # ========================================================
    # NULL-SIKKERHED
    # ========================================================

    def test_nullable_comparison_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                self.amount_positive()
            )

    def test_null_check_accepted(self):

        result = self.validate(
            unary(
                "is_null",
                field("amount"),
            )
        )

        self.assertEqual(
            result,
            ExpressionType("boolean"),
        )

    def test_guarded_comparison_accepted(self):

        result = self.validate(
            logical(
                "and",
                non_null("amount"),
                self.amount_positive(),
            )
        )

        self.assertEqual(
            result,
            ExpressionType("boolean"),
        )

    def test_guard_after_comparison_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                logical(
                    "and",
                    self.amount_positive(),
                    non_null("amount"),
                )
            )

    def test_wrong_field_guard_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                logical(
                    "and",
                    non_null("measured"),
                    self.amount_positive(),
                )
            )

    def test_nullable_arithmetic_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                binary(
                    "subtract",
                    field("amount"),
                    constant(1),
                )
            )

    def test_guarded_arithmetic_accepted(self):

        result = self.validate(
            binary(
                "subtract",
                field("amount"),
                field("measured"),
            ),
            frozenset({
                "amount",
                "measured",
            }),
        )

        self.assertEqual(
            result,
            ExpressionType("decimal"),
        )


    # ========================================================
    # LOGISK KORTSLUTNING
    # ========================================================

    def test_valid_or_short_circuit(self):

        result = self.validate(
            logical(
                "or",
                unary(
                    "is_null",
                    field("amount"),
                ),
                self.amount_positive(),
            )
        )

        self.assertEqual(
            result,
            ExpressionType("boolean"),
        )

    def test_invalid_or_short_circuit(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                logical(
                    "or",
                    non_null("amount"),
                    self.amount_positive(),
                )
            )

    def test_nested_and_propagates_guarantees(self):

        expression = logical(
            "and",
            logical(
                "and",
                non_null("amount"),
                non_null("measured"),
            ),
            compare(
                "gt",
                unary(
                    "absolute",
                    binary(
                        "subtract",
                        field("amount"),
                        field("measured"),
                    ),
                ),
                parameter("threshold"),
            ),
        )

        self.assertEqual(
            self.validate(expression),
            ExpressionType("boolean"),
        )

    def test_and_true_combines_guarantees(self):

        expression = logical(
            "and",
            non_null("amount"),
            non_null("measured"),
        )

        self.assertEqual(
            guaranteed_non_null_fields(
                expression,
                truth=True,
            ),
            frozenset({
                "amount",
                "measured",
            }),
        )

    def test_or_true_requires_common_guarantees(self):

        expression = logical(
            "or",
            non_null("amount"),
            non_null("measured"),
        )

        self.assertEqual(
            guaranteed_non_null_fields(
                expression,
                truth=True,
            ),
            frozenset(),
        )

    def test_or_false_combines_guarantees(self):

        expression = logical(
            "or",
            unary(
                "is_null",
                field("amount"),
            ),
            unary(
                "is_null",
                field("measured"),
            ),
        )

        self.assertEqual(
            guaranteed_non_null_fields(
                expression,
                truth=False,
            ),
            frozenset({
                "amount",
                "measured",
            }),
        )

    def test_non_boolean_logical_operand_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                logical(
                    "and",
                    constant(1),
                    constant(True),
                )
            )

    def test_non_boolean_not_operand_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                unary(
                    "not",
                    constant("ABC"),
                )
            )


    # ========================================================
    # OPERANDTYPER
    # ========================================================

    def test_text_in_arithmetic_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                binary(
                    "add",
                    constant("ABC"),
                    constant(1),
                )
            )

    def test_boolean_in_arithmetic_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                binary(
                    "add",
                    constant(True),
                    constant(1),
                )
            )

    def test_decimal_parameter_comparison(self):

        result = self.validate(
            compare(
                "gt",
                constant("1.5"),
                parameter("threshold"),
            )
        )

        self.assertEqual(
            result,
            ExpressionType("boolean"),
        )

    def test_string_comparison(self):

        result = self.validate(
            compare(
                "eq",
                field("row_id"),
                constant("001"),
                comparison_type="string",
            )
        )

        self.assertEqual(
            result,
            ExpressionType("boolean"),
        )

    def test_integer_in_string_comparison_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            self.validate(
                compare(
                    "eq",
                    field("row_id"),
                    constant(1),
                    comparison_type="string",
                )
            )


    # ========================================================
    # RESULTATKONTRAKTER
    # ========================================================

    def test_nullable_projection_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            validate_projection_type(
                self.validate(
                    field("identifier")
                ),
                result_field={
                    "name": "identifier",
                    "type": "string",
                    "nullable": False,
                },
            )

    def test_nullable_projection_allowed(self):

        validate_projection_type(
            self.validate(
                field("identifier")
            ),
            result_field={
                "name": "identifier",
                "type": "string",
                "nullable": True,
            },
        )

    def test_projection_inherits_filter_guarantees(self):

        predicate = logical(
            "and",
            non_null("amount"),
            self.amount_positive(),
        )

        self.validate(predicate)

        guarantees = guaranteed_non_null_fields(
            predicate,
            truth=True,
        )

        expression_type = self.validate(
            field("amount"),
            guarantees,
        )

        validate_projection_type(
            expression_type,
            result_field={
                "name": "amount",
                "type": "decimal",
                "nullable": False,
            },
        )

    def test_wrong_projection_type_rejected(self):

        with self.assertRaises(
            ExpressionTypeValidationError
        ):

            validate_projection_type(
                ExpressionType("boolean"),
                result_field={
                    "name": "amount",
                    "type": "decimal",
                    "nullable": False,
                },
            )

    def test_null_projection_allowed(self):

        validate_projection_type(
            self.validate(constant(None)),
            result_field={
                "name": "identifier",
                "type": "string",
                "nullable": True,
            },
        )


    # ========================================================
    # DETALJERET FEJLFEEDBACK
    # ========================================================

    def test_detailed_nullable_comparison_feedback(self):

        expression = compare(
            "eq",
            field("category"),
            constant(6),
        )

        with self.assertRaises(
            ExpressionTypeValidationError
        ) as captured:

            self.validate(expression)

        message = str(captured.exception)

        self.assertIn(
            "UNGUARDED_NULLABLE_VALUE",
            message,
        )

        self.assertIn(
            "category",
            message,
        )

        self.assertIn(
            "Operation: eq",
            message,
        )

        self.assertIn(
            "Nullable: True",
            message,
        )


if __name__ == "__main__":

    unittest.main()
