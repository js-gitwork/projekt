"""Regressionstests for Rørbots permanente metodehukommelse.

Ansvar:
    Kontrollere metodernes identitet.
    Kontrollere binding mellem program og vurderingskontekst.
    Kontrollere integriteten af permanente metodedefinitioner.
    Afvise genbrug uden for metodens anvendelsesområde.

Afgrænsning:
    Udelukkende syntetiske testdata.
    Ingen adgang til C5, PostgreSQL eller AI.
    Ingen afhængighed af tidligere udviklingstests.

Faglig korrekthed og teknisk integritet er forskellige
egenskaber og skal testes selvstændigt.
"""

import hashlib
import unittest

from copy import deepcopy
from unittest.mock import patch

from projektstyring.backend import (
    roerbot_analysis_method_memory as memory,
)

from projektstyring.backend.roerbot_analysis_method_validation import (
    fingerprint,
)

from projektstyring.backend.roerbot_analysis_result_contract import (
    result_contract_fingerprint,
)


# ============================================================
# SYNTETISK METODEGRUNDLAG
# ============================================================

def make_fixture():
    """Opret et syntetisk og reproducerbart metodegrundlag."""

    question = "Hvor mange registreringer findes?"

    project_id = "V123456"

    contract = {
        "version": 1,
        "kind": "scalar",
        "description": "Antal registreringer",
        "fields": [
            {
                "name": "antal",
                "description": "Antal registreringer",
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

    schema = {
        "TESTTABLE": {
            "ROWNUMBER": {
                "type": "string",
            },
            "VALUE": {
                "type": "integer_or_null",
            },
            "UNUSED": {
                "type": "string_or_null",
            },
        },
    }

    evidence = [
        {
            "description": "Syntetisk testgrundlag.",
        },
    ]

    code = 'result = len(data["TESTTABLE"])'

    code_hash = hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()

    contract_hash = result_contract_fingerprint(
        contract
    )

    candidate = {
        "status": "ready",
        "method": "Optæl registreringer.",
        "code": code,
        "required_fields": {
            "TESTTABLE": [
                "VALUE",
            ],
        },
        "assumptions": [],
        "unresolved": [],
    }

    context = {
        "question": question,
        "dataset_schema": schema,
        "evidence": evidence,
        "result_contract": contract,
    }

    test_context = deepcopy(context)

    del test_context["dataset_schema"][
        "TESTTABLE"
    ]["UNUSED"]

    program = {
        **candidate,
        "question": question,
        "code_fingerprint": code_hash,
        "planning_input_fingerprint": fingerprint(
            context
        ),
        "result_contract": contract,
        "result_contract_fingerprint": contract_hash,
        "technical_validation_passed": True,
    }

    plan = {
        "project_id": project_id,
        "question": question,
        "status": "analysis_program_ready",
        "dataset_schema": schema,
        "evidence": evidence,
        "result_contract": contract,
        "result_contract_fingerprint": contract_hash,
        "analysis_program": program,
    }

    review = {
        "context_fingerprint": fingerprint(context),
        "program_fingerprint": fingerprint(candidate),
        "code_fingerprint": code_hash,
        "test_design": {
            "context_fingerprint": fingerprint(
                test_context
            ),
        },
    }

    test_cases = [
        {
            "name": "normal",
            "category": "normal",
            "description": "To registreringer.",
            "data": {
                "TESTTABLE": [
                    {
                        "ROWNUMBER": "1",
                        "VALUE": 10,
                    },
                    {
                        "ROWNUMBER": "2",
                        "VALUE": 20,
                    },
                ],
            },
            "expected_result": 2,
        },
        {
            "name": "boundary",
            "category": "boundary",
            "description": "En registrering.",
            "data": {
                "TESTTABLE": [
                    {
                        "ROWNUMBER": "1",
                        "VALUE": 10,
                    },
                ],
            },
            "expected_result": 1,
        },
        {
            "name": "empty",
            "category": "empty",
            "description": "Ingen registreringer.",
            "data": {
                "TESTTABLE": [],
            },
            "expected_result": 0,
        },
    ]

    definition = {
        "method_memory_version": 1,
        "scope": "single_project",
        "project": project_id,
        "question": question,
        "reuse_mode": "exact_question",
        "code": code,
        "code_fingerprint": code_hash,
        "result_contract": contract,
        "result_contract_fingerprint": contract_hash,
        "test_cases": test_cases,
        "test_suite_fingerprint": fingerprint(
            test_cases
        ),
        "evidence": {
            "query": {},
        },
        "automatic_reuse_enabled": False,
    }

    definition["method_fingerprint"] = fingerprint(
        definition
    )

    return plan, review, definition


# ============================================================
# METODEIDENTITET
# ============================================================

class TestMethodIdentity(unittest.TestCase):

    def test_project_normalization(self):

        first = memory.analysis_method_identity(
            project_id="V123456",
            question="Test",
        )

        second = memory.analysis_method_identity(
            project_id=" v123456 ",
            question=" Test ",
        )

        self.assertEqual(first, second)

    def test_different_project(self):

        self.assertNotEqual(
            memory.analysis_method_identity(
                project_id="V123456",
                question="Test",
            ),
            memory.analysis_method_identity(
                project_id="V123457",
                question="Test",
            ),
        )

    def test_different_question(self):

        self.assertNotEqual(
            memory.analysis_method_identity(
                project_id="V123456",
                question="Test A",
            ),
            memory.analysis_method_identity(
                project_id="V123456",
                question="Test B",
            ),
        )

    def test_missing_question(self):

        with self.assertRaises(
            memory.AnalysisMethodMemoryError
        ):

            memory.analysis_method_identity(
                project_id="V123456",
                question="",
            )


# ============================================================
# BINDING MELLEM PROGRAM OG VURDERINGSKONTEKST
# ============================================================

class TestReviewContext(unittest.TestCase):

    def setUp(self):

        self.plan, self.review, _ = make_fixture()

    def validate(self):

        memory.validate_review_context(
            plan=self.plan,
            review=self.review,
        )

    def assert_rejected(self):

        with self.assertRaises(
            memory.AnalysisMethodMemoryError
        ):

            self.validate()

    def test_valid_context(self):

        self.validate()

    def test_reduced_test_schema(self):

        # Testdesignerens kontekst skal kunne være mindre
        # end metodekontrollantens fulde kontekst.

        self.assertNotEqual(
            self.review["context_fingerprint"],
            self.review["test_design"][
                "context_fingerprint"
            ],
        )

        self.validate()

    def test_changed_question(self):

        self.plan["question"] += " Ændret."

        self.assert_rejected()

    def test_changed_evidence(self):

        self.plan["evidence"].append({
            "description": "Ny evidens.",
        })

        self.assert_rejected()

    def test_changed_schema(self):

        self.plan["dataset_schema"][
            "TESTTABLE"
        ]["VALUE"]["type"] = "string_or_null"

        self.assert_rejected()

    def test_changed_assumptions(self):

        self.plan["analysis_program"][
            "assumptions"
        ].append("Ny antagelse.")

        self.assert_rejected()

    def test_changed_required_fields(self):

        self.plan["analysis_program"][
            "required_fields"
        ]["TESTTABLE"].append("UNUSED")

        self.assert_rejected()

    def test_changed_program_fingerprint(self):

        self.review["program_fingerprint"] = "0" * 64

        self.assert_rejected()

    def test_changed_test_context(self):

        self.review["test_design"][
            "context_fingerprint"
        ] = "0" * 64

        self.assert_rejected()

    def test_changed_contract(self):

        self.plan["result_contract"][
            "description"
        ] = "Ændret betydning."

        self.assert_rejected()


# ============================================================
# PERMANENT METODEINTEGRITET
# ============================================================

class TestStoredMethodIntegrity(unittest.TestCase):

    def setUp(self):

        _, _, self.definition = make_fixture()

        self.project_id = self.definition["project"]

        self.question = self.definition["question"]

        # Evidensforespørgsler testes selvstændigt.
        # Her isoleres metodens egen integritetskontrol.

        self.evidence_patch = patch.object(
            memory,
            "validate_method_evidence",
        )

        self.evidence_validator = (
            self.evidence_patch.start()
        )

        self.addCleanup(
            self.evidence_patch.stop
        )

    def validate(self):

        memory.validate_stored_analysis_method(
            definition=self.definition,
            project_id=self.project_id,
            question=self.question,
            knowledge_index={"entries": {}},
        )

    def assert_rejected(self):

        with self.assertRaises(
            memory.AnalysisMethodMemoryError
        ):

            self.validate()

    def refresh_outer_fingerprint(self):

        payload = deepcopy(self.definition)

        payload.pop("method_fingerprint")

        self.definition[
            "method_fingerprint"
        ] = fingerprint(payload)

    def test_valid_method(self):

        self.validate()

        self.evidence_validator.assert_called_once()

    def test_modified_code(self):

        self.definition["code"] += "\nresult = 0"

        self.assert_rejected()

    def test_modified_contract(self):

        self.definition["result_contract"][
            "description"
        ] = "Ændret kontrakt."

        self.assert_rejected()

    def test_modified_test_cases(self):

        self.definition["test_cases"][0][
            "expected_result"
        ] = 99

        self.assert_rejected()

    def test_wrong_project(self):

        self.project_id = "V999999"

        self.assert_rejected()

    def test_wrong_question(self):

        self.question = "Et andet spørgsmål."

        self.assert_rejected()

    def test_wrong_memory_version(self):

        self.definition["method_memory_version"] = 999

        self.assert_rejected()

    def test_wrong_reuse_mode(self):

        self.definition["reuse_mode"] = "unrestricted"

        self.assert_rejected()

    def test_changed_code_with_updated_outer_hash(self):

        self.definition["code"] += "\nresult = 0"

        self.refresh_outer_fingerprint()

        self.assert_rejected()

    def test_changed_contract_with_updated_outer_hash(self):

        self.definition["result_contract"][
            "description"
        ] = "Ændret kontrakt."

        self.refresh_outer_fingerprint()

        self.assert_rejected()

    def test_changed_tests_with_updated_outer_hash(self):

        self.definition["test_cases"][0][
            "expected_result"
        ] = 99

        self.refresh_outer_fingerprint()

        self.assert_rejected()

    def test_invalid_evidence_blocks_reuse(self):

        self.evidence_validator.side_effect = (
            memory.AnalysisMethodMemoryError(
                "Evidensgrundlaget er ændret."
            )
        )

        self.assert_rejected()


if __name__ == "__main__":

    unittest.main()
