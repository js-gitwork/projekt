"""Tests af Rørbots generelle analysemetodevalidering."""

import unittest

from copy import deepcopy

from projektstyring.backend.roerbot_analysis_method_validation import (
    AnalysisMethodValidationError,
    validate_analysis_method,
)


CODE = """
result = sum(data["values"])
"""


TEST_CASES = [
    {
        "name": "normal_values",
        "category": "normal",
        "description": "Summen af tre positive tal.",
        "data": {
            "values": [2, 3, 5],
        },
        "expected_result": 10,
    },
    {
        "name": "boundary_values",
        "category": "boundary",
        "description": "Positive og negative værdier.",
        "data": {
            "values": [-5, 5, 0],
        },
        "expected_result": 0,
    },
    {
        "name": "empty_values",
        "category": "empty",
        "description": "Ingen værdier.",
        "data": {
            "values": [],
        },
        "expected_result": 0,
    },
]


class AnalysisMethodValidationTests(unittest.TestCase):

    def validate(
        self,
        code=CODE,
        cases=None,
    ):

        return validate_analysis_method(
            code=code,
            test_cases=(
                deepcopy(TEST_CASES)
                if cases is None
                else cases
            ),
        )

    def test_correct_method(self):

        result = self.validate()

        self.assertTrue(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["passed_count"],
            3,
        )

        self.assertEqual(
            result["sandbox_calls"],
            6,
        )

    def test_wrong_calculation(self):

        result = self.validate(
            code="result = len(data[\"values\"])"
        )

        self.assertFalse(
            result["all_tests_passed"]
        )

        self.assertGreater(
            result["failed_count"],
            0,
        )

    def test_hardcoded_result(self):

        result = self.validate(
            code="result = 10"
        )

        self.assertFalse(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["passed_count"],
            1,
        )

    def test_missing_category(self):

        cases = deepcopy(TEST_CASES)

        cases[2]["category"] = "normal"

        with self.assertRaises(
            AnalysisMethodValidationError
        ):

            self.validate(cases=cases)

    def test_duplicate_test_name(self):

        cases = deepcopy(TEST_CASES)

        cases[1]["name"] = cases[0]["name"]

        with self.assertRaises(
            AnalysisMethodValidationError
        ):

            self.validate(cases=cases)

    def test_too_few_tests(self):

        with self.assertRaises(
            AnalysisMethodValidationError
        ):

            self.validate(
                cases=TEST_CASES[:2]
            )

    def test_execution_failure(self):

        result = self.validate(
            code="result = 1 / 0"
        )

        self.assertFalse(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["failed_count"],
            3,
        )

    def test_reproducible_execution(self):

        result = self.validate()

        for case in result["results"]:

            self.assertTrue(
                case["reproducible"]
            )

    def test_test_data_not_modified(self):

        cases = deepcopy(TEST_CASES)

        original = deepcopy(cases)

        self.validate(cases=cases)

        self.assertEqual(
            cases,
            original,
        )

    def test_exact_result_types(self):

        result = self.validate(
            code="result = float(sum(data[\"values\"]))"
        )

        self.assertFalse(
            result["all_tests_passed"]
        )

    def test_no_false_verification(self):

        result = self.validate()

        self.assertTrue(
            result["all_tests_passed"]
        )

        self.assertFalse(
            result["business_meaning_verified"]
        )

        self.assertFalse(
            result["production_security_approved"]
        )


# ============================================================
# PARAMETRISERET METODEVALIDERING
# ============================================================

