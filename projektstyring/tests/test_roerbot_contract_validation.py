"""Integration mellem resultatkontrakt og metodevalidering."""

import unittest

from copy import deepcopy

from projektstyring.backend.roerbot_analysis_method_validation import (
    validate_analysis_method,
)

from projektstyring.backend.roerbot_analysis_result_contract import (
    AnalysisResultContractError,
    result_contract_fingerprint,
)


CONTRACT = {
    "version": 1,
    "kind": "scalar",
    "description": "En beregnet decimalværdi.",
    "fields": [
        {
            "name": "amount",
            "description": "Beregnet værdi",
            "type": "decimal",
            "nullable": False,
            "unit": None,
        },
    ],
    "identity_fields": [],
    "group_by": [],
    "ordering": {
        "mode": "preserve",
        "keys": [],
    },
}


CODE = """
from decimal import Decimal

result = str(
    sum(
        (Decimal(value) for value in data["values"]),
        Decimal("0.0000"),
    )
)
"""


CASES = [
    {
        "name": "normal",
        "category": "normal",
        "description": "Summen af to decimalværdier.",
        "data": {
            "values": ["2.50", "0.34"],
        },
        "expected_result": "2.84",
    },
    {
        "name": "boundary",
        "category": "boundary",
        "description": "To værdier der ophæver hinanden.",
        "data": {
            "values": ["1.00", "-1.00"],
        },
        "expected_result": "0",
    },
    {
        "name": "empty",
        "category": "empty",
        "description": "Ingen værdier.",
        "data": {
            "values": [],
        },
        "expected_result": "0",
    },
]


class ContractValidationTests(unittest.TestCase):

    def validate(
        self,
        code=CODE,
        cases=None,
        contract=CONTRACT,
    ):

        return validate_analysis_method(
            code=code,
            test_cases=(
                deepcopy(CASES)
                if cases is None
                else cases
            ),
            result_contract=contract,
        )

    def test_equivalent_decimal_representations(self):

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

    def test_real_calculation_error(self):

        code = CODE + """
result = str(
    Decimal(result) + Decimal("0.001")
)
"""

        result = self.validate(code=code)

        self.assertFalse(
            result["all_tests_passed"]
        )

        self.assertEqual(
            result["failed_count"],
            3,
        )

    def test_wrong_output_type(self):

        code = CODE + "\nresult = float(result)\n"

        result = self.validate(code=code)

        self.assertFalse(
            result["all_tests_passed"]
        )

    def test_invalid_expected_result(self):

        cases = deepcopy(CASES)

        cases[0]["expected_result"] = 2.84

        with self.assertRaises(
            AnalysisResultContractError
        ):

            self.validate(cases=cases)

    def test_contract_fingerprint(self):

        result = self.validate()

        self.assertEqual(
            result["result_contract_fingerprint"],
            result_contract_fingerprint(CONTRACT),
        )

        self.assertTrue(
            result["result_contract_applied"]
        )

    def test_original_tests_not_modified(self):

        cases = deepcopy(CASES)

        original = deepcopy(cases)

        self.validate(cases=cases)

        self.assertEqual(
            cases,
            original,
        )

    def test_legacy_strict_comparison(self):

        result = self.validate(
            contract=None,
        )

        self.assertFalse(
            result["all_tests_passed"]
        )

        self.assertFalse(
            result["result_contract_applied"]
        )

    def test_normalized_actual_result(self):

        result = self.validate()

        first = result["results"][0]

        self.assertEqual(
            first["actual_result"],
            "2.84",
        )

        self.assertEqual(
            first["expected_result"],
            "2.84",
        )


if __name__ == "__main__":
    unittest.main()
