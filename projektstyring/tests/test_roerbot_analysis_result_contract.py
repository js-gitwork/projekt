"""Regressionstests af Rørbots resultatkontrakter."""

import unittest

from copy import deepcopy

from projektstyring.backend.roerbot_analysis_result_contract import (
    AnalysisResultContractError,
    validate_result_contract,
    result_contract_fingerprint,
    normalize_analysis_result,
    normalize_decimal,
    compare_analysis_results,
)


def make_field(
    name,
    value_type,
    *,
    nullable=False,
    unit=None,
):

    return {
        "name": name,
        "description": "Testfelt " + name,
        "type": value_type,
        "nullable": nullable,
        "unit": unit,
    }


CONTRACT = {
    "version": 1,
    "kind": "records",
    "description": "Syntetisk resultatkontrakt.",
    "fields": [
        make_field("identifier", "string"),
        make_field(
            "amount",
            "decimal",
            unit="meter",
        ),
    ],
    "identity_fields": ["identifier"],
    "group_by": [],
    "ordering": {
        "mode": "unordered",
        "keys": [],
    },
}


class AnalysisResultContractTests(unittest.TestCase):

    def test_valid_contract(self):

        self.assertEqual(
            validate_result_contract(CONTRACT),
            CONTRACT,
        )

    def test_decimal_normalization(self):

        for value in (
            "2.840000000000",
            "2.84",
            "2.840",
            "284E-2",
        ):

            with self.subTest(value=value):

                self.assertEqual(
                    normalize_decimal(value),
                    "2.84",
                )

    def test_decimal_precision_preserved(self):

        value = "123456789012345678901234567890.123456789"

        self.assertEqual(
            normalize_decimal(value),
            value,
        )

    def test_signed_zero(self):

        self.assertEqual(
            normalize_decimal("-0.000"),
            "0",
        )

    def test_no_rounding(self):

        result = compare_analysis_results(
            [
                {
                    "identifier": "001",
                    "amount": "2.841",
                },
            ],
            [
                {
                    "identifier": "001",
                    "amount": "2.84",
                },
            ],
            contract=CONTRACT,
        )

        self.assertFalse(result["equal"])

    def test_invalid_decimal(self):

        for value in (
            "NaN",
            "Infinity",
            "invalid",
            "1E+100000",
            2.84,
        ):

            with self.subTest(value=value):

                with self.assertRaises(
                    AnalysisResultContractError
                ):

                    normalize_decimal(value)

    def test_equivalent_decimal_results(self):

        result = compare_analysis_results(
            [
                {
                    "identifier": "001",
                    "amount": "2.8400",
                },
            ],
            [
                {
                    "identifier": "001",
                    "amount": "2.84",
                },
            ],
            contract=CONTRACT,
        )

        self.assertTrue(result["equal"])

        self.assertEqual(
            result["actual_fingerprint"],
            result["expected_fingerprint"],
        )

    def test_text_identification_preserved(self):

        rows = [
            {
                "identifier": "001,0",
                "amount": "2.00",
            },
        ]

        normalized = normalize_analysis_result(
            rows,
            contract=CONTRACT,
        )

        self.assertEqual(
            normalized[0]["identifier"],
            "001,0",
        )

    def test_missing_field_rejected(self):

        with self.assertRaises(
            AnalysisResultContractError
        ):

            normalize_analysis_result(
                [{"identifier": "001"}],
                contract=CONTRACT,
            )

    def test_extra_field_rejected(self):

        with self.assertRaises(
            AnalysisResultContractError
        ):

            normalize_analysis_result(
                [{
                    "identifier": "001",
                    "amount": "2",
                    "unexpected": True,
                }],
                contract=CONTRACT,
            )

    def test_unordered_comparison(self):

        rows = [
            {"identifier": "1", "amount": "3"},
            {"identifier": "2", "amount": "5"},
        ]

        result = compare_analysis_results(
            rows,
            list(reversed(rows)),
            contract=CONTRACT,
        )

        self.assertTrue(result["equal"])

    def test_preserved_order(self):

        contract = deepcopy(CONTRACT)

        contract["ordering"]["mode"] = "preserve"

        rows = [
            {"identifier": "1", "amount": "3"},
            {"identifier": "2", "amount": "5"},
        ]

        result = compare_analysis_results(
            rows,
            list(reversed(rows)),
            contract=contract,
        )

        self.assertFalse(result["equal"])

    def test_duplicates_preserved(self):

        row = {
            "identifier": "1",
            "amount": "2",
        }

        result = normalize_analysis_result(
            [row, row],
            contract=CONTRACT,
        )

        self.assertEqual(len(result), 2)

    def test_numeric_decimal_sorting(self):

        contract = deepcopy(CONTRACT)

        contract["ordering"] = {
            "mode": "sorted",
            "keys": [
                {
                    "field": "amount",
                    "direction": "asc",
                },
            ],
        }

        result = normalize_analysis_result(
            [
                {"identifier": "1", "amount": "10"},
                {"identifier": "2", "amount": "2"},
            ],
            contract=contract,
        )

        self.assertEqual(
            result[0]["amount"],
            "2",
        )

    def test_null_sorted_last(self):

        contract = deepcopy(CONTRACT)

        contract["fields"][1]["nullable"] = True

        contract["ordering"] = {
            "mode": "sorted",
            "keys": [
                {
                    "field": "amount",
                    "direction": "desc",
                },
            ],
        }

        result = normalize_analysis_result(
            [
                {"identifier": "1", "amount": None},
                {"identifier": "2", "amount": "2"},
                {"identifier": "3", "amount": "10"},
            ],
            contract=contract,
        )

        self.assertEqual(
            [row["amount"] for row in result],
            ["10", "2", None],
        )

    def test_null_not_zero(self):

        contract = deepcopy(CONTRACT)

        contract["fields"][1]["nullable"] = True

        result = compare_analysis_results(
            [{"identifier": "1", "amount": None}],
            [{"identifier": "1", "amount": "0"}],
            contract=contract,
        )

        self.assertFalse(result["equal"])

    def test_scalar_integer(self):

        contract = deepcopy(CONTRACT)

        contract.update({
            "kind": "scalar",
            "fields": [
                make_field("count", "integer"),
            ],
            "identity_fields": [],
            "ordering": {
                "mode": "preserve",
                "keys": [],
            },
        })

        self.assertEqual(
            normalize_analysis_result(
                10,
                contract=contract,
            ),
            10,
        )

        for value in (True, 10.0, "10"):

            with self.subTest(value=value):

                with self.assertRaises(
                    AnalysisResultContractError
                ):

                    normalize_analysis_result(
                        value,
                        contract=contract,
                    )

    def test_record(self):

        contract = deepcopy(CONTRACT)

        contract["kind"] = "record"

        contract["ordering"]["mode"] = "preserve"

        result = normalize_analysis_result(
            {
                "identifier": "1",
                "amount": "3.00",
            },
            contract=contract,
        )

        self.assertEqual(
            result["amount"],
            "3",
        )

    def test_grouped_result(self):

        contract = deepcopy(CONTRACT)

        contract["kind"] = "grouped"

        contract["group_by"] = ["identifier"]

        result = normalize_analysis_result(
            [
                {"identifier": "1", "amount": "2"},
                {"identifier": "2", "amount": "3"},
            ],
            contract=contract,
        )

        self.assertEqual(len(result), 2)

    def test_duplicate_group_rejected(self):

        contract = deepcopy(CONTRACT)

        contract["kind"] = "grouped"

        contract["group_by"] = ["identifier"]

        with self.assertRaises(
            AnalysisResultContractError
        ):

            normalize_analysis_result(
                [
                    {"identifier": "1", "amount": "2"},
                    {"identifier": "1", "amount": "3"},
                ],
                contract=contract,
            )

    def test_fingerprint_stability(self):

        first = result_contract_fingerprint(
            CONTRACT
        )

        second = result_contract_fingerprint(
            deepcopy(CONTRACT)
        )

        self.assertEqual(first, second)

    def test_contract_change_fingerprint(self):

        contract = deepcopy(CONTRACT)

        contract["fields"][1]["unit"] = "centimeter"

        self.assertNotEqual(
            result_contract_fingerprint(CONTRACT),
            result_contract_fingerprint(contract),
        )

    def test_no_input_mutation(self):

        contract = deepcopy(CONTRACT)

        rows = [
            {"identifier": "2", "amount": "3.00"},
            {"identifier": "1", "amount": "2.00"},
        ]

        original_rows = deepcopy(rows)

        normalize_analysis_result(
            rows,
            contract=contract,
        )

        self.assertEqual(rows, original_rows)

        self.assertEqual(contract, CONTRACT)

    def test_invalid_identity_field(self):

        contract = deepcopy(CONTRACT)

        contract["identity_fields"] = [
            "unknown",
        ]

        with self.assertRaises(
            AnalysisResultContractError
        ):

            validate_result_contract(contract)


if __name__ == "__main__":
    unittest.main()
