"""Regressionstests af Rørbots generelle dataforsyning."""

import unittest

from unittest.mock import patch

from projektstyring.backend.roerbot_analysis_data_loader import (
    AnalysisDataError,
    load_analysis_data,
    normalize_analysis_value,
)


SCHEMA = {
    "TESTTABLE": {
        "ROWNUMBER": {
            "type": "string",
        },
        "LABEL": {
            "type": "string_or_null",
        },
        "CATEGORY": {
            "type": "integer_or_null",
        },
        "AMOUNT": {
            "type": "decimal_string_or_null",
        },
    },
}


REQUIRED_FIELDS = {
    "TESTTABLE": [
        "LABEL",
        "CATEGORY",
        "AMOUNT",
    ],
}


def make_row(number):

    return {
        "ROWNUMBER": number,
        "LABEL": "001",
        "CATEGORY": 6,
        "AMOUNT": "29.70",
    }


def make_page(
    rows,
    *,
    total=None,
    offset=0,
):

    if total is None:
        total = len(rows)

    return {
        "source": "c5",
        "table": "TESTTABLE",
        "project_id": "VTEST",
        "rows": rows,
        "returned_rows": len(rows),
        "total_rows": total,
        "limit": 100,
        "offset": offset,
        "has_more": offset + len(rows) < total,
    }


class AnalysisDataLoaderTests(unittest.TestCase):

    def load(self):

        return load_analysis_data(
            project_id="VTEST",
            dataset_schema=SCHEMA,
            required_fields=REQUIRED_FIELDS,
        )

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_complete_dataset(self, reader):

        reader.return_value = make_page(
            [make_row(1)]
        )

        result = self.load()

        row = result["data"]["TESTTABLE"][0]

        self.assertEqual(row["ROWNUMBER"], "1")
        self.assertEqual(row["LABEL"], "001")
        self.assertEqual(row["CATEGORY"], 6)
        self.assertEqual(row["AMOUNT"], "29.70")

        self.assertTrue(result["data_complete"])
        self.assertEqual(result["total_rows"], 1)

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_multiple_pages(self, reader):

        reader.side_effect = [
            make_page(
                [make_row(i) for i in range(100)],
                total=101,
            ),
            make_page(
                [make_row(100)],
                total=101,
                offset=100,
            ),
        ]

        result = self.load()

        self.assertEqual(result["total_rows"], 101)
        self.assertEqual(result["c5_reads"], 2)

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_empty_dataset(self, reader):

        reader.return_value = make_page([])

        result = self.load()

        self.assertEqual(result["total_rows"], 0)
        self.assertEqual(result["data"]["TESTTABLE"], [])

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_changed_row_count(self, reader):

        reader.side_effect = [
            make_page(
                [make_row(i) for i in range(100)],
                total=101,
            ),
            make_page(
                [make_row(100)],
                total=102,
                offset=100,
            ),
        ]

        with self.assertRaises(AnalysisDataError):
            self.load()

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_duplicate_row_id(self, reader):

        reader.return_value = make_page([
            make_row(1),
            make_row(1),
        ])

        with self.assertRaises(AnalysisDataError):
            self.load()

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_missing_field(self, reader):

        row = make_row(1)

        del row["AMOUNT"]

        reader.return_value = make_page([row])

        with self.assertRaises(AnalysisDataError):
            self.load()

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_incomplete_page(self, reader):

        reader.return_value = make_page(
            [make_row(1)],
            total=2,
        )

        with self.assertRaises(AnalysisDataError):
            self.load()

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_wrong_project(self, reader):

        page = make_page([make_row(1)])

        page["project_id"] = "VOTHER"

        reader.return_value = page

        with self.assertRaises(AnalysisDataError):
            self.load()

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_row_limit(self, reader):

        reader.return_value = make_page(
            [make_row(1)],
            total=10001,
        )

        with self.assertRaises(AnalysisDataError):
            self.load()

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_unplanned_field(self, reader):

        with self.assertRaises(AnalysisDataError):

            load_analysis_data(
                project_id="VTEST",
                dataset_schema=SCHEMA,
                required_fields={
                    "TESTTABLE": ["UNKNOWN"],
                },
            )

        reader.assert_not_called()

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_fingerprint_reproducibility(self, reader):

        reader.return_value = make_page(
            [make_row(1)]
        )

        first = self.load()

        second = self.load()

        self.assertEqual(
            first["data_fingerprint"],
            second["data_fingerprint"],
        )

    def test_decimal_normalization(self):

        self.assertEqual(
            normalize_analysis_value(
                "29.70",
                "decimal_string_or_null",
            ),
            "29.70",
        )

    def test_invalid_decimal(self):

        for value in ("invalid", "NaN", "Infinity"):

            with self.subTest(value=value):

                with self.assertRaises(AnalysisDataError):

                    normalize_analysis_value(
                        value,
                        "decimal_string_or_null",
                    )

    def test_integer_normalization(self):

        self.assertEqual(
            normalize_analysis_value(
                "6",
                "integer_or_null",
            ),
            6,
        )

    def test_invalid_integer(self):

        for value in ("6.5", True, 6.5):

            with self.subTest(value=value):

                with self.assertRaises(AnalysisDataError):

                    normalize_analysis_value(
                        value,
                        "integer_or_null",
                    )

    def test_null_values(self):

        self.assertIsNone(
            normalize_analysis_value(
                None,
                "decimal_string_or_null",
            )
        )

        with self.assertRaises(AnalysisDataError):

            normalize_analysis_value(
                None,
                "string",
            )

    @patch(
        "projektstyring.backend."
        "roerbot_analysis_data_loader.read_project_data"
    )
    def test_no_false_verification(self, reader):

        reader.return_value = make_page(
            [make_row(1)]
        )

        result = self.load()

        self.assertFalse(
            result["consistent_snapshot_verified"]
        )

        self.assertFalse(
            result["business_meaning_verified"]
        )

        self.assertFalse(
            result["production_security_approved"]
        )


if __name__ == "__main__":
    unittest.main()
