"""Regressionstests for deklarative faglige udtryk.

Kontrollerer:
    Aritmetiske operationer.
    Præcise sammenligningsoperatorer.
    Parameter- og feltreferencer.
    Null-værdier og logisk kortslutning.
    Fuldstændig strukturel validering.
    Begrænsning af udtrykkenes kompleksitet.

Ingen AI-kald eller databaseadgang.
"""

import unittest

from copy import deepcopy
from decimal import Decimal

from projektstyring.backend.roerbot_expression_evaluator import (
    evaluate_expression,
    validate_expression,
    ExpressionEvaluationError,
    MAX_EXPRESSION_DEPTH,
    MAX_EXPRESSION_NODES,
)


# ============================================================
# GENERELLE TESTHJÆLPERE
# ============================================================

def constant(value):

    return {
        "operator": "constant",
        "value": value,
    }


def field(name):

    return {
        "operator": "field",
        "name": name,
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


def comparison(
    operator,
    left,
    right,
    comparison_type="decimal",
):

    return {
        "operator": operator,
        "left": left,
        "right": right,
        "comparison_type": comparison_type,
    }


def logical(operator, *operands):

    return {
        "operator": operator,
        "operands": list(operands),
    }


# ============================================================
# TEST AF BEREGNINGER
# ============================================================

class ExpressionCalculationTests(unittest.TestCase):

    def evaluate(
        self,
        expression,
        row=None,
        parameters=None,
    ):

        return evaluate_expression(
            expression,
            row={} if row is None else row,
            parameters={} if parameters is None else parameters,
        )

    def test_strict_greater_than(self):

        expression = comparison(
            "gt",
            constant("1.0"),
            constant("1"),
        )

        self.assertIs(
            self.evaluate(expression),
            False,
        )

    def test_inclusive_greater_than(self):

        expression = comparison(
            "gte",
            constant("1.0"),
            constant("1"),
        )

        self.assertIs(
            self.evaluate(expression),
            True,
        )

    def test_strict_less_than(self):

        expression = comparison(
            "lt",
            constant("1.0"),
            constant("1"),
        )

        self.assertIs(
            self.evaluate(expression),
            False,
        )

    def test_inclusive_less_than(self):

        expression = comparison(
            "lte",
            constant("1.0"),
            constant("1"),
        )

        self.assertIs(
            self.evaluate(expression),
            True,
        )

    def test_decimal_equality(self):

        self.assertIs(
            self.evaluate(
                comparison(
                    "eq",
                    constant("12"),
                    constant("12.000"),
                )
            ),
            True,
        )

    def test_decimal_inequality(self):

        self.assertIs(
            self.evaluate(
                comparison(
                    "ne",
                    constant("12"),
                    constant("12.000"),
                )
            ),
            False,
        )

    def test_text_identifiers_remain_distinct(self):

        self.assertIs(
            self.evaluate(
                comparison(
                    "eq",
                    constant("001"),
                    constant("1"),
                    comparison_type="string",
                )
            ),
            False,
        )

    def test_exact_decimal_addition(self):

        result = self.evaluate(
            binary(
                "add",
                constant("0.1"),
                constant("0.2"),
            )
        )

        self.assertEqual(
            result,
            Decimal("0.3"),
        )

    def test_subtraction_and_absolute(self):

        expression = unary(
            "absolute",
            binary(
                "subtract",
                constant("26.86"),
                constant("29.70"),
            ),
        )

        self.assertEqual(
            self.evaluate(expression),
            Decimal("2.84"),
        )

    def test_multiplication(self):

        self.assertEqual(
            self.evaluate(
                binary(
                    "multiply",
                    constant("1.5"),
                    constant("2.4"),
                )
            ),
            Decimal("3.6"),
        )

    def test_division(self):

        self.assertEqual(
            self.evaluate(
                binary(
                    "divide",
                    constant("10"),
                    constant("4"),
                )
            ),
            Decimal("2.5"),
        )

    def test_division_by_zero(self):

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            self.evaluate(
                binary(
                    "divide",
                    constant(1),
                    constant(0),
                )
            )

    def test_parameterized_comparison(self):

        expression = comparison(
            "gt",
            field("value"),
            parameter("threshold"),
        )

        for threshold, expected in (
            ("1", True),
            ("2", True),
            ("3", False),
        ):

            with self.subTest(threshold=threshold):

                self.assertIs(
                    self.evaluate(
                        expression,
                        row={"value": "2.84"},
                        parameters={
                            "threshold": threshold,
                        },
                    ),
                    expected,
                )

    def test_null_guard(self):

        expression = logical(
            "and",
            unary(
                "not",
                unary(
                    "is_null",
                    field("value"),
                ),
            ),
            comparison(
                "gt",
                field("value"),
                constant(0),
            ),
        )

        self.assertIs(
            self.evaluate(
                expression,
                row={"value": None},
            ),
            False,
        )

    def test_valid_short_circuit(self):

        expression = logical(
            "and",
            constant(False),
            binary(
                "divide",
                constant(1),
                constant(0),
            ),
        )

        self.assertIs(
            self.evaluate(expression),
            False,
        )

    def test_boolean_is_not_decimal(self):

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            self.evaluate(
                unary(
                    "decimal",
                    constant(True),
                )
            )

    def test_float_is_rejected(self):

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            self.evaluate(
                unary(
                    "decimal",
                    field("value"),
                ),
                row={"value": 0.1},
            )

    def test_non_finite_decimal(self):

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            self.evaluate(
                unary(
                    "decimal",
                    constant("NaN"),
                )
            )

    def test_expression_and_input_remain_unchanged(self):

        expression = comparison(
            "gt",
            field("value"),
            parameter("threshold"),
        )

        row = {"value": "2.84"}
        parameters = {"threshold": "1"}

        original = deepcopy(
            (expression, row, parameters)
        )

        self.evaluate(
            expression,
            row=row,
            parameters=parameters,
        )

        self.assertEqual(
            (expression, row, parameters),
            original,
        )


# ============================================================
# TEST AF STRUKTUREL VALIDERING
# ============================================================

class ExpressionStructureTests(unittest.TestCase):

    def validate(
        self,
        expression,
        fields=None,
        parameters=None,
    ):

        return validate_expression(
            expression,
            allowed_fields=(
                set() if fields is None else fields
            ),
            allowed_parameters=(
                set() if parameters is None else parameters
            ),
        )

    def assert_invalid(self, expression):

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            self.validate(expression)

    def test_valid_expression(self):

        self.validate(
            comparison(
                "gt",
                field("value"),
                parameter("threshold"),
            ),
            fields={"value"},
            parameters={"threshold"},
        )

    def test_unknown_operator(self):

        self.assert_invalid({
            "operator": "execute",
        })

    def test_unknown_field(self):

        self.assert_invalid(
            field("unknown")
        )

    def test_unknown_parameter(self):

        self.assert_invalid(
            parameter("unknown")
        )

    def test_missing_operand(self):

        self.assert_invalid({
            "operator": "absolute",
        })

    def test_unknown_expression_key(self):

        expression = constant(1)

        expression["extra"] = True

        self.assert_invalid(expression)

    def test_unknown_comparison_type(self):

        self.assert_invalid(
            comparison(
                "eq",
                constant(1),
                constant(1),
                comparison_type="unknown",
            )
        )

    def test_invalid_boolean_ordering(self):

        self.assert_invalid(
            comparison(
                "gt",
                constant(True),
                constant(False),
                comparison_type="boolean",
            )
        )

    def test_empty_logical_expression(self):

        self.assert_invalid(
            logical("and")
        )

    def test_invalid_constant(self):

        self.assert_invalid(
            constant({"unexpected": "object"})
        )

    def test_oversized_constant(self):

        self.assert_invalid(
            constant("x" * 2001)
        )

    def test_maximum_depth(self):

        expression = constant(True)

        for _ in range(MAX_EXPRESSION_DEPTH + 1):

            expression = unary(
                "not",
                expression,
            )

        self.assert_invalid(expression)

    def test_maximum_node_count(self):

        branches = [
            logical(
                "and",
                *[
                    constant(True)
                    for _ in range(20)
                ],
            )
            for _ in range(
                MAX_EXPRESSION_NODES // 20 + 1
            )
        ]

        self.assert_invalid(
            logical("and", *branches)
        )

    def test_hidden_invalid_operator_in_and(self):

        expression = logical(
            "and",
            constant(False),
            {"operator": "unknown"},
        )

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            evaluate_expression(
                expression,
                row={},
                parameters={},
            )

    def test_hidden_invalid_operator_in_or(self):

        expression = logical(
            "or",
            constant(True),
            {"operator": "unknown"},
        )

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            evaluate_expression(
                expression,
                row={},
                parameters={},
            )

    def test_hidden_missing_field(self):

        expression = logical(
            "and",
            constant(False),
            field("missing"),
        )

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            evaluate_expression(
                expression,
                row={},
                parameters={},
            )

    def test_hidden_missing_parameter(self):

        expression = logical(
            "or",
            constant(True),
            parameter("missing"),
        )

        with self.assertRaises(
            ExpressionEvaluationError
        ):

            evaluate_expression(
                expression,
                row={},
                parameters={},
            )


if __name__ == "__main__":

    unittest.main()
