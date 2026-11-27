"""Regressionstests af analyseplanens status og evidens."""

import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend.roerbot_query_runner import (
    plan_general_analysis,
)


RUNNER = "projektstyring.backend.roerbot_query_runner"

PLANNER = "projektstyring.backend.roerbot_analysis_planner"

BINDING = "projektstyring.backend.roerbot_query_planner"


class AnalysisPlanStatusTests(unittest.TestCase):

    def setUp(self):

        self.binding = {
            "result_contract": {"test": True},
            "result_contract_fingerprint": "test_hash",
        }

        self.prepared = {
            "dataset_schema": {
                "TESTTABLE": {
                    "ROWNUMBER": {
                        "type": "string",
                    },
                },
            },
            "evidence": [],
            "caveats": [
                "Faglig feltbinding er foreløbig.",
            ],
            "unresolved": [],
        }

        self.program = {
            "status": "ready",
            "unresolved": [],
            "technical_validation_passed": True,
            "result_contract": {"test": True},
            "result_contract_fingerprint": "test_hash",
        }

        self.generator = None

    def plan(self):

        with (
            patch(
                BINDING + ".create_knowledge_binding_plan",
                return_value=deepcopy(self.binding),
            ),
            patch(
                RUNNER + ".investigate_binding_candidates",
                return_value={},
            ),
            patch(
                RUNNER + ".prepare_analysis_dataset_schema",
                return_value=self.prepared,
            ),
            patch(
                PLANNER + ".create_analysis_program",
                return_value=deepcopy(self.program),
            ) as generator,
        ):

            self.generator = generator

            return plan_general_analysis(
                question="Tæl registreringerne.",
                project_id="VTEST",
            )

    def test_ready_program(self):

        result = self.plan()

        self.assertEqual(
            result["status"],
            "analysis_program_ready",
        )

    def test_unresolved_blocks_ready(self):

        self.program["unresolved"] = [
            "Nødvendigt felt mangler.",
        ]

        result = self.plan()

        self.assertEqual(
            result["status"],
            "analysis_program_blocked",
        )

        self.assertEqual(
            result["unresolved"],
            self.program["unresolved"],
        )

    def test_missing_technical_validation_blocks_ready(self):

        self.program["technical_validation_passed"] = False

        result = self.plan()

        self.assertEqual(
            result["status"],
            "analysis_program_blocked",
        )

    def test_insufficient_data(self):

        self.program["status"] = "insufficient_data"

        self.program["unresolved"] = [
            "Datagrundlaget er utilstrækkeligt.",
        ]

        result = self.plan()

        self.assertEqual(
            result["status"],
            "insufficient_data",
        )

    def test_preparation_blocked(self):

        self.prepared["unresolved"] = [
            "Feltbinding mangler.",
        ]

        result = self.plan()

        self.assertEqual(
            result["status"],
            "needs_more_evidence",
        )

        self.generator.assert_not_called()

    def test_caveats_do_not_automatically_block(self):

        result = self.plan()

        self.assertEqual(
            result["status"],
            "analysis_program_ready",
        )

        self.assertEqual(
            result["caveats"],
            self.prepared["caveats"],
        )

    def test_shared_evidence(self):

        result = self.plan()

        generator_evidence = (
            self.generator.call_args.kwargs["evidence"]
        )

        self.assertEqual(
            result["evidence"],
            generator_evidence,
        )

        self.assertEqual(
            result["evidence"][0]["classification"],
            "planning_caveat",
        )

    def test_prepared_unresolved_not_modified(self):

        self.program["unresolved"] = [
            "Blokerende problem.",
        ]

        self.plan()

        self.assertEqual(
            self.prepared["unresolved"],
            [],
        )

    def test_contract_mismatch_rejected(self):

        self.program["result_contract_fingerprint"] = (
            "changed_hash"
        )

        with self.assertRaises(ValueError):

            self.plan()


if __name__ == "__main__":
    unittest.main()
