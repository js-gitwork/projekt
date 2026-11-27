"""Regressionstests af uafhængig metodekvalitetskontrol."""

import hashlib
import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend.roerbot_analysis_method_review import (
    AnalysisMethodReviewError,
    design_analysis_tests,
    review_analysis_method,
    validate_synthetic_data,
)


MODULE = (
    "projektstyring.backend."
    "roerbot_analysis_method_review"
)


SCHEMA = {
    "TESTTABLE": {
        "ROWNUMBER": {
            "type": "string",
        },
        "VALUE": {
            "type": "integer_or_null",
        },
    },
}


QUESTION = "Hvor mange rækker findes?"


CODE = 'result = len(data["TESTTABLE"])'


PROGRAM = {
    "status": "ready",
    "method": "Tæl alle rækker.",
    "code": CODE,
    "required_fields": {
        "TESTTABLE": ["ROWNUMBER"],
    },
    "assumptions": [],
    "unresolved": [],
    "code_fingerprint": hashlib.sha256(
        CODE.encode("utf-8")
    ).hexdigest(),
}


TEST_CASES = [
    {
        "name": "normal",
        "category": "normal",
        "description": "To rækker.",
        "data": {
            "TESTTABLE": [
                {"ROWNUMBER": "1"},
                {"ROWNUMBER": "2"},
            ],
        },
        "expected_result": 2,
    },
    {
        "name": "boundary",
        "category": "boundary",
        "description": "Præcis én række.",
        "data": {
            "TESTTABLE": [
                {"ROWNUMBER": "3"},
            ],
        },
        "expected_result": 1,
    },
    {
        "name": "empty",
        "category": "empty",
        "description": "Ingen rækker.",
        "data": {
            "TESTTABLE": [],
        },
        "expected_result": 0,
    },
]


DESIGN = {
    "status": "ready",
    "test_cases": TEST_CASES,
    "assumptions": [],
    "unresolved": [],
}


REVIEW = {
    "decision": "accept",
    "reason": "Programmet tæller rækker korrekt.",
    "supported_claims": [
        "Alle rækker tælles.",
    ],
    "issues": [],
    "limitations": [
        "Kun syntetiske testdata.",
    ],
    "recommendations": [],
}


class AnalysisMethodReviewTests(unittest.TestCase):

    def setUp(self):

        request_patch = patch(
            MODULE + "._request_json"
        )

        self.request = request_patch.start()

        self.addCleanup(request_patch.stop)

        self.request.side_effect = [
            (deepcopy(DESIGN), {}),
            (deepcopy(REVIEW), {}),
        ]

    def review(self, program=None):

        return review_analysis_method(
            question=QUESTION,
            dataset_schema=SCHEMA,
            program=(
                deepcopy(PROGRAM)
                if program is None
                else program
            ),
        )

    def test_complete_review(self):

        result = self.review()

        self.assertEqual(
            result["status"],
            "method_candidate_ready",
        )

        self.assertEqual(
            result["ai_calls"],
            2,
        )

        self.assertTrue(
            result["validation"]["all_tests_passed"]
        )

    def test_test_designer_has_no_program(self):

        self.review()

        first = self.request.call_args_list[0]

        payload = first.kwargs["payload"]

        self.assertEqual(
            set(payload),
            {
                "question",
                "dataset_schema",
                "evidence",
            },
        )

        self.assertNotIn(
            "program",
            payload,
        )

    def test_review_uses_program(self):

        self.review()

        second = self.request.call_args_list[1]

        payload = second.kwargs["payload"]

        self.assertEqual(
            payload["program"]["code"],
            CODE,
        )

        self.assertIn(
            "test_design",
            payload,
        )

    def test_failed_calculation_blocks_acceptance(self):

        program = deepcopy(PROGRAM)

        program["code"] = "result = 999"

        program["code_fingerprint"] = hashlib.sha256(
            program["code"].encode("utf-8")
        ).hexdigest()

        result = self.review(program)

        self.assertEqual(
            result["status"],
            "method_validation_failed",
        )

    def test_review_rejection(self):

        review = deepcopy(REVIEW)

        review["decision"] = "reject"

        review["issues"] = [
            "Test af faglig afvisning.",
        ]

        self.request.side_effect = [
            (deepcopy(DESIGN), {}),
            (review, {}),
        ]

        result = self.review()

        self.assertEqual(
            result["status"],
            "method_review_not_accepted",
        )

    def test_incomplete_design(self):

        self.request.side_effect = [
            ({
                "status": "insufficient_evidence",
                "test_cases": [],
                "assumptions": [],
                "unresolved": ["Ukendt faglig regel"],
            }, {}),
        ]

        result = self.review()

        self.assertEqual(
            result["status"],
            "test_design_incomplete",
        )

        self.assertEqual(
            self.request.call_count,
            1,
        )

    def test_modified_program_rejected(self):

        program = deepcopy(PROGRAM)

        program["code"] = "result = 123"

        with self.assertRaises(
            AnalysisMethodReviewError
        ):

            self.review(program)

        self.request.assert_not_called()

    def test_invalid_synthetic_field(self):

        cases = deepcopy(TEST_CASES)

        cases[0]["data"]["TESTTABLE"][0][
            "UNKNOWN"
        ] = 42

        with self.assertRaises(
            AnalysisMethodReviewError
        ):

            validate_synthetic_data(
                test_cases=cases,
                dataset_schema={
                    "TESTTABLE": {
                        "ROWNUMBER": {
                            "type": "string",
                        },
                    },
                },
            )

    def test_invalid_synthetic_type(self):

        cases = deepcopy(TEST_CASES)

        cases[0]["data"]["TESTTABLE"][0][
            "ROWNUMBER"
        ] = 1

        with self.assertRaises(
            AnalysisMethodReviewError
        ):

            validate_synthetic_data(
                test_cases=cases,
                dataset_schema={
                    "TESTTABLE": {
                        "ROWNUMBER": {
                            "type": "string",
                        },
                    },
                },
            )

    def test_duplicate_technical_identifier(self):

        cases = deepcopy(TEST_CASES)

        cases[0]["data"]["TESTTABLE"][1][
            "ROWNUMBER"
        ] = "1"

        with self.assertRaises(
            AnalysisMethodReviewError
        ):

            validate_synthetic_data(
                test_cases=cases,
                dataset_schema={
                    "TESTTABLE": {
                        "ROWNUMBER": {
                            "type": "string",
                        },
                    },
                },
            )

    def test_invalid_empty_case(self):

        cases = deepcopy(TEST_CASES)

        cases[2]["data"]["TESTTABLE"] = [
            {"ROWNUMBER": "99"},
        ]

        with self.assertRaises(
            AnalysisMethodReviewError
        ):

            validate_synthetic_data(
                test_cases=cases,
                dataset_schema={
                    "TESTTABLE": {
                        "ROWNUMBER": {
                            "type": "string",
                        },
                    },
                },
            )

    def test_no_automatic_memory_permission(self):

        result = self.review()

        self.assertFalse(
            result["method_memory_allowed"]
        )

        self.assertFalse(
            result["business_meaning_verified"]
        )

        self.assertFalse(
            result["production_security_approved"]
        )


if __name__ == "__main__":
    unittest.main()
