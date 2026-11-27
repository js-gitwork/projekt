"""Regressionstests af Rørbots generelle analyseorkestrator."""

import hashlib
import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend.roerbot_general_analysis import (
    run_general_analysis,
)


MODULE = (
    "projektstyring.backend.roerbot_general_analysis"
)

CODE = 'result = len(data["TESTTABLE"])'

CODE_FINGERPRINT = hashlib.sha256(
    CODE.encode("utf-8")
).hexdigest()


PLAN = {
    "project_id": "VTEST",
    "status": "analysis_program_ready",
    "dataset_schema": {
        "TESTTABLE": {
            "ROWNUMBER": {
                "type": "string",
            },
        },
    },
    "analysis_program": {
        "status": "ready",
        "technical_validation_passed": True,
        "unresolved": [],
        "code": CODE,
        "code_fingerprint": CODE_FINGERPRINT,
        "required_fields": {
            "TESTTABLE": ["ROWNUMBER"],
        },
    },
}


from projektstyring.backend.roerbot_analysis_result_contract import (
    result_contract_fingerprint,
)


CONTRACT = {
    "version": 1,
    "kind": "scalar",
    "description": "Antal registreringer.",
    "fields": [
        {
            "name": "count",
            "description": "Antal raekker",
            "type": "integer",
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


CONTRACT_HASH = result_contract_fingerprint(CONTRACT)


PLAN["result_contract"] = deepcopy(CONTRACT)

PLAN["result_contract_fingerprint"] = CONTRACT_HASH

PLAN["analysis_program"]["result_contract"] = deepcopy(
    CONTRACT
)

PLAN["analysis_program"][
    "result_contract_fingerprint"
] = CONTRACT_HASH


LOADED = {
    "project_id": "VTEST",
    "source": "c5",
    "data_complete": True,
    "data": {
        "TESTTABLE": [
            {"ROWNUMBER": "1"},
            {"ROWNUMBER": "2"},
        ],
    },
    "data_fingerprint": "test_data_fingerprint",
    "total_rows": 2,
}


EXECUTION = {
    "execution_status": "completed",
    "code_fingerprint": CODE_FINGERPRINT,
    "input_fingerprint": "test_data_fingerprint",
    "result": 2,
}


class GeneralAnalysisTests(unittest.TestCase):

    def setUp(self):

        planner_patch = patch(
            MODULE + ".plan_general_analysis"
        )

        loader_patch = patch(
            MODULE + ".load_analysis_data"
        )

        sandbox_patch = patch(
            MODULE + ".execute_analysis"
        )

        self.planner = planner_patch.start()
        self.loader = loader_patch.start()
        self.sandbox = sandbox_patch.start()

        self.addCleanup(planner_patch.stop)
        self.addCleanup(loader_patch.stop)
        self.addCleanup(sandbox_patch.stop)

        self.planner.return_value = deepcopy(PLAN)

        self.loader.return_value = deepcopy(LOADED)

        self.sandbox.return_value = deepcopy(EXECUTION)

    def run_analysis(self):

        return run_general_analysis(
            question="Hvor mange rækker findes?",
            project_id="VTEST",
            development_execution=True,
        )

    def test_complete_analysis(self):

        result = self.run_analysis()

        self.assertEqual(
            result["status"],
            "analysis_completed",
        )

        self.assertEqual(result["result"], 2)

        self.assertTrue(
            result["calculation_executed"]
        )

        self.loader.assert_called_once()

        self.sandbox.assert_called_once_with(
            code=CODE,
            data=LOADED["data"],
        )

    def test_development_permission_required(self):

        with self.assertRaises(PermissionError):

            run_general_analysis(
                question="Test",
                project_id="VTEST",
            )

        self.planner.assert_not_called()
        self.loader.assert_not_called()
        self.sandbox.assert_not_called()

    def test_incomplete_plan(self):

        self.planner.return_value[
            "status"
        ] = "needs_more_evidence"

        result = self.run_analysis()

        self.assertEqual(
            result["status"],
            "planning_incomplete",
        )

        self.loader.assert_not_called()
        self.sandbox.assert_not_called()

    def test_unresolved_requirements(self):

        self.planner.return_value[
            "analysis_program"
        ]["unresolved"] = ["Ukendt felt"]

        result = self.run_analysis()

        self.assertEqual(
            result["status"],
            "unresolved_analysis_requirements",
        )

        self.loader.assert_not_called()
        self.sandbox.assert_not_called()

    def test_wrong_project_plan(self):

        self.planner.return_value[
            "project_id"
        ] = "VOTHER"

        with self.assertRaises(ValueError):

            self.run_analysis()

        self.loader.assert_not_called()
        self.sandbox.assert_not_called()

    def test_modified_program(self):

        self.planner.return_value[
            "analysis_program"
        ]["code"] = "result = 999"

        with self.assertRaises(ValueError):

            self.run_analysis()

        self.loader.assert_not_called()
        self.sandbox.assert_not_called()

    def test_incomplete_data(self):

        self.loader.return_value[
            "data_complete"
        ] = False

        result = self.run_analysis()

        self.assertEqual(
            result["status"],
            "incomplete_data",
        )

        self.sandbox.assert_not_called()

    def test_wrong_project_data(self):

        self.loader.return_value[
            "project_id"
        ] = "VOTHER"

        with self.assertRaises(ValueError):

            self.run_analysis()

        self.sandbox.assert_not_called()

    def test_input_fingerprint_mismatch(self):

        self.sandbox.return_value[
            "input_fingerprint"
        ] = "modified"

        with self.assertRaises(ValueError):

            self.run_analysis()

    def test_code_fingerprint_mismatch(self):

        self.sandbox.return_value[
            "code_fingerprint"
        ] = "modified"

        with self.assertRaises(ValueError):

            self.run_analysis()

    def test_missing_result(self):

        del self.sandbox.return_value["result"]

        with self.assertRaises(ValueError):

            self.run_analysis()

    def test_raw_data_not_returned(self):

        result = self.run_analysis()

        self.assertNotIn(
            "data",
            result["data_source"],
        )

    def test_missing_result_contract(self):

        del self.planner.return_value["result_contract"]

        with self.assertRaises(ValueError):

            self.run_analysis()

        self.loader.assert_not_called()
        self.sandbox.assert_not_called()

    def test_changed_result_contract(self):

        self.planner.return_value[
            "analysis_program"
        ]["result_contract"]["description"] = "Changed"

        with self.assertRaises(ValueError):

            self.run_analysis()

        self.loader.assert_not_called()
        self.sandbox.assert_not_called()

    def test_wrong_result_type(self):

        self.sandbox.return_value["result"] = "2"

        with self.assertRaises(ValueError):

            self.run_analysis()

    def test_result_contract_validated(self):

        result = self.run_analysis()

        self.assertTrue(
            result["result_contract_validated"]
        )

        self.assertEqual(
            result["result_contract_fingerprint"],
            CONTRACT_HASH,
        )

        self.assertEqual(
            len(result["normalized_result_fingerprint"]),
            64,
        )

    def test_no_false_verification(self):

        result = self.run_analysis()

        self.assertFalse(
            result["business_meaning_verified"]
        )

        self.assertFalse(
            result["production_security_approved"]
        )

# ============================================================
# REGRESSIONSTESTS FOR KONTROLLERET METODEGENBRUG
# ============================================================

import unittest

from unittest.mock import patch


class TestLearnedMethodSelection(unittest.TestCase):
    """Kontroller metodevalg uden eksterne datakilder.

    Ansvar:
        Kontrollere valg mellem ny planlægning og metodegenbrug.
        Kontrollere afvisning af ugyldige metoder.
        Forhindre lydløst fallback efter integritetsfejl.

    Afgrænsning:
        Ingen adgang til C5, PostgreSQL eller AI.
        Integritetskontrollen testes separat.
    """

    def setUp(self):

        from projektstyring.backend import (
            roerbot_general_analysis as analysis,
            roerbot_analysis_method_memory as memory,
            roerbot_knowledge_search as knowledge,
        )

        self.analysis = analysis
        self.memory = memory
        self.knowledge = knowledge

        self.project_id = "V123456"
        self.question = "Beregn et syntetisk analyseresultat."

        self.key = memory.analysis_method_identity(
            project_id=self.project_id,
            question=self.question,
        )

    def run_analysis(self, reuse=True):

        return self.analysis.run_general_analysis(
            question=self.question,
            project_id=self.project_id,
            development_execution=True,
            reuse_learned_methods=reuse,
        )

    def make_entry(self):

        return {
            "knowledge_key": self.key,
            "knowledge_type": "calculation_method",
            "verification_status": "discovered",
            "source_assessment": {
                "classification": "stored_analysis_method",
            },
            "definition": {},
        }

    # --------------------------------------------------------
    # GENBRUG DEAKTIVERET
    # --------------------------------------------------------

    def test_disabled_reuse_does_not_read_memory(self):

        with (
            patch.object(
                self.knowledge,
                "build_knowledge_index",
            ) as index,
            patch.object(
                self.analysis,
                "plan_general_analysis",
                return_value={
                    "project_id": self.project_id,
                    "status": "needs_more_evidence",
                },
            ) as planner,
        ):

            result = self.run_analysis(reuse=False)

        index.assert_not_called()
        planner.assert_called_once()

        self.assertFalse(result["method_reused"])

        self.assertEqual(
            result["method_lookup_status"],
            "disabled",
        )

    # --------------------------------------------------------
    # INGEN TIDLIGERE INDLÆRT METODE
    # --------------------------------------------------------

    def test_missing_method_allows_new_planning(self):

        with (
            patch.object(
                self.knowledge,
                "build_knowledge_index",
                return_value={"entries": {}},
            ),
            patch.object(
                self.analysis,
                "plan_general_analysis",
                return_value={
                    "project_id": self.project_id,
                    "status": "needs_more_evidence",
                },
            ) as planner,
        ):

            result = self.run_analysis()

        planner.assert_called_once()

        self.assertFalse(result["method_reused"])

        self.assertEqual(
            result["method_lookup_status"],
            "not_found",
        )

    # --------------------------------------------------------
    # UGYLDIGE ELLER ÆNDREDE METODER
    # --------------------------------------------------------

    def assert_rejected_method(
        self,
        entry,
        validation_error=None,
    ):

        with (
            patch.object(
                self.knowledge,
                "build_knowledge_index",
                return_value={
                    "entries": {
                        self.key: entry,
                    },
                },
            ),
            patch.object(
                self.memory,
                "validate_stored_analysis_method",
                side_effect=validation_error,
            ),
            patch.object(
                self.analysis,
                "plan_general_analysis",
            ) as planner,
            patch.object(
                self.analysis,
                "load_analysis_data",
            ) as loader,
            patch.object(
                self.analysis,
                "execute_analysis",
            ) as sandbox,
        ):

            result = self.run_analysis()

        planner.assert_not_called()
        loader.assert_not_called()
        sandbox.assert_not_called()

        self.assertFalse(result["method_reused"])

        self.assertEqual(
            result["status"],
            "stored_method_invalid",
        )

        self.assertEqual(
            result["method_lookup_status"],
            "invalid",
        )

        self.assertTrue(
            result["method_rejection_reason"]
        )

    def test_invalid_integrity_blocks_execution(self):

        self.assert_rejected_method(
            self.make_entry(),
            self.memory.AnalysisMethodMemoryError(
                "Simuleret integritetsfejl."
            ),
        )

    def test_changed_evidence_blocks_execution(self):

        self.assert_rejected_method(
            self.make_entry(),
            self.memory.AnalysisMethodMemoryError(
                "Metodens faglige kontekst er ændret."
            ),
        )

    def test_wrong_knowledge_type_rejected(self):

        entry = self.make_entry()

        entry["knowledge_type"] = "observation"

        self.assert_rejected_method(entry)

    def test_deprecated_method_rejected(self):

        entry = self.make_entry()

        entry["verification_status"] = "deprecated"

        self.assert_rejected_method(entry)

    def test_wrong_classification_rejected(self):

        entry = self.make_entry()

        entry["source_assessment"]["classification"] = (
            "unverified_hypothesis"
        )

        self.assert_rejected_method(entry)

    def test_incomplete_validation_summary_rejected(self):

        entry = self.make_entry()

        entry["definition"] = {
            "validation_summary": {
                "all_tests_passed": False,
                "reproducible": True,
                "test_count": 8,
                "passed_count": 7,
            },
        }

        self.assert_rejected_method(entry)

    # --------------------------------------------------------
    # UDVIKLINGSAFGRÆNSNING
    # --------------------------------------------------------

    def test_reuse_requires_development_execution(self):

        with patch.object(
            self.knowledge,
            "build_knowledge_index",
        ) as index:

            with self.assertRaises(PermissionError):

                self.analysis.run_general_analysis(
                    question=self.question,
                    project_id=self.project_id,
                    development_execution=False,
                    reuse_learned_methods=True,
                )

        index.assert_not_called()

    def test_invalid_reuse_setting_rejected(self):

        with self.assertRaises(ValueError):

            self.run_analysis(reuse="true")

if __name__ == "__main__":
    unittest.main()
