"""Regressionstests af testdesignerens kontraktkorrektion."""

import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend.roerbot_analysis_method_review import (
    design_analysis_tests,
)

from projektstyring.backend.roerbot_analysis_result_contract import (
    AnalysisResultContractError,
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
    },
}


CONTRACT = {
    "version": 1,
    "kind": "records",
    "description": "Liste over registreringer.",
    "fields": [
        {
            "name": "identifier",
            "description": "Registreringens identifikation",
            "type": "string",
            "nullable": False,
            "unit": None,
        },
    ],
    "identity_fields": ["identifier"],
    "group_by": [],
    "ordering": {
        "mode": "unordered",
        "keys": [],
    },
}


DESIGN = {
    "status": "ready",
    "assumptions": [],
    "unresolved": [],
    "test_cases": [
        {
            "name": "normal",
            "category": "normal",
            "description": "To registreringer.",
            "data": {
                "TESTTABLE": [
                    {"ROWNUMBER": "1"},
                    {"ROWNUMBER": "2"},
                ],
            },
            "expected_result": [
                {"identifier": "1"},
                {"identifier": "2"},
            ],
        },
        {
            "name": "boundary",
            "category": "boundary",
            "description": "En registrering.",
            "data": {
                "TESTTABLE": [
                    {"ROWNUMBER": "3"},
                ],
            },
            "expected_result": [
                {"identifier": "3"},
            ],
        },
        {
            "name": "empty",
            "category": "empty",
            "description": "Ingen registreringer.",
            "data": {
                "TESTTABLE": [],
            },
            "expected_result": [],
        },
    ],
}


def invalid_design():

    design = deepcopy(DESIGN)

    design["test_cases"][2]["expected_result"] = None

    return design


class TestDesignCorrectionTests(unittest.TestCase):

    def design(self):

        return design_analysis_tests(
            question="Vis alle registreringer.",
            dataset_schema=SCHEMA,
            result_contract=CONTRACT,
        )

    @patch(MODULE + "._request_json")
    def test_correct_first_attempt(self, request):

        request.return_value = (
            deepcopy(DESIGN),
            {},
        )

        result = self.design()

        self.assertEqual(
            result["status"],
            "ready",
        )

        self.assertEqual(
            result["design_metadata"]["ai_calls"],
            1,
        )

        self.assertFalse(
            result["design_metadata"]["correction_used"]
        )

        request.assert_called_once()

    @patch(MODULE + "._request_json")
    def test_correct_invalid_result(self, request):

        request.side_effect = [
            (invalid_design(), {}),
            (deepcopy(DESIGN), {}),
        ]

        result = self.design()

        self.assertEqual(
            result["status"],
            "ready",
        )

        self.assertEqual(
            result["design_metadata"]["ai_calls"],
            2,
        )

        self.assertTrue(
            result["design_metadata"]["correction_used"]
        )

        self.assertEqual(
            result["test_cases"][2]["expected_result"],
            [],
        )

    @patch(MODULE + "._request_json")
    def test_correction_contains_error(self, request):

        request.side_effect = [
            (invalid_design(), {}),
            (deepcopy(DESIGN), {}),
        ]

        self.design()

        payload = request.call_args_list[1].kwargs[
            "payload"
        ]

        self.assertIn(
            "previous_contract_error",
            payload,
        )

        self.assertIn(
            "empty",
            payload["previous_contract_error"],
        )

        self.assertIn(
            "records",
            payload["previous_contract_error"],
        )

    @patch(MODULE + "._request_json")
    def test_correction_preserves_contract(self, request):

        request.side_effect = [
            (invalid_design(), {}),
            (deepcopy(DESIGN), {}),
        ]

        self.design()

        first = request.call_args_list[0].kwargs[
            "payload"
        ]

        second = request.call_args_list[1].kwargs[
            "payload"
        ]

        self.assertEqual(
            first["result_contract"],
            second["result_contract"],
        )

    @patch(MODULE + "._request_json")
    def test_no_program_disclosed(self, request):

        request.side_effect = [
            (invalid_design(), {}),
            (deepcopy(DESIGN), {}),
        ]

        self.design()

        for call in request.call_args_list:

            payload = call.kwargs["payload"]

            self.assertNotIn("program", payload)
            self.assertNotIn("code", payload)
            self.assertNotIn("actual_result", payload)

    @patch(MODULE + "._request_json")
    def test_unambiguous_result_wrapper(self, request):

        design = deepcopy(DESIGN)

        for case in design["test_cases"]:

            case["expected_result"] = {
                "records": case["expected_result"],
            }

        request.return_value = (design, {})

        result = self.design()

        self.assertEqual(result["status"], "ready")

        self.assertEqual(
            result["test_cases"],
            DESIGN["test_cases"],
        )

        self.assertEqual(
            len(
                result["design_metadata"][
                    "representation_corrections"
                ]
            ),
            3,
        )

        request.assert_called_once()

    @patch(MODULE + "._request_json")
    def test_ambiguous_result_wrapper_rejected(self, request):

        design = deepcopy(DESIGN)

        design["test_cases"][0]["expected_result"] = {
            "records": [],
            "other": 5,
        }

        request.side_effect = [
            (deepcopy(design), {}),
            (deepcopy(design), {}),
        ]

        with self.assertRaises(
            AnalysisResultContractError
        ):

            self.design()

        self.assertEqual(request.call_count, 2)

    @patch(MODULE + "._request_json")
    def test_retry_limit(self, request):

        request.side_effect = [
            (invalid_design(), {}),
            (invalid_design(), {}),
        ]

        with self.assertRaises(
            AnalysisResultContractError
        ):

            self.design()

        self.assertEqual(
            request.call_count,
            2,
        )


if __name__ == "__main__":
    unittest.main()