class ParameterizedMethodValidationTests(unittest.TestCase):
    """Test parameterdækning, integritet og reproducerbarhed."""

    def setUp(self):
        self.contract = {
            "version": 1,
            "parameters": [{
                "name": "threshold",
                "description": "Afvigelsesgraense",
                "type": "decimal",
                "unit": "meter",
                "minimum": "0",
                "maximum": None,
                "allowed_values": [],
            }],
        }

        self.code = """
from decimal import Decimal
threshold = Decimal(parameters["threshold"])
result = [v for v in data["values"] if Decimal(v) > threshold]
"""

        self.cases = [
            {
                "name": name,
                "category": name,
                "description": "Syntetisk parametertest: " + name,
                "data": {"values": values},
                "parameters": {"threshold": threshold},
                "expected_result": expected,
            }
            for name, values, threshold, expected in (
                ("normal", ["1", "2", "2.84"], "1", ["2", "2.84"]),
                ("boundary", ["1", "2", "2.84"], "2", ["2.84"]),
                ("empty", [], "1", []),
            )
        ]

    def validate(self, code=None):
        return validate_analysis_method(
            code=self.code if code is None else code,
            test_cases=self.cases,
            parameter_contract=self.contract,
        )

    def assert_invalid(self):
        with self.assertRaises(AnalysisMethodValidationError):
            self.validate()

    def test_correct_parameterized_method(self):
        result = self.validate()

        self.assertTrue(result["all_tests_passed"])
        self.assertTrue(result["parameter_contract_applied"])
        self.assertEqual(result["sandbox_calls"], 6)

        self.assertEqual(
            result["parameter_coverage"]["threshold"],
            [["normal", "boundary"]],
        )

    def test_hardcoded_threshold_is_detected(self):
        code = self.code.replace(
            "Decimal(parameters[\"threshold\"])",
            "Decimal(\"1\")",
        )

        self.assertNotEqual(code, self.code)

        result = self.validate(code)

        self.assertFalse(result["all_tests_passed"])
        self.assertEqual(result["failed_count"], 1)

    def test_missing_parameter(self):
        self.cases[0]["parameters"] = {}
        self.assert_invalid()

    def test_invalid_parameter(self):
        self.cases[0]["parameters"]["threshold"] = "-1"
        self.assert_invalid()

    def test_unknown_parameter(self):
        self.cases[0]["parameters"]["unknown"] = 5
        self.assert_invalid()

    def test_insufficient_parameter_variation(self):
        self.cases[1]["parameters"]["threshold"] = "1"
        self.assert_invalid()

    def test_equivalent_decimals_are_not_variation(self):
        self.cases[1]["parameters"]["threshold"] = "1.00"
        self.assert_invalid()

    def test_changed_data_is_not_parameter_coverage(self):
        self.cases[1]["data"]["values"].append("5")
        self.assert_invalid()

    def test_identical_expected_results_are_not_coverage(self):
        self.cases[1]["expected_result"] = deepcopy(
            self.cases[0]["expected_result"]
        )
        self.assert_invalid()

    def test_parameter_fingerprints_are_distinct(self):
        first, second = self.validate()["results"][:2]

        self.assertEqual(
            first["input_fingerprint"],
            second["input_fingerprint"],
        )

        for field in (
            "parameter_fingerprint",
            "execution_fingerprint",
        ):
            self.assertNotEqual(
                first[field],
                second[field],
            )

    def test_original_test_parameters_are_not_modified(self):
        self.cases[0]["parameters"]["threshold"] = "1.000"

        original = deepcopy(self.cases)

        self.assertTrue(self.validate()["all_tests_passed"])
        self.assertEqual(self.cases, original)

    def test_parameter_fingerprint_mismatch(self):
        from unittest.mock import patch

        from projektstyring.backend import (
            roerbot_analysis_method_validation as module,
        )

        original_execute = module.execute_analysis

        def execute_with_wrong_fingerprint(**kwargs):
            result = original_execute(**kwargs)
            result["parameter_fingerprint"] = "0" * 64
            return result

        with patch.object(
            module,
            "execute_analysis",
            side_effect=execute_with_wrong_fingerprint,
        ):
            result = self.validate()

        self.assertFalse(result["all_tests_passed"])
        self.assertEqual(result["failed_count"], 3)

        for case in result["results"]:
            self.assertIn(
                "parameter_fingerprint_mismatch",
                case["issues"],
            )


if __name__ == "__main__":
    unittest.main()
